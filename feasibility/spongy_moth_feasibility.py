#!/usr/bin/env python3
# Claude Science — the python cells of one conversation, exported 2026-12-19 06:25 UTC
# assembled by Claude Science from its record of each cell (the cell's code as read back after it ran) — the code that RAN, nothing re-derived but for ACCOUNT-ID-REMOVED, which stands for an account's folder in a path, and for a cell marked kept, which stands indented inside try/except and ends with the statement that failed; run it top to bottom in one interpreter

# ── cell 1 · run_2fm7eq057nvk0hhdz5a56nx6ws · succeeded ─────────────────────────────────────────────
import importlib, subprocess, sys
for m in ["rasterio","pyproj","requests","numpy","xml.etree.ElementTree"]:
    try: importlib.import_module(m); print(m,"ok")
    except Exception as e: print(m,"MISSING",e)
import requests, xml.etree.ElementTree as ET
B="https://sentinel-cogs.s3.us-west-2.amazonaws.com"
def ls(prefix):
    r=requests.get(B,params={"list-type":"2","prefix":prefix,"delimiter":"/"},timeout=30)
    t=ET.fromstring(r.content); ns={"s":"http://s3.amazonaws.com/doc/2006-03-01/"}
    return [c.find("s:Prefix",ns).text for c in t.findall("s:CommonPrefixes",ns)]
print(ls("sentinel-s2-l2a-cogs/17/T/"))
print(ls("sentinel-s2-l2a-cogs/18/T/"))

# ── cell 2 · run_8e35a8zykhcbq0c3cy2xar1mxq · succeeded ─────────────────────────────────────────────
import requests, xml.etree.ElementTree as ET, json
B="https://sentinel-cogs.s3.us-west-2.amazonaws.com"
ns={"s":"http://s3.amazonaws.com/doc/2006-03-01/"}
def ls(prefix, delim=True):
    p={"list-type":"2","prefix":prefix}
    if delim: p["delimiter"]="/"
    t=ET.fromstring(requests.get(B,params=p,timeout=30).content)
    return [c.find("s:Prefix",ns).text for c in t.findall("s:CommonPrefixes",ns)], [c.find("s:Key",ns).text for c in t.findall("s:Contents",ns)]
target=(-78.2,44.7)
for sq in ["17/T/PJ","17/T/PK","17/T/QJ","17/T/QK","18/T/TK","18/T/TL","18/T/UK","18/T/UL"]:
    pre=f"sentinel-s2-l2a-cogs/{sq}/2021/6/"
    dirs,_=ls(pre)
    if not dirs: print(sq,"none"); continue
    _,keys=ls(dirs[0])
    js=[k for k in keys if k.endswith(".json") and "tileinfo" not in k]
    j=requests.get(f"{B}/{js[0]}",timeout=30).json() if js else {}
    bb=j.get("bbox"); 
    inside = bb and bb[0]<=target[0]<=bb[2] and bb[1]<=target[1]<=bb[3]
    print(sq, bb, "COVERS target" if inside else "", len(dirs))

# ── cell 3 · run_rd43qhn5vafzvwnd0wfv2230mj · succeeded ─────────────────────────────────────────────
rows=[]
for yr in range(2019,2026):
    for mo in (6,7,8):
        dirs,_=ls(f"sentinel-s2-l2a-cogs/17/T/QK/{yr}/{mo}/")
        for d in dirs:
            name=d.rstrip("/").split("/")[-1]
            j=requests.get(f"{B}/{d}{name}.json",timeout=30).json()
            p=j["properties"]
            rows.append((yr,mo,p["datetime"][:10],round(p.get("eo:cloud_cover",-1),1),round(p.get("s2:nodata_pixel_percentage",-1),1),d))
import pandas as pd
sc=pd.DataFrame(rows,columns=["yr","mo","date","cloud","nodata","prefix"])
good=sc[(sc.cloud<15)&(sc.nodata<20)].sort_values("date")
print(good[["date","cloud","nodata"]].to_string())

# ── cell 4 · run_erhrc99rjmg69yntznrdb8nyqv · succeeded ─────────────────────────────────────────────
import os, numpy as np, rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject
os.makedirs(os.environ.get("CS_WORKDIR",".")+"/.cache",exist_ok=True)
os.environ["GDAL_DISABLE_READDIR_ON_OPEN"]="EMPTY_DIR"; os.environ["AWS_NO_SIGN_REQUEST"]="YES"
sc.to_csv(os.environ.get("CS_WORKDIR",".")+"/.cache/s2_scenes_17TQK.csv",index=False)
dates=["2019-06-23","2020-06-20","2021-06-20","2022-06-25","2023-06-20","2024-07-01","2025-06-14","2019-08-20","2021-08-24"]
N=1372  # ~80 m pixels
def pick(d):
    s=sc[sc.date==d].sort_values(["nodata","cloud"]).iloc[0]; return s.prefix
