# Build early-summer and late-summer Sentinel-2 composites for each tile and year,
# plus forest mask and aerial-survey label rasters, at 60 m.
import os, sys, json, requests, numpy as np, pandas as pd, geopandas as gpd, rasterio
import xml.etree.ElementTree as ET
from rasterio.enums import Resampling
from rasterio.warp import reproject
from rasterio.features import rasterize
from concurrent.futures import ThreadPoolExecutor

C = os.environ["CS_WORKDIR"] + "/.cache"
OUT = C + "/s2"; os.makedirs(OUT, exist_ok=True)
os.environ["GDAL_DISABLE_READDIR_ON_OPEN"] = "EMPTY_DIR"
os.environ["GDAL_HTTP_MAX_RETRY"] = "5"; os.environ["GDAL_HTTP_RETRY_DELAY"] = "2"
B = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
ns = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
N = 1830  # 60 m grid over a 109.8 km tile
YEARS = range(2019, 2026)
WIN = {"jun": ("06-08", "07-20"), "aug": ("08-01", "09-10")}

def ls(prefix):
    t = ET.fromstring(requests.get(B, params={"list-type": "2", "prefix": prefix, "delimiter": "/"}, timeout=60).content)
    return [c.find("s:Prefix", ns).text for c in t.findall("s:CommonPrefixes", ns)]

def scenes(sq, yr):
    out = []
    for mo in (6, 7, 8, 9):
        for d in ls(f"sentinel-s2-l2a-cogs/{sq}/{yr}/{mo}/"):
            n = d.rstrip("/").split("/")[-1]
            for t in range(4):
                try:
                    p = requests.get(f"{B}/{d}{n}.json", timeout=60).json()["properties"]; break
                except Exception:
                    p = None
            if p is None: continue
            out.append(dict(prefix=d, date=p["datetime"][:10], cloud=p.get("eo:cloud_cover", 100),
                            nodata=p.get("s2:nodata_pixel_percentage", 100)))
    df = pd.DataFrame(out)
    if len(df) == 0: return df
    # keep one processing baseline per date (lowest nodata)
    return df.sort_values(["date", "nodata"]).drop_duplicates("date")

def read(prefix, band, res):
    with rasterio.open(f"/vsicurl/{B}/{prefix}{band}.tif") as r:
        a = r.read(1, out_shape=(N, N), resampling=res)
        tr = r.transform * r.transform.scale(r.width / N, r.height / N)
        return a, r.crs, tr

def scene_idx(row):
    try:
        b4, crs, tr = read(row.prefix, "B04", Resampling.average)
        b8, _, _ = read(row.prefix, "B08", Resampling.average)
        b11, _, _ = read(row.prefix, "B11", Resampling.average)
        scl, _, _ = read(row.prefix, "SCL", Resampling.nearest)
    except Exception as e:
        print("read fail", row.prefix, e, flush=True); return None
    b4 = b4.astype("float32"); b8 = b8.astype("float32"); b11 = b11.astype("float32")
    ok = (b4 > 0) & (b8 > 0) & np.isin(scl, [4, 5])
    ndvi = np.where(ok, (b8 - b4) / (b8 + b4 + 1e-6), np.nan).astype("float32")
    ndmi = np.where(ok, (b8 - b11) / (b8 + b11 + 1e-6), np.nan).astype("float32")
    return ndvi, ndmi, crs, tr

def composite(sq, yr):
    f = f"{OUT}/{sq.replace('/','')}_{yr}.npz"
    if os.path.exists(f): return f
    sc = scenes(sq, yr)
    res = {}
    for w, (a, b) in WIN.items():
        s = sc[(sc.date >= f"{yr}-{a}") & (sc.date <= f"{yr}-{b}") & (sc.cloud < 70) & (sc.nodata < 60)]
        with ThreadPoolExecutor(6) as ex:
            parts = [p for p in ex.map(scene_idx, [r for r in s.itertuples()]) if p is not None]
        if not parts:
            res[f"ndvi_med_{w}"] = np.full((N, N), np.nan, "float32"); continue
        nd = np.stack([p[0] for p in parts]); nm = np.stack([p[1] for p in parts])
        crs, tr = parts[0][2], parts[0][3]
        res[f"ndvi_med_{w}"] = np.nanmedian(nd, 0)
        res[f"ndvi_min_{w}"] = np.nanmin(nd, 0)
        res[f"ndmi_med_{w}"] = np.nanmedian(nm, 0)
        res[f"nobs_{w}"] = np.isfinite(nd).sum(0).astype("uint8")
        res["crs"] = np.array(str(crs)); res["tr"] = np.array(tuple(tr)[:6])
        res[f"dates_{w}"] = np.array(",".join(s.date))
    np.savez_compressed(f, **{k: (v.astype("float16") if v.dtype == np.float32 else v) for k, v in res.items()})
    print(sq, yr, {w: int(np.isfinite(res.get(f"ndvi_med_{w}", np.array([np.nan]))).mean() * 100) for w in WIN}, flush=True)
    return f

def statics(sq):
    f = f"{OUT}/{sq.replace('/','')}_static.npz"
    if os.path.exists(f): return
    # grid from any composite
    z = np.load(f"{OUT}/{sq.replace('/','')}_2021.npz")
    crs = rasterio.crs.CRS.from_string(str(z["crs"])); tr = rasterio.Affine(*z["tr"])
    wc = np.zeros((N, N), "uint8")
    for t in ["N42W084", "N42W081", "N42W078", "N45W084", "N45W081", "N45W078", "N42W075", "N45W075"]:
        url = f"/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
        try:
            with rasterio.open(url) as r:
                dst = np.zeros((N, N), "uint8")
                reproject(rasterio.band(r, 1), dst, dst_transform=tr, dst_crs=crs, resampling=Resampling.mode)
                wc = np.where(dst > 0, dst, wc)
        except Exception as e:
            pass
    out = {"worldcover": wc}
    for name, path in [("ldd", "ldd_polys.parquet"), ("ftc", "ftc_polys.parquet")]:
        g = gpd.read_parquet(f"{C}/{path}").to_crs(crs)
        g["geometry"] = g.geometry.make_valid()
        for yr in range(2017, 2027):
            s = g[g.YEAR_OF_EVENT == yr]
            for sev, code in [("Light", 1), ("Moderate-Severe", 2)]:
                pass
            if len(s) == 0:
                out[f"{name}_{yr}"] = np.zeros((N, N), "uint8"); continue
            shapes = [(geom, 2 if r == "Moderate-Severe" else 1) for geom, r in zip(s.geometry, s.FOREST_DAMAGE_RANKING)]
            out[f"{name}_{yr}"] = rasterize(shapes, out_shape=(N, N), transform=tr, fill=0, dtype="uint8", merge_alg=rasterio.enums.MergeAlg.replace, all_touched=False)
    np.savez_compressed(f, **out)
    print(sq, "static done", flush=True)

if __name__ == "__main__" or True:
    tiles = sys.argv[1].split(",") if len(sys.argv) > 1 and "," in sys.argv[1] else TILES
    for sq in tiles:
        for yr in YEARS:
            composite(sq, yr)
        statics(sq)
