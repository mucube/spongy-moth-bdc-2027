# Aggregate per-pixel table to 1.2 km blocks (20 x 20 pixels of 60 m).
import numpy as np, pandas as pd
exec(open(os.environ["CS_WORKDIR"] + "/s2_analysis.py").read())
BS = 20
THR = 0.15   # NDVI drop that counts a pixel as "stripped" (fixed before looking at block results)

def blocks(t):
    df, shape = load_tile(t)
    ncol = shape[1]
    r = df.pix // ncol; c = df.pix % ncol
    df["block"] = (r // BS) * 10000 + (c // BS)
    df["flag"] = (df.drop_jun > THR).astype(float)
    df.loc[df.drop_jun.isna(), "flag"] = np.nan
    df["aer"] = (df.ldd > 0).astype(float)
    df["aer_ms"] = (df.ldd == 2).astype(float)
    df["ftcf"] = (df.ftc > 0).astype(float)
    g = df.groupby(["year", "block"])
    b = g.agg(n=("pix", "size"), valid=("drop_jun", "count"),
              flag=("flag", "mean"), aer=("aer", "mean"), aer_ms=("aer_ms", "mean"), ftc=("ftcf", "mean"),
              drop_med=("drop_jun", "median"),
              ndmi_drop=("drop_ndmi", "median"), regreen=("regreen", "median"), base=("base_jun", "median"),
              aug_drop=("drop_aug", "median")).reset_index()
    b["drop_p90"] = g["drop_jun"].quantile(0.9).values
    b["tile"] = t
    # damage in the previous years (for recovery questions)
    return b[(b.n >= 100) & (b.valid >= 0.5 * b.n)], df