def rd(prefix,band,res=Resampling.average):
    name=prefix.rstrip("/").split("/")[-1]
    with rasterio.open(f"/vsicurl/{B}/{prefix}{band}.tif") as r:
        a=r.read(1,out_shape=(N,N),resampling=res).astype("float32")
        prof=(r.crs,r.transform*r.transform.scale(r.width/N,r.height/N))
    return a,prof
nd={}
for d in dates:
    p=pick(d)
    r4,prof=rd(p,"B04"); r8,_=rd(p,"B08"); scl,_=rd(p,"SCL",Resampling.nearest)
    ok=(r4>0)&(r8>0)&np.isin(scl,[4,5])
    v=np.where(ok,(r8-r4)/(r8+r4+1e-6),np.nan); nd[d]=v
    print(d, "clear veg/soil share", round(float(np.mean(ok)),3))
crs,tr=prof
# ESA WorldCover 2021 tree cover (class 10) reprojected onto this grid
wc=np.zeros((N,N),dtype="uint8")
for t in ["N42W081","N42W078","N45W081","N45W078"]:
    url=f"/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
    try:
        with rasterio.open(url) as r:
            dst=np.zeros((N,N),dtype="uint8")
            reproject(rasterio.band(r,1),dst,dst_transform=tr,dst_crs=crs,resampling=Resampling.mode)
            wc=np.where(dst>0,dst,wc)
    except Exception as e: print(t,"skip",e)
tree=(wc==10)
print("tree share of tile", round(float(tree.mean()),3))
np.savez_compressed(os.environ["CS_WORKDIR"]+"/.cache/ndvi_17TQK.npz",tree=tree,**{k.replace("-","_"):v for k,v in nd.items()})

# ── cell 5 · run_0p58g808yj1ah0jgfvfa1tnk80 · succeeded ─────────────────────────────────────────────
import pandas as pd
june=[d for d in dates if d[5:7] in ("06","07")]
base=np.nanmedian(np.stack([nd[d] for d in ["2019-06-23","2023-06-20","2024-07-01","2025-06-14"]]),axis=0)
rows=[]
for d in june:
    v=nd[d]; m=tree&np.isfinite(v)&np.isfinite(base)
    drop=base-v
    rows.append(dict(date=d, forest_px=int(m.sum()), median_ndvi=round(float(np.median(v[m])),3),
                     share_drop_gt_0p15=round(float(np.mean(drop[m]>0.15))*100,1),
                     share_drop_gt_0p25=round(float(np.mean(drop[m]>0.25))*100,1)))
tab=pd.DataFrame(rows); print(tab.to_string(index=False))
d21=base-nd["2021-06-20"]
hit=tree&np.isfinite(d21)&(d21>0.15)&np.isfinite(nd["2021-08-24"])&np.isfinite(nd["2019-08-20"])
gap=nd["2019-08-20"][hit]-nd["2021-08-24"][hit]
print("2021 stripped forest px with Aug data:",int(hit.sum()))
print("Aug 2021 NDVI median (stripped px):",round(float(np.median(nd['2021-08-24'][hit])),3),
      " Aug 2019 same px:",round(float(np.median(nd['2019-08-20'][hit])),3))
print("share of stripped px back within 0.05 of 2019 Aug NDVI:",round(float(np.mean(gap<0.05))*100,1),"%")
km2=0.08*0.08*np.mean(tree&np.isfinite(d21)&(d21>0.15))*N*N
print("approx forest km2 with drop>0.15 on 2021-06-20 (clear px only):",round(float(np.sum(tree&np.isfinite(d21)&(d21>0.15))*0.0064*(10980/ N/ 8)**0),0))
tab.to_csv("stripped_forest_by_year_17TQK.csv",index=False)

# ── cell 6 · run_fbdbj7jwcmh56xmq2z5k3zfxy6 · succeeded ─────────────────────────────────────────────
import os
try:
    exec(open(os.environ["CS_PLUGINS"] + "/claude-science/skills/sci-core-figure-style/kernel.py", "rb").read())
except (KeyError, OSError):
    print("figure helpers not loaded")
    apply_figure_style = set_frame = panel_letter = goodness_arrow = check_figure = render_check = panel_crops = lambda *a, **k: {}
