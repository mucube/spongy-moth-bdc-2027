# Load composites + labels for each tile into a per-pixel table, then run checks.
import os, glob, numpy as np, pandas as pd

C = os.environ["CS_WORKDIR"] + "/.cache"; S2 = C + "/s2"
YEARS = list(range(2019, 2026))
BASE_YEARS = [2023, 2024, 2025]   # outbreak over (aerial survey: 2,539 ha, 497 ha, none mapped)

def load_tile(t):
    st = np.load(f"{S2}/{t}_static.npz")
    forest = st["worldcover"] == 10
    yrs = {y: np.load(f"{S2}/{t}_{y}.npz") for y in YEARS}
    def g(y, k):
        z = yrs[y]
        return z[k].astype("float32") if k in z.files else np.full(forest.shape, np.nan, "float32")
    with np.errstate(all="ignore"):
        base_jun = np.nanmedian(np.stack([g(y, "ndvi_med_jun") for y in BASE_YEARS]), 0)
        base_min = np.nanmedian(np.stack([g(y, "ndvi_min_jun") for y in BASE_YEARS]), 0)
        base_ndmi = np.nanmedian(np.stack([g(y, "ndmi_med_jun") for y in BASE_YEARS]), 0)
        base_aug = np.nanmedian(np.stack([g(y, "ndvi_med_aug") for y in BASE_YEARS]), 0)
    rows = []
    idx = np.flatnonzero(forest.ravel())
    for y in YEARS:
        d = dict(
            tile=t, year=y, pix=idx,
            ndvi_jun=g(y, "ndvi_med_jun").ravel()[idx], ndvi_min=g(y, "ndvi_min_jun").ravel()[idx],
            ndmi_jun=g(y, "ndmi_med_jun").ravel()[idx], ndvi_aug=g(y, "ndvi_med_aug").ravel()[idx],
            base_jun=base_jun.ravel()[idx], base_min=base_min.ravel()[idx], base_ndmi=base_ndmi.ravel()[idx], base_aug=base_aug.ravel()[idx],
            ldd=st[f"ldd_{y}"].ravel()[idx] if f"ldd_{y}" in st.files else 0,
            ldd_prev=st[f"ldd_{y-1}"].ravel()[idx] if f"ldd_{y-1}" in st.files else 0,
            ftc=st[f"ftc_{y}"].ravel()[idx] if f"ftc_{y}" in st.files else 0,
        )
        rows.append(pd.DataFrame(d))
    df = pd.concat(rows, ignore_index=True)
    df["drop_jun"] = df.base_jun - df.ndvi_jun
    df["drop_min"] = df.base_min - df.ndvi_min
    df["drop_ndmi"] = df.base_ndmi - df.ndmi_jun
    df["drop_aug"] = df.base_aug - df.ndvi_aug
    df["regreen"] = df.ndvi_aug - df.ndvi_jun
    return df, forest.shape

def tiles_ready():
    return sorted({os.path.basename(f).split("_")[0] for f in glob.glob(f"{S2}/*_static.npz")})