import matplotlib.pyplot as plt, numpy as np
apply_figure_style()
fig,(a1,a2)=plt.subplots(1,2,figsize=(7.2,3.4),gridspec_kw=dict(width_ratios=[1,1.15]))
m=np.where(tree,d21,np.nan)
im=a1.imshow(np.clip(m,-0.1,0.4),cmap="magma_r",vmin=-0.1,vmax=0.4,interpolation="nearest")
a1.set_xticks([]);a1.set_yticks([]); set_frame(a1,"boxed")
a1.set_title("Forest greenness drop, 20 June 2021",loc="left")
cb=fig.colorbar(im,ax=a1,fraction=0.046,pad=0.02); cb.set_label("NDVI drop vs. quiet years")
a1.text(0.01,-0.04,"Sentinel-2 tile 17TQK (Peterborough to Bancroft), 110 km across",transform=a1.transAxes,va="top",fontsize=7)
yrs=[d[:4] for d in tab.date]; vals=tab.share_drop_gt_0p15.values
cols=["#C44E00" if y=="2021" else "#9A9A9A" for y in yrs]
a2.bar(yrs,vals,color=cols,width=0.65)
for x,v in zip(yrs,vals): a2.text(x,v+0.12,f"{v:g}",ha="center",fontsize=7)
a2.set_ylabel("Forest with big early-summer drop (%)")
a2.set_title("2021 stands out, as the outbreak record says",loc="left")
a2.set_ylim(0,6.5); a2.margins(x=0.04)
panel_letter(a1,"a"); panel_letter(a2,"b",dx=-0.2)
# Shows: Two panels. a: map of NDVI drop on 20 June 2021 over forest in tile 17TQK. b: bar chart, year across, % forest with NDVI drop >0.15 up; 2021 is 5.5% vs 0.2-2.2% in other years.
# Methods:
# 1. Sentinel-2 L2A scenes (AWS open data) for tile 17TQK, one clear early-summer date per year 2019-2025 (14 Jun to 1 Jul).
# 2. NDVI from bands B04 and B08, averaged to about 80 m; clouds and shadow removed with the scene classification layer.
# 3. Forest = ESA WorldCover 2021 tree class. Baseline = per-pixel median NDVI of 2019, 2023, 2024 and 2025 (quiet years).
# 4. Drop = baseline minus that year's NDVI; panel b counts forest pixels with a drop above 0.15, among clear pixels.
# 5. Baseline years are part of their own baseline, so their shares are biased low; 2020 and 2022 are not.
fig.savefig("spongy_moth_feasibility_17TQK.png")
check_figure(fig,"spongy_moth_feasibility_17TQK.png",final_width_in=7.2,min_pt=7)
plt.close(fig)

# ── cell 7 · run_c125nvqbtghbfxz0xswqf9x7mb · succeeded ─────────────────────────────────────────────
import os
try:
    exec(open(os.environ["CS_PLUGINS"] + "/claude-science/skills/sci-core-figure-style/kernel.py", "rb").read())
except (KeyError, OSError):
    print("figure helpers not loaded")
    apply_figure_style = set_frame = panel_letter = goodness_arrow = check_figure = render_check = panel_crops = lambda *a, **k: {}
import matplotlib.pyplot as plt, numpy as np
apply_figure_style()
fig=plt.figure(figsize=(7.2,3.6))
a1=fig.add_axes([0.03,0.2,0.40,0.68]); cax=fig.add_axes([0.06,0.1,0.34,0.03]); a2=fig.add_axes([0.58,0.12,0.40,0.76])
m=np.where(tree,d21,np.nan)
im=a1.imshow(np.clip(m,-0.1,0.4),cmap="magma_r",vmin=-0.1,vmax=0.4,interpolation="nearest")
a1.set_xticks([]);a1.set_yticks([]); set_frame(a1,"boxed")
a1.set_title("Forest greenness drop, 20 June 2021",loc="left")
cb=fig.colorbar(im,cax=cax,orientation="horizontal"); cb.set_label("NDVI drop vs. quiet years (white: not forest or cloud)")
yrs=[d[:4] for d in tab.date]; vals=tab.share_drop_gt_0p15.values
cols=["#C44E00" if y=="2021" else "#9A9A9A" for y in yrs]
a2.bar(yrs,vals,color=cols,width=0.65)
for x,v in zip(yrs,vals): a2.text(x,v+0.12,f"{v:g}",ha="center",fontsize=7)
a2.set_ylabel("Forest with NDVI drop > 0.15 (%)")
a2.set_title("2021 stands out, as Ontario's record says",loc="left")
a2.set_ylim(0,6.5); a2.margins(x=0.04)
panel_letter(a1,"a",dx=-0.06); panel_letter(a2,"b",dx=-0.2)
# Shows: Two panels. a: map of NDVI drop on 20 June 2021 over forest in tile 17TQK. b: bar chart, year across, % forest with NDVI drop >0.15 up; 2021 is 5.5% vs 0.2-2.2% in other years.
# Changed: layout only (colour bar moved under the map, wider gap between panels, shorter labels).
# Methods:
# 1. Sentinel-2 L2A scenes (AWS open data) for tile 17TQK, one clear early-summer date per year 2019-2025 (14 Jun to 1 Jul).
# 2. NDVI from bands B04 and B08, averaged to about 80 m; clouds and shadow removed with the scene classification layer.
# 3. Forest = ESA WorldCover 2021 tree class. Baseline = per-pixel median NDVI of 2019, 2023, 2024 and 2025 (quiet years).
# 4. Drop = baseline minus that year's NDVI; panel b counts forest pixels with a drop above 0.15, among clear pixels.
# 5. Baseline years are part of their own baseline, so their shares are biased low; 2020 and 2022 are not.
fig.savefig("spongy_moth_feasibility_17TQK.png")
check_figure(fig,"spongy_moth_feasibility_17TQK.png",final_width_in=7.2,min_pt=7)
plt.close(fig)

