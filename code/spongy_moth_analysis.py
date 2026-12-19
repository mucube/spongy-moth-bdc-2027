#!/usr/bin/env python3
# Claude Science — the python cells of one conversation, exported 2026-12-19 19:54 UTC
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

# ── cell 8 · run_07x12fj0p797mg27aq0v2744qk · succeeded ─────────────────────────────────────────────
import requests, json
for u in ["https://ws.lioservices.lrc.gov.on.ca/arcgis2/rest/services?f=json",
          "https://ws.lioservices.lrc.gov.on.ca/arcgis1071a/rest/services?f=json",
          "https://ws.lioservices.lrc.gov.on.ca/arcgis1071a/rest/services/LIO_OPEN_DATA?f=json"]:
    try:
        r=requests.get(u,timeout=30); print(u,r.status_code); print(r.text[:1500])
    except Exception as e: print(u,e)

# ── cell 9 · run_v6kkbsngtxc6sd605abqrnw2ad · succeeded ─────────────────────────────────────────────
import requests
base="https://ws.lioservices.lrc.gov.on.ca/arcgis2/rest/services/LIO_OPEN_DATA"
hits=[]
for i in range(1,11):
    j=requests.get(f"{base}/LIO_Open{i:02d}/MapServer?f=json",timeout=60).json()
    for L in j.get("layers",[]):
        n=L["name"]
        if any(k in n.lower() for k in ["insect","forest","disturb","pest","defol"]):
            hits.append((i,L["id"],n))
for h in hits: print(h)

# ── cell 10 · run_mtm71t894r0d7y3ke0ztac2dba · succeeded ────────────────────────────────────────────
L=f"{base}/LIO_Open07/MapServer/19"
j=requests.get(L+"?f=json",timeout=60).json()
print(j.get("maxRecordCount"), j.get("geometryType"))
for f in j["fields"]: print(f["name"],f["type"],f.get("alias"))
q=requests.get(L+"/query",params=dict(where="1=1",outFields="*",returnGeometry="false",resultRecordCount=3,f="json"),timeout=60).json()
for ft in q.get("features",[]): print(ft["attributes"])

# ── cell 11 · run_3me1a9g3cbgnkbsd96wpbvgehp · failed — kept as far as the statement that failed in the chat, since later cells may use what it set before that; a re-run prints its error and goes on ──
try:
    import pandas as pd
    q=requests.get(L+"/query",params=dict(where="YEAR_OF_EVENT>=2015",outFields="FOREST_INSECT_NAME,YEAR_OF_EVENT,FOREST_DAMAGE_RANKING",
      groupByFieldsForStatistics="FOREST_INSECT_NAME,YEAR_OF_EVENT,FOREST_DAMAGE_RANKING",
      outStatistics='[{"statisticType":"sum","onStatisticField":"SYSTEM_CALCULATED_AREA","outStatisticFieldName":"area"},{"statisticType":"count","onStatisticField":"OBJECTID","outStatisticFieldName":"n"}]',f="json"),timeout=120).json()
    st=pd.DataFrame([f["attributes"] for f in q["features"]])
    st["ha"]=st.area/1e4
except Exception:
    __import__("builtins").print("cell 11 failed; going on:", __import__("builtins").ascii(__import__("sys").exc_info()[1]))

# ── cell 12 · run_bx685kzmam8tyekdtfqmxpy08r · succeeded ────────────────────────────────────────────
print(str(q)[:800])

# ── cell 13 · run_p7vbk8paqjjk104366j0f94b11 · succeeded ────────────────────────────────────────────
st.columns=[c.upper() for c in st.columns]
st["HA"]=st.AREA/1e4
print(sorted(st.FOREST_INSECT_NAME.unique()))
gm=st[st.FOREST_INSECT_NAME.str.contains("ypsy|pongy|LDD|dispar",case=False,na=False)]
print(gm.pivot_table(index="YEAR_OF_EVENT",columns="FOREST_DAMAGE_RANKING",values="HA",aggfunc="sum").round(0))
print(gm.groupby("YEAR_OF_EVENT")[["N","HA"]].sum().round(0))
ftc=st[st.FOREST_INSECT_NAME.str.contains("Tent",case=False,na=False)]
print(ftc.groupby(["FOREST_INSECT_NAME","YEAR_OF_EVENT"])[["HA"]].sum().round(0).tail(20))

# ── cell 14 · run_72dd20p0j1cv7xyad83k94n290 · cancelled — left out: it did not succeed, so a re-run skips it ──

# ── cell 15 · run_e2bxtz7dcyhjhwtdgsmr7362vh · succeeded ────────────────────────────────────────────
import requests, json
H={"User-Agent":"student-research-script"}
t=requests.get("https://api.inaturalist.org/v1/taxa",params={"q":"Lymantria dispar","rank":"species"},headers=H,timeout=60).json()
for r in t["results"][:3]: print(r["id"],r["name"],r.get("preferred_common_name"),r["observations_count"])
p=requests.get("https://api.inaturalist.org/v1/places/autocomplete",params={"q":"Ontario"},headers=H,timeout=60).json()
for r in p["results"][:5]: print(r["id"],r["display_name"],r.get("admin_level"))

# ── cell 16 · run_7vp828q3f7cxk3nyqaanjs7nh6 · succeeded ────────────────────────────────────────────
import requests, pandas as pd, os, time
H={"User-Agent":"student-research-script"}
rows=[]; idab=0
while True:
    for t in range(4):
        try:
            j=requests.get("https://api.inaturalist.org/v1/observations",params=dict(taxon_id=47802,place_id=6883,per_page=200,order_by="id",order="asc",id_above=idab,
               fields="id,observed_on,location,quality_grade,annotations,positional_accuracy,obscured"),headers=H,timeout=90).json(); break
        except Exception as e: time.sleep(5)
    res=j.get("results",[])
    if not res: break
    for r in res:
        loc=r.get("location")
        stage=None
        for a in r.get("annotations") or []:
            if a.get("controlled_attribute_id")==1: stage=a.get("controlled_value_id")
        rows.append(dict(id=r["id"],date=r.get("observed_on"),lat=float(loc.split(",")[0]) if loc else None,lon=float(loc.split(",")[1]) if loc else None,
                         qg=r.get("quality_grade"),stage=stage,acc=r.get("positional_accuracy"),obsc=r.get("obscured")))
    idab=res[-1]["id"]; time.sleep(1.0)
df=pd.DataFrame(rows); df["year"]=pd.to_datetime(df.date,errors="coerce").dt.year
df.to_csv(os.environ["CS_WORKDIR"]+"/.cache/inat_ldd_ontario.csv",index=False)
print(len(df)); print(df.groupby("year").size().tail(15)); print(df.qg.value_counts()); print(df.stage.value_counts())

# ── cell 17 · run_h5kfa889vknpd5zt8dd760z82y · succeeded ────────────────────────────────────────────
import requests, pandas as pd, io, os
B="https://noaa-ghcn-pds.s3.amazonaws.com"
txt=requests.get(B+"/ghcnd-stations.txt",timeout=120).text
st=pd.read_fwf(io.StringIO(txt),colspecs=[(0,11),(12,20),(21,30),(31,37),(38,40),(41,71)],names=["id","lat","lon","elev","state","name"])
inv=pd.read_fwf(io.StringIO(requests.get(B+"/ghcnd-inventory.txt",timeout=120).text),colspecs=[(0,11),(31,35),(36,40),(41,45)],names=["id","el","first","last"])
on=st[(st.state=="ON")&(st.lat<46.5)&(st.lat>42)]
ok=inv[(inv.el.isin(["TMAX","PRCP"]))&(inv["first"]<=2012)&(inv["last"]>=2026)].groupby("id").el.nunique()
on=on[on.id.isin(ok[ok==2].index)]
print(len(on)); print(on.to_string())
on.to_csv(os.environ["CS_WORKDIR"]+"/.cache/ghcn_on_stations.csv",index=False)

# ── cell 18 · run_jvx3h3ycnkfag77qt8eqjqavav · succeeded ────────────────────────────────────────────
import requests, pandas as pd, io, os
C=os.environ["CS_WORKDIR"]+"/.cache"
st=pd.read_csv(C+"/ghcn_on_stations.csv")
B="https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/"
out=[]
for sid in st.id:
    try:
        d=pd.read_csv(io.StringIO(requests.get(B+sid+".csv",timeout=120).text),dtype={"DATA_VALUE":float},usecols=["ID","DATE","ELEMENT","DATA_VALUE","Q_FLAG"])
    except Exception as e: print(sid,e); continue
    d=d[(d.ELEMENT.isin(["TMAX","TMIN","PRCP"]))&(d.Q_FLAG.isna())]
    d["date"]=pd.to_datetime(d.DATE.astype(str),format="%Y%m%d"); d=d[d.date.dt.year>=2008]
    d["year"]=d.date.dt.year; d["mo"]=d.date.dt.month
    out.append(d[["ID","date","year","mo","ELEMENT","DATA_VALUE"]])
w=pd.concat(out); w.to_parquet(C+"/ghcn_on_daily.parquet")
s=w[w.mo.isin([6,7,8])]
agg=s.groupby(["ID","year","ELEMENT"]).agg(v=("DATA_VALUE","mean"),n=("DATA_VALUE","size")).reset_index()
agg=agg[agg.n>=80]
pv=agg.pivot_table(index=["ID","year"],columns="ELEMENT",values="v").reset_index()
pv["TMAX_C"]=pv.TMAX/10; pv["PRCP_mm_JJA"]=pv.PRCP/10*92
pv.to_csv(C+"/ghcn_summer.csv",index=False)
print(pv.groupby("year")[["TMAX_C","PRCP_mm_JJA"]].mean().round(1))

# ── cell 19 · run_70y1qfzm23ynbvek0xggc2pd09 · succeeded ────────────────────────────────────────────
import requests, os, geopandas as gpd, pandas as pd, time
from shapely.geometry import shape
from concurrent.futures import ThreadPoolExecutor
C=os.environ["CS_WORKDIR"]+"/.cache"
L="https://ws.lioservices.lrc.gov.on.ca/arcgis2/rest/services/LIO_OPEN_DATA/LIO_Open07/MapServer/19"
def chunk_get(chunk):
    for t in range(8):
        try:
            r=requests.post(L+"/query",data=dict(objectIds=",".join(map(str,chunk)),outFields="OBJECTID,FOREST_INSECT_NAME,YEAR_OF_EVENT,FOREST_DAMAGE_RANKING",
                outSR=3161,maxAllowableOffset=5,f="geojson"),timeout=300)
            fs=r.json()["features"]
            return gpd.GeoDataFrame.from_features(fs,crs=3161)
        except Exception as e: time.sleep(2+3*t)
    print("FAILED chunk starting",chunk[0]); return None
def fetch(where,cs=250):
    ids=sorted(requests.get(L+"/query",params=dict(where=where,returnIdsOnly="true",f="json"),timeout=120).json()["objectIds"])
    chunks=[ids[i:i+cs] for i in range(0,len(ids),cs)]
    with ThreadPoolExecutor(6) as ex: parts=list(ex.map(chunk_get,chunks))
    g=pd.concat([p for p in parts if p is not None],ignore_index=True)
    print(where, "ids",len(ids),"got",len(g)); return g
gm=fetch("FOREST_INSECT_NAME='Gypsy Moth' AND YEAR_OF_EVENT>=2017"); gm.to_parquet(C+"/ldd_polys.parquet")
ftc=fetch("FOREST_INSECT_NAME='Forest Tent Caterpillar' AND YEAR_OF_EVENT>=2019"); ftc.to_parquet(C+"/ftc_polys.parquet")
for name,g in [("LDD",gm),("FTC",ftc)]:
    g["ha"]=g.area/1e4
    print(name); print(g.groupby(["YEAR_OF_EVENT","FOREST_DAMAGE_RANKING"]).agg(n=("ha","size"),ha=("ha","sum")).round(0))

# ── cell 20 · run_4g5jk5jdpkrpp9v9117y3me4da · succeeded ────────────────────────────────────────────
import geopandas as gpd, numpy as np, os, pandas as pd
C=os.environ["CS_WORKDIR"]+"/.cache"
g=gpd.read_parquet(C+"/ldd_polys.parquet")
g["ha"]=g.area/1e4
c=g.to_crs(4326).centroid
g["lon"]=c.x; g["lat"]=c.y
for yr in [2020,2021,2022]:
    s=g[g.YEAR_OF_EVENT==yr]
    t=s.groupby([(s.lat*2).round()/2,(s.lon*2).round()/2]).ha.sum().sort_values(ascending=False)
    print(yr, "bbox", s.lon.min().round(2),s.lon.max().round(2),s.lat.min().round(2),s.lat.max().round(2)); print((t/1000).round(1).head(15))

# ── cell 21 · run_gfmf0np072vy32n82k79qsamnj · failed — left out: it did not succeed, so a re-run skips it ──

# ── cell 22 · run_y37wy4ww2aepq9x5we1ay3me38 · cancelled — left out: it did not succeed, so a re-run skips it ──

# ── cell 23 · run_1fm0e4pdnwrnc104k5sgd884wg · succeeded ────────────────────────────────────────────
import requests, pandas as pd, os
H={"User-Agent":"student-research-script"}
out={}
for name,tid in [("insecta",47158),("lepidoptera",47157)]:
    j=requests.get("https://api.inaturalist.org/v1/observations/histogram",params=dict(taxon_id=tid,place_id=6883,date_field="observed",interval="year",d1="2012-01-01",d2="2026-12-31",quality_grade="research"),headers=H,timeout=120).json()
    out[name]={int(k[:4]):v for k,v in j["results"]["year"].items()}
eff=pd.DataFrame(out); eff.index.name="year"
eff.to_csv(os.environ["CS_WORKDIR"]+"/.cache/inat_effort_ontario.csv"); print(eff)

# ── cell 24 · run_r0w0ewj58p5krm61jqh7vgq4xz · succeeded ────────────────────────────────────────────
import os, numpy as np, pandas as pd, geopandas as gpd
from sklearn.metrics import roc_auc_score
from sklearn.linear_model import LogisticRegression
C=os.environ["CS_WORKDIR"]+"/.cache"
g=gpd.read_parquet(C+"/ldd_polys.parquet")  # EPSG:3161
g["ha"]=g.area/1e4; c=g.centroid
g["cx"]=(c.x//20000).astype(int); g["cy"]=(c.y//20000).astype(int)
dmg=g.groupby(["YEAR_OF_EVENT","cx","cy"]).ha.sum().rename("ha").reset_index().rename(columns={"YEAR_OF_EVENT":"year"})
ob=pd.read_csv(C+"/inat_ldd_ontario.csv").dropna(subset=["lat","lon","year"])
ob=ob[ob.qg=="research"]
p=gpd.GeoSeries(gpd.points_from_xy(ob.lon,ob.lat),crs=4326).to_crs(3161)
ob["cx"]=(p.x.values//20000).astype(int); ob["cy"]=(p.y.values//20000).astype(int); ob["year"]=ob.year.astype(int)
ob["eggs"]=(ob.stage==7).astype(int); ob["larva"]=(ob.stage==6).astype(int)
oc=ob.groupby(["year","cx","cy"]).agg(nobs=("id","size"),eggs=("eggs","sum")).reset_index()
# universe: cells with any damage 2017-2024 or any iNat obs (southern Ontario)
cells=pd.concat([dmg[["cx","cy"]],oc[["cx","cy"]]]).drop_duplicates()
rows=[]
for t in range(2017,2026):
    d=cells.copy(); d["year"]=t
    d=d.merge(oc[oc.year==t][["cx","cy","nobs","eggs"]],how="left",on=["cx","cy"]).merge(
        dmg[dmg.year==t][["cx","cy","ha"]].rename(columns={"ha":"ha_t"}),how="left",on=["cx","cy"]).merge(
        dmg[dmg.year==t+1][["cx","cy","ha"]].rename(columns={"ha":"ha_next"}),how="left",on=["cx","cy"])
    rows.append(d)
D=pd.concat(rows).fillna(0)
D["hit_next"]=(D.ha_next>=100).astype(int)  # 100 ha or more damaged next year
D["x_obs"]=np.log1p(D.nobs); D["x_eggs"]=np.log1p(D.eggs); D["x_dmg"]=np.log1p(D.ha_t)
print("cells:",len(cells))
res=[]
for t in range(2018,2023):
    d=D[D.year==t]
    if d.hit_next.nunique()<2: continue
    r=dict(year_t=t,next=t+1,cells_hit_next=int(d.hit_next.sum()),n=len(d),
           auc_inat=roc_auc_score(d.hit_next,d.x_obs),auc_eggs=roc_auc_score(d.hit_next,d.x_eggs),
           auc_dmg_this_year=roc_auc_score(d.hit_next,d.x_dmg))
    # new cells only: no damage this year
    nn=d[d.ha_t<100]
    if nn.hit_next.nunique()==2: r["auc_inat_newcells"]=roc_auc_score(nn.hit_next,nn.x_obs); r["new_cells_hit"]=int(nn.hit_next.sum())
    res.append(r)
R=pd.DataFrame(res).round(3); print(R.to_string(index=False))
D.to_csv(C+"/earlywarning_cells.csv",index=False)
# provincial series
eff=pd.read_csv(C+"/inat_effort_ontario.csv",index_col=0)
yr=ob.groupby("year").size().rename("ldd_obs").to_frame().join(eff)
yr["per1000_lep"]=(yr.ldd_obs/yr.lepidoptera*1000).round(1)
yr=yr.join(g.groupby("YEAR_OF_EVENT").ha.sum().rename("aerial_ha"))
w=pd.read_csv(C+"/ghcn_summer.csv").groupby("year")[["TMAX_C","PRCP_mm_JJA"]].mean().round(1)
yr=yr.join(w); print(yr.loc[2015:].to_string())
yr.to_csv(C+"/province_series.csv")

# ── cell 25 · run_vqjmrt71qg9ksp2q0d1rmmegtg · succeeded ────────────────────────────────────────────
import requests, math, pandas as pd, os, time
H={"User-Agent":"student-research-script"}
def deg2tile(lat,lon,z):
    n=2**z; x=int((lon+180)/360*n); y=int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n); return x,y
z=7
x0,y0=deg2tile(47.0,-84.0,z); x1,y1=deg2tile(41.6,-74.3,z)
print("tiles",x0,x1,y0,y1)
rows=[]
for yr in range(2017,2027):
    for x in range(x0,x1+1):
        for y in range(y0,y1+1):
            for t in range(4):
                try:
                    j=requests.get(f"https://api.inaturalist.org/v1/grid/{z}/{x}/{y}.grid.json",params=dict(taxon_id=47157,year=yr,quality_grade="research"),headers=H,timeout=60).json(); break
                except Exception: time.sleep(3); j={}
            for k,v in (j.get("data") or {}).items():
                rows.append(dict(year=yr,lat=float(v["latitude"]),lon=float(v["longitude"]),n=int(v["cellCount"])))
            time.sleep(0.5)
E=pd.DataFrame(rows); E.to_csv(os.environ["CS_WORKDIR"]+"/.cache/inat_lep_grid.csv",index=False)
print(len(E)); print(E.groupby("year").n.sum())

# ── cell 26 · run_3m6kh63g26v65rc74nehv935eb · succeeded ────────────────────────────────────────────
import requests, xml.etree.ElementTree as ET, os, geopandas as gpd, pandas as pd
from shapely.geometry import shape
from concurrent.futures import ThreadPoolExecutor
C=os.environ["CS_WORKDIR"]+"/.cache"
B="https://sentinel-cogs.s3.us-west-2.amazonaws.com"; ns={"s":"http://s3.amazonaws.com/doc/2006-03-01/"}
def ls(prefix):
    t=ET.fromstring(requests.get(B,params={"list-type":"2","prefix":prefix,"delimiter":"/"},timeout=60).content)
    return [c.find("s:Prefix",ns).text for c in t.findall("s:CommonPrefixes",ns)]
cands=["17/T/"+s for s in ["MH","MJ","NH","NJ","NK","PJ","PK","PL","QK","QL","LH","MK","NL"]]+["18/T/"+s for s in ["TP","TQ","UP","UQ","TN","UN","VP","VQ"]]
def foot(sq):
    dirs=ls(f"sentinel-s2-l2a-cogs/{sq}/2021/7/")+ls(f"sentinel-s2-l2a-cogs/{sq}/2021/8/")
    for d in dirs[:8]:
        n=d.rstrip("/").split("/")[-1]
        j=requests.get(f"{B}/{d}{n}.json",timeout=60).json()
        if j["properties"].get("s2:nodata_pixel_percentage",100)<1:
            return sq, shape(j["geometry"]), j["properties"]["proj:epsg"]
    return sq,None,None
with ThreadPoolExecutor(8) as ex: res=list(ex.map(foot,cands))
tiles=gpd.GeoDataFrame([dict(tile=s,epsg=e,geometry=g) for s,g,e in res if g is not None],crs=4326).to_crs(3161)
g=gpd.read_parquet(C+"/ldd_polys.parquet"); g["ha"]=g.area/1e4
pts=gpd.GeoDataFrame(g[["YEAR_OF_EVENT","ha"]],geometry=g.centroid,crs=3161)
j=gpd.sjoin(pts,tiles[["tile","geometry"]],predicate="within")
t=j.pivot_table(index="tile",columns="YEAR_OF_EVENT",values="ha",aggfunc="sum").fillna(0)/1000
print(t[[2019,2020,2021,2022]].round(1).sort_values(2021,ascending=False).to_string())
print("no full scene:",[s for s,gg,e in res if gg is None])
tiles.to_parquet(C+"/s2_tiles.parquet")

# ── cell 27 · run_7ss5b1ep1wraj1s52z1kwhcwf4 · succeeded ────────────────────────────────────────────
import os, sys
TILES=["17/T/QK","18/T/UQ","17/T/NK","17/T/PK","17/T/NJ","17/T/QL","17/T/NH","17/T/MH"]
sys.argv=["x"]
exec(open(os.environ["CS_WORKDIR"]+"/s2_composites.py").read())

# ── cell 28 · run_0zzk85vnx7149n6jrmm2jcb7td · succeeded ────────────────────────────────────────────
import os, sys
TILES=["17/T/MH","17/T/NH","17/T/QL","17/T/NJ"]
sys.argv=["x"]
exec(open(os.environ["CS_WORKDIR"]+"/s2_composites.py").read())

# ── cell 29 · run_8y3schnxnng04bhvc1j8v6t9p2 · succeeded ────────────────────────────────────────────
import os, sys
TILES=["17/T/PK","17/T/NK","18/T/UQ"]
sys.argv=["x"]
exec(open(os.environ["CS_WORKDIR"]+"/s2_composites.py").read())

# ── cell 30 · run_xxp8n3ac6k6m2f7dner4mpvmz2 · succeeded ────────────────────────────────────────────
import os, numpy as np, pandas as pd, geopandas as gpd
from sklearn.metrics import roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
C=os.environ["CS_WORKDIR"]+"/.cache"
D=pd.read_csv(C+"/earlywarning_cells.csv")
E=pd.read_csv(C+"/inat_lep_grid.csv")
p=gpd.GeoSeries(gpd.points_from_xy(E.lon,E.lat),crs=4326).to_crs(3161)
E["cx"]=(p.x.values//20000).astype(int); E["cy"]=(p.y.values//20000).astype(int)
ef=E.groupby(["year","cx","cy"]).n.sum().rename("lep").reset_index()
D=D.merge(ef,how="left",on=["year","cx","cy"]).fillna({"lep":0})
D["x_eff"]=np.log1p(D.lep)
D["x_share"]=np.log((D.nobs+0.5)/(D.lep+D.nobs+1))
res=[]
for t in range(2018,2023):
    d=D[D.year==t]
    m=make_pipeline(StandardScaler(),LogisticRegression())
    # fit on other years, test on this year (leave-one-year-out)
    tr=D[(D.year!=t)&(D.year.between(2017,2022))]
    m.fit(tr[["x_eff","x_obs"]],tr.hit_next); p_both=m.predict_proba(d[["x_eff","x_obs"]])[:,1]
    m2=make_pipeline(StandardScaler(),LogisticRegression()).fit(tr[["x_eff"]],tr.hit_next); p_eff=m2.predict_proba(d[["x_eff"]])[:,1]
    m3=make_pipeline(StandardScaler(),LogisticRegression()).fit(tr[["x_eff","x_obs","x_dmg"]],tr.hit_next); p_all=m3.predict_proba(d[["x_eff","x_obs","x_dmg"]])[:,1]
    m4=make_pipeline(StandardScaler(),LogisticRegression()).fit(tr[["x_eff","x_dmg"]],tr.hit_next); p_nod=m4.predict_proba(d[["x_eff","x_dmg"]])[:,1]
    res.append(dict(t=t,next=t+1,hit=int(d.hit_next.sum()),
        auc_effort_only=roc_auc_score(d.hit_next,p_eff),auc_effort_plus_sightings=roc_auc_score(d.hit_next,p_both),
        auc_effort_plus_damage=roc_auc_score(d.hit_next,p_nod),auc_all_three=roc_auc_score(d.hit_next,p_all),
        auc_share=roc_auc_score(d.hit_next,d.x_share)))
R=pd.DataFrame(res).round(3); print(R.to_string(index=False))
# pooled coefficient sign check
tr=D[D.year.between(2018,2021)]
m=make_pipeline(StandardScaler(),LogisticRegression()).fit(tr[["x_eff","x_obs","x_dmg"]],tr.hit_next)
print("std coefs eff, sightings, damage:",m[-1].coef_.round(2))
R.to_csv("earlywarning_auc_by_year.csv",index=False)
D.to_csv(C+"/earlywarning_cells2.csv",index=False)

# ── cell 31 · run_q9xxkc1bc15fhjq5yrhptse428 · succeeded ────────────────────────────────────────────
import os, numpy as np, pandas as pd
from scipy.stats import spearmanr
C=os.environ["CS_WORKDIR"]+"/.cache"
y=pd.read_csv(C+"/province_series.csv",index_col=0)
y["aerial_ha"]=y.aerial_ha.fillna(0)
y["next_ha"]=y.aerial_ha.shift(-1)
y["growth_next"]=np.log10((y.next_ha+100)/(y.aerial_ha+100))
y["rate_growth"]=np.log10(y.per1000_lep/y.per1000_lep.shift(1))
d=y.loc[2016:2023].copy()
print(d[["TMAX_C","PRCP_mm_JJA","aerial_ha","next_ha","growth_next","per1000_lep","rate_growth"]].round(2).to_string())
for v in ["TMAX_C","PRCP_mm_JJA","per1000_lep","rate_growth"]:
    r=spearmanr(d[v],d.growth_next,nan_policy="omit"); print(v,"vs next-year growth: rho",round(r.statistic,2),"p",round(r.pvalue,3),"n",d[v].notna().sum())
# rate this year vs damage this year
r=spearmanr(y.loc[2017:2024,"per1000_lep"],y.loc[2017:2024,"aerial_ha"]); print("rate vs same-year damage rho",round(r.statistic,2),"p",round(r.pvalue,3))
w=pd.read_csv(C+"/ghcn_summer.csv").groupby("year")[["TMAX_C","PRCP_mm_JJA"]].mean()
clim=w.loc[2008:2025]
print("JJA rain 2008-2025 mean",round(clim.PRCP_mm_JJA.mean(),1),"rank of 2025 (1=driest):",int(clim.PRCP_mm_JJA.rank().loc[2025]),"of",len(clim))
print("JJA Tmax rank of 2025 (1=hottest):",int(clim.TMAX_C.rank(ascending=False).loc[2025]))
y.to_csv("province_series.csv")

# ── cell 32 · run_6cazsrw9h1d4hz4fh8fy3k1xjr · succeeded ────────────────────────────────────────────
import os
try:
    exec(open(os.environ["CS_PLUGINS"] + "/claude-science/skills/sci-core-figure-style/kernel.py", "rb").read())
except (KeyError, OSError):
    print("figure helpers not loaded")
    apply_figure_style = set_frame = panel_letter = goodness_arrow = check_figure = render_check = panel_crops = lambda *a, **k: {}
import numpy as np, pandas as pd, matplotlib.pyplot as plt
y=pd.read_csv("province_series.csv",index_col=0).loc[2017:2026]
y.loc[2025,"aerial_ha"]=0.0
print(y[["aerial_ha","per1000_lep","PRCP_mm_JJA","TMAX_C"]].round(1).to_string())
apply_figure_style()
fig,ax=plt.subplots(3,1,figsize=(3.5,4.6),sharex=True,gridspec_kw=dict(hspace=0.35))
yrs=y.index.values
a=ax[0]; v=y.aerial_ha.values/1000
a.bar(yrs,np.where(v>0,v,np.nan),color="#C44E00",width=0.7); a.set_yscale("log"); a.set_ylim(0.3,4000)
a.set_yticks([1,10,100,1000]); a.set_yticklabels(["1k","10k","100k","1M"])
a.set_ylabel("Area stripped\n(ha, aerial survey)")
for x,val in zip(yrs,v):
    if val==0: a.text(x,0.45,"none",ha="center",fontsize=7,color="#6B6B6B",rotation=90)
a.text(2026,4.5,"prelim.",ha="center",fontsize=7,color="#6B6B6B")
a.set_title("The 2021 outbreak and what came before it",loc="left")
b=ax[1]; b.plot(yrs,y.per1000_lep,marker="o",color="#2A5C8A"); b.set_ylabel("Sightings per 1,000\nmoth photos")
b.set_ylim(0,45)
c=ax[2]; cols=["#8C6D31" if r<200 else "#9A9A9A" for r in y.PRCP_mm_JJA]
c.bar(yrs,y.PRCP_mm_JJA,color=cols,width=0.7); c.axhline(262.5,color="#333333",lw=0.8,ls="--")
c.text(2016.6,268,"2008-25 average",fontsize=7,va="bottom")
c.set_ylabel("Summer rain\n(mm, Jun-Aug)"); c.set_ylim(0,360)
c.set_xticks(yrs); c.set_xticklabels([str(t)[2:] for t in yrs]); c.set_xlabel("Year (20xx)")
for i,l in enumerate("abc"): panel_letter(ax[i],l,dx=-0.27)
# Shows: Three stacked panels, year across 2017-2026. a: aerial-survey spongy moth area (log). b: iNaturalist sightings per 1,000 moth/butterfly photos. c: Jun-Aug rain. Damage peaked 2021 (1.79M ha); sightings rate peaked 2021 (39.4) and rose to 12.9 in 2026; 2025 was the driest summer.
# Methods:
# 1. Area: sum of Ontario Forest Insect Damage Event polygons for spongy moth (gypsy moth) by year, light and moderate-severe; 2025 had no polygons; 2026 is preliminary.
# 2. Sightings: research-grade iNaturalist records of Lymantria dispar in Ontario per 1,000 research-grade Lepidoptera records in Ontario that year.
# 3. Rain: June-August total, mean of 69 GHCN-Daily stations in southern Ontario (quality-flagged values removed, station-years with 80+ days).
# 4. Dashed line: 2008-2025 average of that station mean; brown bars are summers under 200 mm.
fig.savefig("fig2_timeline.png")
check_figure(fig,"fig2_timeline.png",final_width_in=3.5,min_pt=7)
plt.close(fig)

# ── cell 33 · run_bhnd6j26ggdwjr8g6fxnmhp99t · succeeded ────────────────────────────────────────────
import os
try:
    exec(open(os.environ["CS_PLUGINS"] + "/claude-science/skills/sci-core-figure-style/kernel.py", "rb").read())
except (KeyError, OSError):
    print("figure helpers not loaded")
    apply_figure_style = set_frame = panel_letter = goodness_arrow = check_figure = render_check = panel_crops = lambda *a, **k: {}
import numpy as np, pandas as pd, matplotlib.pyplot as plt
y=pd.read_csv("province_series.csv",index_col=0).loc[2017:2026]
y.loc[2025,"aerial_ha"]=0.0
apply_figure_style()
fig,ax=plt.subplots(3,1,figsize=(3.5,4.6),sharex=True,gridspec_kw=dict(hspace=0.35))
yrs=y.index.values
a=ax[0]; v=y.aerial_ha.values/1000
a.bar(yrs,np.where(v>0,v,np.nan),color="#C44E00",width=0.7); a.set_yscale("log"); a.set_ylim(0.3,4000)
a.set_yticks([1,10,100,1000]); a.set_yticklabels(["1k","10k","100k","1M"])
a.set_ylabel("Area stripped\n(ha, aerial survey)")
for x,val in zip(yrs,v):
    if val==0: a.text(x,0.45,"none",ha="center",fontsize=7,color="#6B6B6B",rotation=90)
a.text(2026,4.5,"prelim.",ha="center",fontsize=7,color="#6B6B6B")
a.set_title("Damage, sightings and rain",loc="left")
b=ax[1]; b.plot(yrs,y.per1000_lep,marker="o",color="#2A5C8A"); b.set_ylabel("Sightings per 1,000\nmoth photos")
b.set_ylim(0,45)
c=ax[2]; cols=["#8C6D31" if r<200 else "#9A9A9A" for r in y.PRCP_mm_JJA]
c.bar(yrs,y.PRCP_mm_JJA,color=cols,width=0.7); c.axhline(262.5,color="#333333",lw=0.8,ls="--")
c.text(2016.6,345,"dashed: 2008-25 average",fontsize=7,va="center")
c.set_ylabel("Summer rain\n(mm, Jun-Aug)"); c.set_ylim(0,380)
c.set_xticks(yrs); c.set_xticklabels([str(t)[2:] for t in yrs]); c.set_xlabel("Year (20xx)")
for i,l in enumerate("abc"): panel_letter(ax[i],l,dx=-0.36)
# Shows: Three stacked panels, year across 2017-2026. a: aerial-survey spongy moth area (log). b: iNaturalist sightings per 1,000 moth/butterfly photos. c: Jun-Aug rain. Damage peaked 2021 (1.79M ha); sightings rate peaked 2021 (39.4) and rose to 12.9 in 2026; 2025 was the driest summer.
# Changed: shorter title, panel letters moved left, average-line label moved above the bars.
# Methods:
# 1. Area: sum of Ontario Forest Insect Damage Event polygons for spongy moth (gypsy moth) by year, light and moderate-severe; 2025 had no polygons; 2026 is preliminary.
# 2. Sightings: research-grade iNaturalist records of Lymantria dispar in Ontario per 1,000 research-grade Lepidoptera records in Ontario that year.
# 3. Rain: June-August total, mean of 69 GHCN-Daily stations in southern Ontario (quality-flagged values removed, station-years with 80+ days).
# 4. Dashed line: 2008-2025 average of that station mean; brown bars are summers under 200 mm.
fig.savefig("fig2_timeline.png")
check_figure(fig,"fig2_timeline.png",final_width_in=3.5,min_pt=7)
plt.close(fig)

# ── cell 34 · run_n1swtpezya0hvtnp79nfxj983t · succeeded ────────────────────────────────────────────
import os, numpy as np, pandas as pd
exec(open(os.environ["CS_WORKDIR"]+"/s2_analysis.py").read())
from sklearn.metrics import roc_auc_score
df,shape=load_tile("17TQK")
print(df.shape)
for y in YEARS:
    d=df[(df.year==y)&df.drop_jun.notna()]
    pos=(d.ldd>0)
    auc=roc_auc_score(pos,d.drop_jun) if pos.sum()>100 else np.nan
    sat_ha=(d.drop_jun>0.15).sum()*0.36; aer_ha=pos.sum()*0.36
    print(y,"forest px",len(d),"aerial ha",round(aer_ha),"sat ha",round(sat_ha),"AUC",round(auc,3) if auc==auc else None,
          "median drop in/out",round(d.drop_jun[pos].median(),3) if pos.sum() else None, round(d.drop_jun[~pos].median(),3))

# ── cell 35 · run_a5p7wgmpbprjmt4agnzsg4kbzx · succeeded ────────────────────────────────────────────
import os, numpy as np, pandas as pd
exec(open(os.environ["CS_WORKDIR"]+"/s2_analysis.py").read())
from sklearn.metrics import roc_auc_score
df,shape=load_tile("17TQK")
for y in [2020,2021]:
    d=df[(df.year==y)].dropna(subset=["drop_jun","drop_min","drop_ndmi","ndvi_jun","ndvi_min"])
    pos=(d.ldd>0)
    print(y,len(d),pos.mean().round(3))
    for f in ["drop_jun","drop_min","drop_ndmi","drop_aug"]:
        dd=d.dropna(subset=[f]); print("  ",f,round(roc_auc_score(dd.ldd>0,dd[f]),3))
    print("   -ndvi_min",round(roc_auc_score(pos,-d.ndvi_min),3))
    # within high-confidence: base NDVI high (broadleaf-ish summer greenness)
z=np.load(S2+"/17TQK_2021.npz"); print(z["dates_jun"], z["dates_aug"])
print(pd.Series(z["nobs_jun"].ravel()).describe())

# ── cell 36 · run_hx0je554zh4en10mpjtba4drmd · succeeded ────────────────────────────────────────────
import os, numpy as np, pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
exec(open(os.environ["CS_WORKDIR"]+"/s2_blocks.py").read())
out=[]
for t in ["17TQK","17TPK","17TMH"]:
    b,_=blocks(t); out.append(b)
B=pd.concat(out)
for (t,y),d in B[B.year.isin([2020,2021,2022])].groupby(["tile","year"]):
    lab=d.aer>=0.5
    auc=roc_auc_score(lab,d.flag) if 20<lab.sum()<len(d)-20 else np.nan
    r=spearmanr(d.flag,d.aer).statistic
    print(t,y,"blocks",len(d),"aerial>=50%",int(lab.sum()),"AUC(flag share)",round(auc,3),"rho",round(r,3),
          "mean flag in/out",round(d.flag[lab].mean(),3),round(d.flag[~lab].mean(),3))

# ── cell 37 · run_gb56ax99w53155mfpshj2cgqkx · failed — kept as far as the statement that failed in the chat, since later cells may use what it set before that; a re-run prints its error and goes on ──
try:
    import os, numpy as np, pandas as pd, geopandas as gpd
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.metrics import roc_auc_score
    C=os.environ["CS_WORKDIR"]+"/.cache"
    D=pd.read_csv(C+"/earlywarning_cells2.csv")
    X=["x_eff","x_obs","x_dmg"]
    tr=D[D.year.between(2017,2021)]
    m=make_pipeline(StandardScaler(),LogisticRegression()).fit(tr[X],tr.hit_next)
    print("std coefs",dict(zip(X,m[-1].coef_[0].round(2))))
    # check on 2022->2023 (held out)
    te=D[D.year==2022]; print("held-out 2022->2023 AUC",round(roc_auc_score(te.hit_next,m.predict_proba(te[X])[:,1]),3),"hits",int(te.hit_next.sum()))
    p26=D[D.year==2026].copy(); p26["risk"]=m.predict_proba(p26[X])[:,1]
except Exception:
    __import__("builtins").print("cell 37 failed; going on:", __import__("builtins").ascii(__import__("sys").exc_info()[1]))

# ── cell 38 · run_m08nxkt4pk0pjtktvgtb2rrjwk · succeeded ────────────────────────────────────────────
import os, numpy as np, pandas as pd, geopandas as gpd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score
C=os.environ["CS_WORKDIR"]+"/.cache"
D=pd.read_csv(C+"/earlywarning_cells2.csv")
cells=D[["cx","cy"]].drop_duplicates()
g=gpd.read_parquet(C+"/ldd_polys.parquet"); g["ha"]=g.area/1e4; c=g.centroid
g["cx"]=(c.x//20000).astype(int); g["cy"]=(c.y//20000).astype(int)
dm=g[g.YEAR_OF_EVENT==2026].groupby(["cx","cy"]).ha.sum().rename("ha_t")
ob=pd.read_csv(C+"/inat_ldd_ontario.csv").dropna(subset=["lat","lon","year"]); ob=ob[(ob.qg=="research")&(ob.year==2026)]
p=gpd.GeoSeries(gpd.points_from_xy(ob.lon,ob.lat),crs=4326).to_crs(3161)
ob["cx"]=(p.x.values//20000).astype(int); ob["cy"]=(p.y.values//20000).astype(int)
on=ob.groupby(["cx","cy"]).size().rename("nobs")
E=pd.read_csv(C+"/inat_lep_grid.csv"); E=E[E.year==2026]
pe=gpd.GeoSeries(gpd.points_from_xy(E.lon,E.lat),crs=4326).to_crs(3161)
E["cx"]=(pe.x.values//20000).astype(int); E["cy"]=(pe.y.values//20000).astype(int)
el=E.groupby(["cx","cy"]).n.sum().rename("lep")
p26=cells.set_index(["cx","cy"]).join(on).join(dm).join(el).fillna(0).reset_index()
p26["x_obs"]=np.log1p(p26.nobs); p26["x_dmg"]=np.log1p(p26.ha_t); p26["x_eff"]=np.log1p(p26.lep)
X=["x_eff","x_obs","x_dmg"]
tr=D[D.year.between(2017,2021)]
m=make_pipeline(StandardScaler(),LogisticRegression()).fit(tr[X],tr.hit_next)
print("std coefs",dict(zip(X,m[-1].coef_[0].round(2))))
te=D[D.year==2022]; print("held-out 2022->2023 AUC",round(roc_auc_score(te.hit_next,m.predict_proba(te[X])[:,1]),3),"hits",int(te.hit_next.sum()))
p26["risk"]=m.predict_proba(p26[X])[:,1]
for yy in [2019,2020,2021,2024,2025]:
    d=D[D.year==yy]; r=m.predict_proba(d[X])[:,1]
    print(yy,"->",yy+1,"mean risk",round(r.mean(),3),"cells risk>0.5",int((r>0.5).sum()),"actual hit cells",int(d.hit_next.sum()))
print(2026,"->",2027,"mean risk",round(p26.risk.mean(),3),"cells risk>0.5",int((p26.risk>0.5).sum()))
p26["x"]=p26.cx*20000+10000; p26["y"]=p26.cy*20000+10000
pt=gpd.GeoSeries(gpd.points_from_xy(p26.x,p26.y),crs=3161).to_crs(4326)
p26["lon"]=pt.x.values; p26["lat"]=pt.y.values
print(p26.sort_values("risk",ascending=False).head(12)[["lat","lon","nobs","lep","ha_t","risk"]].round(3).to_string())
p26.to_csv("outlook_2027_cells.csv",index=False)
print("2026 sightings in cells",int(p26.nobs.sum()),"cells with any",int((p26.nobs>0).sum()))

# ── cell 39 · run_fxbt9gnwg0tbjm5kwdr7jk036j · succeeded ────────────────────────────────────────────
import os, sys
TILES=["17/T/NJ","17/T/QL"]
sys.argv=["x"]
src=open(os.environ["CS_WORKDIR"]+"/s2_composites.py").read().replace("YEARS = range(2019, 2026)","YEARS = range(2025, 2018, -1)")
src=src.replace("        statics(sq)","        pass")
exec(src)

# ── cell 40 · run_fnevx2e56bh3791vd22afvm8xk · succeeded ────────────────────────────────────────────
import os
src=open(os.environ["CS_WORKDIR"]+"/s2_main.py").read().replace('TILES = ["17TQK", "18TUQ", "17TNK", "17TPK", "17TNJ", "17TQL", "17TNH", "17TMH"]','TILES = ["17TQK", "18TUQ", "17TPK", "17TMH"]')
src=src.replace('"satellite_vs_aerial_tileyear.csv"','"trial_tileyear.csv"').replace('"regreening_2021.csv"','"trial_regreen.csv"').replace('/blocks_all.parquet','/trial_blocks.parquet').replace('/recovery_pixels.parquet','/trial_recovery.parquet')
exec(src)
print(R.groupby("hits")[["d_jun","d_aug","d_jun24"]].median().round(4), R.groupby("hits").size())

# ── cell 41 · run_q7mgpeb0z594hhaxn58fkm6wm9 · succeeded ────────────────────────────────────────────
import os
exec(open(os.environ["CS_WORKDIR"]+"/s2_main.py").read())

# ── cell 42 · run_rv8pp52655qfc88dnrx9vjanhx · succeeded ────────────────────────────────────────────
import pandas as pd, os
g = pd.read_csv(os.environ["CS_WORKDIR"]+"/.cache/ghcn_summer.csv")
s = g.groupby("year").agg(n=("PRCP_mm_JJA","count"), prcp=("PRCP_mm_JJA","mean"), tmax=("TMAX_C","mean"))
print(s.round(1).tail(8))
# same stations each year?
for y in [2023, 2025, 2026]:
    print(y, g[g.year==y].PRCP_mm_JJA.describe().round(1).to_dict())

# ── cell 43 · run_a4r5yqgq0m89twpjrggesdk7fw · succeeded ────────────────────────────────────────────
import os, numpy as np
exec(open(os.environ["CS_PLUGINS"] + "/claude-science/skills/sci-core-figure-style/kernel.py","rb").read())
S2 = os.environ["CS_WORKDIR"] + "/.cache/s2"
t = "17TQK"
st = np.load(f"{S2}/{t}_static.npz")
forest = st["worldcover"] == 10
Y = {y: np.load(f"{S2}/{t}_{y}.npz") for y in [2021, 2023, 2024, 2025]}
with np.errstate(all="ignore"):
    bj = np.nanmedian(np.stack([Y[y]["ndvi_med_jun"].astype("f4") for y in [2023,2024,2025]]), 0)
    ba = np.nanmedian(np.stack([Y[y]["ndvi_med_aug"].astype("f4") for y in [2023,2024,2025]]), 0)
dj = bj - Y[2021]["ndvi_med_jun"].astype("f4"); da = ba - Y[2021]["ndvi_med_aug"].astype("f4")
aer = st["ldd_2021"] > 0
print(Y[2021].files, "dates", Y[2021]["dates_jun"] if "dates_jun" in Y[2021].files else "")
print("forest share", forest.mean().round(3), "aer share of forest", aer[forest].mean().round(3))
for nm, d in [("jun", dj), ("aug", da)]:
    v = forest & np.isfinite(d)
    print(nm, "valid", v[forest].mean().round(3), "flag in", (d[v & aer] > .15).mean().round(3), "flag out", (d[v & ~aer] > .15).mean().round(3))
# find a 40x40 km window (667 px) with most flagged forest
k = 600
ff = np.nan_to_num((dj > .15) & forest).astype(float)
cs = ff.cumsum(0).cumsum(1)
best = None
for r in range(0, 1830 - k, 50):
    for c in range(0, 1830 - k, 50):
        s = cs[r+k-1, c+k-1] - (cs[r-1, c+k-1] if r else 0) - (cs[r+k-1, c-1] if c else 0) + (cs[r-1, c-1] if r and c else 0)
        if best is None or s > best[0]: best = (s, r, c)
print("best window", best, "crs", st.files[:3] if hasattr(st, "files") else "")
print(Y[2021]["crs"], Y[2021]["tr"])

# ── cell 44 · run_ygbrgxzxct8c9vk40mbt289n1d · succeeded ────────────────────────────────────────────
import matplotlib.pyplot as plt, matplotlib as mpl
from matplotlib.lines import Line2D
apply_figure_style(sizes=(9, 8, 7))
r0, c0, k = 500, 1200, 600
sl = (slice(r0, r0+k), slice(c0, c0+k))
fsub, asub = forest[sl], aer[sl]
cmap = mpl.colormaps["YlOrBr"].copy(); cmap.set_bad("#d9d9d9")
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.75), constrained_layout=True)
for ax, d, ttl, L in zip(axs, [dj[sl], da[sl]], ["June–July 2021: leaves stripped", "August 2021: canopy grown back"], "ab"):
    m = np.where(fsub, np.clip(d, 0, 0.3), np.nan)
    im = ax.imshow(m, cmap=cmap, vmin=0, vmax=0.3, interpolation="nearest")
    ax.contour(asub.astype(float), levels=[0.5], colors="#1f4e9c", linewidths=0.6)
    ax.set_xticks([]); ax.set_yticks([]); set_frame(ax, "boxed")
    ax.set_title(ttl); panel_letter(ax, L, dx=-0.04)
    ax.plot([20, 20 + 10000/60], [k-25, k-25], color="k", lw=2); ax.text(20 + 5000/60, k-38, "10 km", ha="center", fontsize=7)
cb = fig.colorbar(im, ax=axs, shrink=0.8, pad=0.02); cb.set_label("NDVI drop below 2023–25 normal"); cb.set_ticks([0, .1, .15, .2, .3]); cb.ax.tick_params(labelsize=7)
cb.ax.axhline(0.15, color="k", lw=0.8)
axs[0].legend(handles=[Line2D([], [], color="#1f4e9c", lw=1, label="Ontario aerial survey 2021"),
                       mpl.patches.Patch(color="#d9d9d9", label="not forest")], loc="upper right", fontsize=7, frameon=True, framealpha=0.85)
# Shows: Map, 36 km square of tile 17TQK near Kingston-Ottawa, June-July vs August 2021 NDVI drop with aerial outlines. Inside outlines 7.1% of forest flagged in June vs 1.7% outside; by August flags mostly gone.
# Methods:
# 1. Sentinel-2 L2A scenes (cloud <70%), clouds removed with the scene classification layer, read at 60 m.
# 2. Per-pixel median NDVI for 10 Jun-20 Jul and 1 Aug-10 Sep 2021.
# 3. Normal = per-pixel median of the same windows in 2023-2025, after the outbreak ended.
# 4. Drop = normal minus 2021 value, shown for ESA WorldCover 2021 tree pixels only, clipped at 0-0.3.
# 5. Blue line: Ontario Forest Insect Damage Event polygons for spongy moth in 2021, rasterized to the same grid.
fig.savefig("fig1_map_17TQK_2021.png", dpi=400)
check_figure(fig, "fig1_map_17TQK_2021.png", final_width_in=7.2, min_pt=7)
plt.close(fig)

# ── cell 45 · run_d8tfk8ejcrwaa1pndc11cw1fyf · failed — kept as far as the statement that failed in the chat, since later cells may use what it set before that; a re-run prints its error and goes on ──
try:
    exec(open(os.environ["CS_WORKDIR"]+"/s2_classifier.py").read())
except Exception:
    __import__("builtins").print("cell 45 failed; going on:", __import__("builtins").ascii(__import__("sys").exc_info()[1]))

# ── cell 46 · run_f0b65ez9q79dg9b30gw5tt2v45 · succeeded ────────────────────────────────────────────
exec(open(os.environ["CS_WORKDIR"]+"/s2_classifier.py").read())
from scipy.stats import spearmanr
TY = pd.read_csv("satellite_vs_aerial_tileyear.csv")
print("tile-years", len(TY), "spearman sat vs aer", spearmanr(TY.sat_ha, TY.aer_ha))
o = TY[TY.year.isin([2020,2021,2022])]
print("outbreak yrs only", spearmanr(o.sat_ha, o.aer_ha))
pk = TY.groupby("tile").apply(lambda d: pd.Series(dict(sat_peak=d.loc[d.sat_ha.idxmax(),"year"], aer_peak=d.loc[d.aer_ha.idxmax(),"year"],
      sat21_over_quiet=d[d.year==2021].sat_ha.iloc[0]/d[d.year.isin([2024,2025])].sat_ha.mean())))
print(pk)
t21 = TY[TY.year==2021]; print("2021 flag_in/flag_out by tile", (t21.flag_in/t21.flag_out).round(2).tolist())
Ball = pd.read_parquet(C + "/blocks_all.parquet")
for y in [2022, 2023, 2024]:
    d = Ball[(Ball.year==y) & (Ball.aer==0)]
    print(y, "flag mean FTC>=0.5:", round(d[d.ftc>=.5].flag.mean(),4), "n", (d.ftc>=.5).sum(), " FTC=0:", round(d[d.ftc==0].flag.mean(),4))
d = Ball[(Ball.tile=="18TUQ")&(Ball.year==2023)]
print("18TUQ 2023 blocks", len(d), "ftc share of blocks>0", (d.ftc>0).mean().round(3), "flag in ftc", d[d.ftc>=.5].flag.mean(), "flag no ftc", d[d.ftc==0].flag.mean())

# ── cell 47 · run_e29530qczsz60hvxsc5k901ddt · succeeded ────────────────────────────────────────────
# Placebo check: is the AI seeing leaf loss, or just recognising the kind of forest that the aerial survey outlines?
# Use the same held-out-tile models, but feed each block's 2024 (quiet year) features against its 2021 label.
Ball = pd.read_parquet(C + "/blocks_all.parquet")
tr_all = Ball[Ball.year.isin([2020,2021,2022])].dropna(subset=FEATS).reset_index(drop=True)
tr_all["label"] = (tr_all.aer >= .5).astype(int)
lab21 = Ball[Ball.year==2021][["tile","block","aer"]].rename(columns={"aer":"aer21"})
res = []
for t in TY.tile.unique():
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=2026)
    tr = tr_all[tr_all.tile != t]; m.fit(tr[FEATS], tr.label)
    for fy in [2021, 2024, 2025]:
        d = Ball[(Ball.tile==t)&(Ball.year==fy)].dropna(subset=FEATS).merge(lab21, on=["tile","block"])
        y = (d.aer21>=.5).astype(int)
        if y.nunique()<2: continue
        res.append(dict(tile=t, feat_year=fy, auc=roc_auc_score(y, m.predict_proba(d[FEATS])[:,1]), auc_base=roc_auc_score(y, d.base)))
P = pd.DataFrame(res)
print(P.pivot(index="tile", columns="feat_year", values="auc").round(3))
print("pooled mean", P.groupby("feat_year").auc.mean().round(3).to_dict(), "baseline-NDVI-alone AUC", P.groupby("feat_year").auc_base.mean().round(3).to_dict())
# Model without 'base' (forest type) — change features only
FE2 = ["flag","drop_med","drop_p90","ndmi_drop","regreen","aug_drop"]
res2=[]
for t in TY.tile.unique():
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=2026)
    tr = tr_all[tr_all.tile != t]; m.fit(tr[FE2], tr.label)
    for fy in [2021, 2024]:
        d = Ball[(Ball.tile==t)&(Ball.year==fy)].dropna(subset=FE2).merge(lab21, on=["tile","block"])
        y = (d.aer21>=.5).astype(int)
        res2.append(dict(tile=t, feat_year=fy, auc=roc_auc_score(y, m.predict_proba(d[FE2])[:,1])))
P2 = pd.DataFrame(res2); print("change-only model"); print(P2.pivot(index="tile", columns="feat_year", values="auc").round(3)); print(P2.groupby("feat_year").auc.mean().round(3).to_dict())

# ── cell 48 · run_gfzyptd1mfydvmv6h82h195c08 · succeeded ────────────────────────────────────────────
rows=[]
for t in sorted(TY.tile.unique()):
    d21 = Ball[(Ball.tile==t)&(Ball.year==2021)].dropna(subset=FEATS)
    y = (d21.aer>=.5).astype(int)
    a = P[(P.tile==t)]; b = P2[(P2.tile==t)]
    rows.append(dict(tile=t, blocks=len(d21), inside=int(y.sum()), simple_flag=roc_auc_score(y, d21.flag),
        ai_full=a[a.feat_year==2021].auc.iloc[0], ai_change=b[b.feat_year==2021].auc.iloc[0],
        placebo_full_2024=a[a.feat_year==2024].auc.iloc[0], placebo_change_2024=b[b.feat_year==2024].auc.iloc[0]))
CT = pd.DataFrame(rows)
CT.loc[len(CT)] = dict(tile="mean", blocks=CT.blocks.sum(), inside=CT.inside.sum(), **CT.iloc[:,3:].mean().to_dict())
CT.to_csv("classifier_2021_with_placebo.csv", index=False); print(CT.round(3).to_string(index=False))
R = pd.read_parquet(C + "/recovery_pixels.parquet")
print(R.groupby("hits").agg(n=("d_jun","size"), d_jun=("d_jun","median"), d_aug=("d_aug","median"), d_jun24=("d_jun24","median")).round(4))
print(R.groupby(["tile","hits"]).d_jun.median().unstack().round(3))
# pixels the satellite flagged in 2021 vs not, among aerial-hit pixels
R2 = R[R.hits>=1]
print(R2.groupby("sat2021").agg(n=("d_jun","size"), d_jun=("d_jun","median"), d_aug=("d_aug","median")).round(4))
RG = pd.read_csv("regreening_2021.csv"); print("pooled back share", (RG.back*RG.n).sum()/RG.n.sum(), "excl QL", (RG.back*RG.n)[RG.tile!="17TQL"].sum()/RG.n[RG.tile!="17TQL"].sum())

# ── cell 49 · run_g1grb3b3t6yj4jk28y9nyprffj · succeeded ────────────────────────────────────────────
from scipy.stats import spearmanr
EW = pd.read_csv("earlywarning_auc_by_year.csv"); print(EW)
PS = pd.read_csv("province_series.csv")
s = PS[(PS.year>=2008)&(PS.year<=2025)][["year","PRCP_mm_JJA","TMAX_C","aerial_ha","next_ha","growth_next"]]
s2 = s[s.year>=2016]
print(s2.round(2).to_string(index=False))
print("rho rain", spearmanr(s2.PRCP_mm_JJA, s2.growth_next), "rho tmax", spearmanr(s2.TMAX_C, s2.growth_next), len(s2))
print("2026 rain rank among 2008-2026 (1 = driest):", PS[PS.year>=2008].PRCP_mm_JJA.rank().loc[PS.year==2026].values, "mean 2008-25", s.PRCP_mm_JJA.mean().round(1))

# ── cell 50 · run_6kds90hadadtjh6hmvv8m94s4c · succeeded ────────────────────────────────────────────
import matplotlib.pyplot as plt, numpy as np
from matplotlib.ticker import FuncFormatter
apply_figure_style(sizes=(9, 8, 7))
kfmt = FuncFormatter(lambda v, p: (f"{v/1e6:g}M" if v >= 1e6 else f"{v/1e3:g}k" if v >= 1e3 else f"{v:g}"))
s3 = s[(s.year>=2017)]
print("rho rain 2017-25", spearmanr(s3.PRCP_mm_JJA, s3.growth_next), "n", len(s3))

# ---------- Figure 3: satellite vs aerial, and classifier ----------
fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.1), constrained_layout=True, gridspec_kw=dict(width_ratios=[1, 1.15]))
floor = 50
grp = {"2021 (peak)": TY.year==2021, "2020 and 2022": TY.year.isin([2020,2022]), "2019, 2023–25": TY.year.isin([2019,2023,2024,2025])}
sty = {"2021 (peak)": dict(c="#b2182b", marker="o", s=26), "2020 and 2022": dict(c="#e08214", marker="s", s=20), "2019, 2023–25": dict(c="#7f7f7f", marker="^", s=18)}
for k, m in grp.items():
    d = TY[m]; x = d.aer_ha.clip(lower=floor)
    a.scatter(x, d.sat_ha, label=k, edgecolor="none", alpha=.9, **sty[k])
a.set_xscale("log"); a.set_yscale("log"); a.xaxis.set_major_formatter(kfmt); a.yaxis.set_major_formatter(kfmt)
a.set_xticks([50, 1e3, 1e4, 1e5, 1e6]); a.set_xticklabels(["none", "1k", "10k", "100k", "1M"])
a.set_xlabel("Area mapped by aerial survey (ha)"); a.set_ylabel("Forest flagged by satellite (ha)")
a.set_title("Satellite totals rise in outbreak years"); a.legend(loc="upper left", fontsize=7, handletextpad=0.2)
a.text(0.98, 0.04, "8 tiles × 7 years\nSpearman ρ = 0.42", transform=a.transAxes, ha="right", va="bottom", fontsize=7)
a.margins(0.06); panel_letter(a, "a")
ct = CT[CT.tile!="mean"].sort_values("ai_full")
yy = np.arange(len(ct))
for col, lab, mk, fc, ec in [("simple_flag","Simple rule (NDVI drop > 0.15)","o","#7f7f7f","#7f7f7f"),
                             ("ai_change","AI, change features only","s","#2166ac","#2166ac"),
                             ("ai_full","AI, all features","D","#b2182b","#b2182b"),
                             ("placebo_full_2024","AI, all features, fed 2024 images","D","white","#b2182b")]:
    b.scatter(ct[col], yy, marker=mk, s=24, facecolor=fc, edgecolor=ec, linewidth=1, label=lab, zorder=3)
b.axvline(0.5, color="#bdbdbd", lw=0.8, ls="--", zorder=1)
b.set_yticks(yy); b.set_yticklabels(ct.tile); b.set_xlabel("AUC on held-out tile, 2021 (0.5 = guessing)")
b.set_title("AI beats the simple rule on every tile"); b.set_xlim(0.38, 0.9)
b.legend(loc="lower right", fontsize=7, handletextpad=0.2, borderaxespad=0.2); panel_letter(b, "b")
b.set_ylim(-4.6, len(ct)-0.5)
# Shows: Satellite vs aerial survey: (a) log scatter, aerial ha across, satellite-flagged ha up, 56 tile-years, rho 0.42; (b) held-out-tile AUC by tile, simple rule mean 0.56, AI all features 0.72, AI change-only 0.67, placebo 2024 0.58.
# Methods: fig3_satellite_vs_aerial.png
# 1. Forest pixels (ESA WorldCover tree class) in 8 Sentinel-2 tiles, 60 m, 2019-2025.
# 2. A pixel is flagged when its June-July median NDVI is more than 0.15 below its 2023-25 median; flagged area is scaled up by the share of pixels with clear views.
# 3. Aerial area = forest pixels inside Ontario's spongy moth damage polygons for that year; years with none are drawn at "none".
# 4. (b) 1.2 km blocks labelled inside when at least half their forest lies in the 2021 aerial outline.
# 5. Gradient-boosted trees trained on 2020-2022 blocks of seven tiles and scored on the eighth; the placebo feeds the same models each block's 2024 features.
fig.savefig("fig3_satellite_vs_aerial.png", dpi=400)
check_figure(fig, "fig3_satellite_vs_aerial.png", final_width_in=7.2, min_pt=7, pictures=False)
plt.close(fig)

# ---------- Figure 4: early warning ----------
fig, ax = plt.subplots(figsize=(3.5, 2.7), constrained_layout=True)
x = np.arange(len(EW)); w = 0.2
for i, (col, lab, colr, hatch) in enumerate([("auc_effort_only","Effort only","#bdbdbd",""),("auc_effort_plus_sightings","Effort + sightings","#4393c3",""),
                                         ("auc_effort_plus_damage","Effort + this year's damage","#f4a582",""),("auc_all_three","All three","#b2182b","")]):
    ax.bar(x + (i-1.5)*w, EW[col]-0.5, bottom=0.5, width=w, color=colr, label=lab, edgecolor="white", linewidth=0.3)
ax.set_xticks(x); ax.set_xticklabels([f"{t}→{n % 100:02d}\n({h} cells)" for t, n, h in zip(EW.t, EW.next, EW.hit)])
ax.set_ylim(0.5, 1.0); ax.set_ylabel("AUC for damage next year"); ax.set_xlabel("Year of signal → year of damage")
ax.legend(loc="upper left", fontsize=7, ncol=1, handlelength=1); ax.set_title("Sightings add a little over effort alone")
# Shows: Early warning: grouped bars, AUC 0.5-1 by year pair 2018→19 to 2022→23, four models; adding sightings raises AUC over effort by 0.04-0.07 except 2022→23 (-0.005), damage helps more.
# Methods:
# 1. Ontario split into 20 km cells (486 cells with forest damage or sightings).
# 2. Label: at least 100 ha of aerial-survey spongy moth damage in the cell the next year.
# 3. Effort = log of all iNaturalist moth and butterfly records in the cell; sightings = log of spongy moth research-grade records; damage = log of this year's aerial hectares.
# 4. Logistic regression, trained on the other year pairs and tested on the one shown (leave one year out).
fig.savefig("fig4_early_warning.png", dpi=400)
check_figure(fig, "fig4_early_warning.png", final_width_in=3.5, min_pt=7, pictures=False)
plt.close(fig)

# ── cell 51 · run_9xdcr5vjb1xbre9g946hws8wv9 · succeeded ────────────────────────────────────────────
fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.1), constrained_layout=True, gridspec_kw=dict(width_ratios=[1, 1.15]))
for k, m in grp.items():
    d = TY[m]; a.scatter(d.aer_ha.clip(lower=floor), d.sat_ha, label=k, edgecolor="none", alpha=.9, **sty[k])
a.set_xscale("log"); a.set_yscale("log"); a.yaxis.set_major_formatter(kfmt)
a.set_xticks([50, 1e3, 1e4, 1e5, 1e6]); a.set_xticklabels(["none", "1k", "10k", "100k", "1M"])
a.set_xlabel("Area mapped by aerial survey (ha)"); a.set_ylabel("Forest flagged by satellite (ha)")
a.set_title("Satellite totals rise in outbreak years")
a.legend(loc="lower right", fontsize=7, handletextpad=0.2, title="56 tile-years, ρ = 0.42", title_fontsize=7)
a.margins(0.06); panel_letter(a, "a")
for col, lab, mk, fc, ec in [("simple_flag","Simple rule (NDVI drop > 0.15)","o","#7f7f7f","#7f7f7f"),
                             ("ai_change","AI, change features only","s","#2166ac","#2166ac"),
                             ("ai_full","AI, all features","D","#b2182b","#b2182b"),
                             ("placebo_full_2024","AI, all features, fed 2024 images","D","white","#b2182b")]:
    b.scatter(ct[col], yy, marker=mk, s=24, facecolor=fc, edgecolor=ec, linewidth=1, label=lab, zorder=3)
b.axvline(0.5, color="#bdbdbd", lw=0.8, ls="--", zorder=1)
b.set_yticks(yy); b.set_yticklabels(ct.tile); b.set_xlabel("AUC on held-out tile, 2021 (0.5 = guessing)")
b.set_title("AI beats the simple rule on every tile"); b.set_xlim(0.38, 0.9); b.set_ylim(-4.6, len(ct)-0.5)
b.legend(loc="lower right", fontsize=7, handletextpad=0.2, borderaxespad=0.2); panel_letter(b, "b")
# Shows: Satellite vs aerial survey: (a) log scatter, aerial ha across, satellite-flagged ha up, 56 tile-years, rho 0.42; (b) held-out-tile AUC by tile, simple rule mean 0.56, AI all features 0.72, AI change-only 0.67, placebo 2024 0.58.
# Changed: legend moved to lower right with the sample size and rho in its title.
# Methods: fig3_satellite_vs_aerial.png
# 1. Forest pixels (ESA WorldCover tree class) in 8 Sentinel-2 tiles, 60 m, 2019-2025.
# 2. A pixel is flagged when its June-July median NDVI is more than 0.15 below its 2023-25 median; flagged area is scaled up by the share of pixels with clear views.
# 3. Aerial area = forest pixels inside Ontario's spongy moth damage polygons for that year; years with none are drawn at "none".
# 4. (b) 1.2 km blocks labelled inside when at least half their forest lies in the 2021 aerial outline.
# 5. Gradient-boosted trees trained on 2020-2022 blocks of seven tiles and scored on the eighth; the placebo feeds the same models each block's 2024 features.
fig.savefig("fig3_satellite_vs_aerial.png", dpi=400)
check_figure(fig, "fig3_satellite_vs_aerial.png", final_width_in=7.2, min_pt=7, pictures=False)
plt.close(fig)

fig, ax = plt.subplots(figsize=(3.5, 2.7), constrained_layout=True)
for i, (col, lab, colr) in enumerate([("auc_effort_only","Effort only","#bdbdbd"),("auc_effort_plus_sightings","Effort + sightings","#4393c3"),
                                         ("auc_effort_plus_damage","Effort + this year's damage","#f4a582"),("auc_all_three","All three","#b2182b")]):
    ax.bar(x + (i-1.5)*w, EW[col]-0.5, bottom=0.5, width=w, color=colr, label=lab, edgecolor="white", linewidth=0.3)
ax.set_xticks(x); ax.set_xticklabels([f"{t}→{n % 100:02d}\n({h} cells)" for t, n, h in zip(EW.t, EW.next, EW.hit)])
ax.set_ylim(0.5, 1.0); ax.set_ylabel("AUC for damage next year"); ax.set_xlabel("Year of signal → year of damage")
ax.legend(loc="upper left", fontsize=7, handlelength=1); ax.set_title("Sightings help a little, damage maps more")
# Shows: Early warning: grouped bars, AUC 0.5-1 by year pair 2018→19 to 2022→23, four models; adding sightings raises AUC over effort by 0.04-0.07 except 2022→23 (-0.005), damage helps more.
# Changed: title reworded so it is true of every year pair.
# Methods: fig4_early_warning.png
# 1. Ontario split into 20 km cells (486 cells with forest damage or sightings).
# 2. Label: at least 100 ha of aerial-survey spongy moth damage in the cell the next year.
# 3. Effort = log of all iNaturalist moth and butterfly records in the cell; sightings = log of spongy moth research-grade records; damage = log of this year's aerial hectares.
# 4. Logistic regression, trained on the other year pairs and tested on the one shown (leave one year out).
fig.savefig("fig4_early_warning.png", dpi=400)
check_figure(fig, "fig4_early_warning.png", final_width_in=3.5, min_pt=7, pictures=False)
plt.close(fig)

# ── cell 52 · run_5yq4mx9avxt5q5ye3rffnq6nza · succeeded ────────────────────────────────────────────
RG = pd.read_csv("regreening_2021.csv").sort_values("back")
# ---------- Figure 5 ----------
fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.9), constrained_layout=True)
yy = np.arange(len(RG))
for i, r in enumerate(RG.itertuples()):
    a.plot([r.jun, r.aug], [i, i], color="#bdbdbd", lw=1.2, zorder=1)
a.scatter(RG.jun, yy, marker="o", color="#b35806", s=22, label="June–July 2021", zorder=3)
a.scatter(RG.aug, yy, marker="s", color="#1b7837", s=22, label="August 2021", zorder=3)
a.scatter(RG.base_aug, yy, marker="|", color="k", s=60, label="Normal August (2023–25)", zorder=4)
a.set_yticks(yy); a.set_yticklabels([f"{t} ({b*100:.0f}% back)" for t, b in zip(RG.tile, RG.back)])
a.set_xlabel("Median NDVI of pixels flagged in 2021"); a.set_title("Most stripped forest regrew by August")
a.legend(loc="lower left", fontsize=7, handletextpad=0.2, bbox_to_anchor=(0, 1.0, 1, 0.3), ncol=3, mode=None, borderaxespad=0, columnspacing=0.8) if False else a.legend(loc="center left", fontsize=7, handletextpad=0.2)
a.set_xlim(0.45, 0.9); panel_letter(a, "a", dx=-0.42)
rt = R.groupby(["tile","hits"]).d_jun.median().unstack()
pool = R.groupby("hits").d_jun.median()
for t, r in rt.iterrows():
    b.plot([0,1,2], r.values, color="#bdbdbd", lw=0.8, marker="o", ms=3, zorder=1)
b.plot([0,1,2], pool.values, color="#b2182b", lw=2, marker="D", ms=5, zorder=3, label="All 8 tiles")
b.axhline(0, color="k", lw=0.6)
b.set_xticks([0,1,2]); b.set_xticklabels(["never", "1 year", "2–3 years"]); b.set_xlim(-0.3, 2.3)
b.set_xlabel("Years inside aerial outlines, 2020–22"); b.set_ylabel("June NDVI change, 2019→2025")
b.set_title("Little lasting greenness loss"); b.text(2.25, pool.values[-1]-0.004, "all tiles\n(median)", color="#b2182b", fontsize=7, ha="right", va="top")
b.text(0.02, 0.97, "grey: one line per tile", transform=b.transAxes, fontsize=7, color="#6b6b6b", va="top")
b.margins(y=0.1); panel_letter(b, "b")
# Shows: Regrowth and recovery: (a) dumbbell by tile, June vs August 2021 median NDVI of flagged pixels, 22-80% back within 0.05 of normal; (b) June NDVI change 2019-2025 by years defoliated, medians -0.002, -0.015, -0.019.
# Methods: fig5_regrowth_recovery.png
# 1. (a) Forest pixels whose June-July 2021 NDVI fell more than 0.15 below their 2023-25 normal, per Sentinel-2 tile.
# 2. Their median NDVI in June-July and in August 2021, and the median of their normal August NDVI; "back" = share within 0.05 of normal in August.
# 3. (b) Forest pixels outside the 2019 aerial outline, grouped by how many of 2020-2022 they lay inside the outline (3 years joined with 2).
# 4. Median per tile (grey) and over all tiles (red) of the change in June-July median NDVI from 2019 to 2025.
fig.savefig("fig5_regrowth_recovery.png", dpi=400)
check_figure(fig, "fig5_regrowth_recovery.png", final_width_in=7.2, min_pt=7, pictures=False)
plt.close(fig)

# ---------- Figure 6 ----------
fig, ax = plt.subplots(figsize=(3.5, 2.8), constrained_layout=True)
ax.scatter(s3.PRCP_mm_JJA, s3.growth_next, color="#2166ac", s=22, zorder=3)
for r in s3.itertuples():
    off = {2021:(4,-3), 2022:(4,3), 2024:(-4,4), 2023:(-4,-9), 2017:(4,-6)}.get(r.year, (4,2))
    ax.annotate(f"{r.year}→{(r.year+1)%100:02d}", (r.PRCP_mm_JJA, r.growth_next), xytext=off, textcoords="offset points", fontsize=7, ha="right" if off[0]<0 else "left")
ax.axvline(323.7, color="#b2182b", lw=1, ls="--"); ax.text(321, 1.15, "summer\n2026", color="#b2182b", fontsize=7, ha="right", va="top")
ax.axhline(0, color="#bdbdbd", lw=0.6)
ax.set_xlabel("June–August rain, Ontario (mm)"); ax.set_ylabel("Change in damaged area\nnext year (log$_{10}$)")
ax.set_title("Dry summers came before growth"); ax.text(0.98, 0.04, "2017–25, Spearman ρ = −0.58", transform=ax.transAxes, ha="right", fontsize=7)
ax.set_xlim(160, 345); ax.margins(y=0.08)
# Shows: Weather and next-year damage: scatter, June-August rain across, log10 change in aerial area next year up, 2017-2025; drier summers before growth, rho -0.58 (p 0.10, n 9); 2026 rain 323.7 mm marked.
# Methods: fig6_rain_vs_growth.png
# 1. Daily rain from 69 GHCN-Daily stations in Ontario, summed June-August per station and averaged over stations each year.
# 2. Aerial-survey spongy moth area for Ontario each year from the Forest Insect Damage Event layer.
# 3. Change = log10((area next year + 100) / (area this year + 100)), so years with no damage can be used.
# 4. 2016 left out because its aerial area was not downloaded.
fig.savefig("fig6_rain_vs_growth.png", dpi=400)
check_figure(fig, "fig6_rain_vs_growth.png", final_width_in=3.5, min_pt=7, pictures=False)
plt.close(fig)

# ── cell 53 · run_t0anm1tte3zve244hqrfxkzr82 · succeeded ────────────────────────────────────────────
fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.1), constrained_layout=True)
for i, r in enumerate(RG.itertuples()):
    a.plot([r.jun, r.aug], [i, i], color="#bdbdbd", lw=1.2, zorder=1)
a.scatter(RG.jun, yy, marker="o", color="#b35806", s=22, label="June–July 2021", zorder=3)
a.scatter(RG.aug, yy, marker="s", color="#1b7837", s=22, label="August 2021", zorder=3)
a.scatter(RG.base_aug, yy, marker="|", color="k", s=60, label="Normal August", zorder=4)
a.set_yticks(yy); a.set_yticklabels([f"{t} ({b*100:.0f}% back)" for t, b in zip(RG.tile, RG.back)])
a.set_xlabel("Median NDVI of pixels flagged in 2021"); a.set_title("Most stripped forest regrew by August", pad=18)
a.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=7, handletextpad=0.1, columnspacing=0.8, borderaxespad=0.1)
a.set_xlim(0.5, 0.9); a.set_ylim(-0.6, len(RG)-0.4); panel_letter(a, "a", dx=-0.42, dy=1.1)
for t, r in rt.iterrows():
    b.plot([0,1,2], r.values, color="#bdbdbd", lw=0.8, marker="o", ms=3, zorder=1)
b.plot([0,1,2], pool.values, color="#b2182b", lw=2, marker="D", ms=5, zorder=3)
b.axhline(0, color="k", lw=0.6)
b.set_xticks([0,1,2]); b.set_xticklabels(["never", "1 year", "2–3 years"]); b.set_xlim(-0.3, 2.3)
b.set_xlabel("Years inside aerial outlines, 2020–22"); b.set_ylabel("June NDVI change, 2019→2025")
b.set_title("Little lasting greenness loss", pad=18)
b.text(1.0, 0.0105, "grey: each tile", fontsize=7, color="#6b6b6b", ha="center")
b.text(1.0, 0.0055, "red: all tiles (median)", fontsize=7, color="#b2182b", ha="center")
b.margins(y=0.1); panel_letter(b, "b", dy=1.1)
# Shows: Regrowth and recovery: (a) dumbbell by tile, June vs August 2021 median NDVI of flagged pixels, 22-80% back within 0.05 of normal; (b) June NDVI change 2019-2025 by years defoliated, medians -0.002, -0.015, -0.019.
# Changed: legend moved above panel a; panel b labels moved off the lines.
# Methods: fig5_regrowth_recovery.png
# 1. (a) Forest pixels whose June-July 2021 NDVI fell more than 0.15 below their 2023-25 normal, per Sentinel-2 tile.
# 2. Their median NDVI in June-July and in August 2021, and the median of their normal August NDVI; "back" = share within 0.05 of normal in August.
# 3. (b) Forest pixels outside the 2019 aerial outline, grouped by how many of 2020-2022 they lay inside the outline (3 years joined with 2).
# 4. Median per tile (grey) and over all tiles (red) of the change in June-July median NDVI from 2019 to 2025.
fig.savefig("fig5_regrowth_recovery.png", dpi=400)
check_figure(fig, "fig5_regrowth_recovery.png", final_width_in=7.2, min_pt=7, pictures=False)
plt.close(fig)

fig, ax = plt.subplots(figsize=(3.5, 2.8), constrained_layout=True)
ax.scatter(s3.PRCP_mm_JJA, s3.growth_next, color="#2166ac", s=22, zorder=3)
offs = {2018:(-4,-10), 2020:(4,2), 2021:(4,-3), 2022:(4,3), 2023:(-5,3), 2024:(4,-9), 2017:(4,-7)}
for r in s3.itertuples():
    off = offs.get(r.year, (4,2))
    ax.annotate(f"{r.year}→{(r.year+1)%100:02d}", (r.PRCP_mm_JJA, r.growth_next), xytext=off, textcoords="offset points", fontsize=7, ha="right" if off[0]<0 else "left")
ax.axvline(323.7, color="#b2182b", lw=1, ls="--"); ax.text(321, 1.2, "summer\n2026", color="#b2182b", fontsize=7, ha="right", va="top")
ax.axhline(0, color="#bdbdbd", lw=0.6)
ax.set_xlabel("June–August rain, Ontario (mm)"); ax.set_ylabel("Change in damaged area\nnext year (log$_{10}$)")
ax.set_title("Dry summers came before growth"); ax.text(0.5, 0.97, "2017–25, Spearman ρ = −0.58", transform=ax.transAxes, ha="center", va="top", fontsize=7)
ax.set_xlim(160, 365); ax.margins(y=0.1)
# Shows: Weather and next-year damage: scatter, June-August rain across, log10 change in aerial area next year up, 2017-2025; drier summers before growth, rho -0.58 (p 0.10, n 9); 2026 rain 323.7 mm marked.
# Changed: year labels and the rho note moved so nothing overlaps.
# Methods: fig6_rain_vs_growth.png
# 1. Daily rain from 69 GHCN-Daily stations in Ontario, summed June-August per station and averaged over stations each year.
# 2. Aerial-survey spongy moth area for Ontario each year from the Forest Insect Damage Event layer.
# 3. Change = log10((area next year + 100) / (area this year + 100)), so years with no damage can be used.
# 4. 2016 left out because its aerial area was not downloaded.
fig.savefig("fig6_rain_vs_growth.png", dpi=400)
check_figure(fig, "fig6_rain_vs_growth.png", final_width_in=3.5, min_pt=7, pictures=False)
plt.close(fig)

# ── cell 54 · run_563wgd1a8bfkzysds8xwbaey0z · succeeded ────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(3.5, 2.8), constrained_layout=True)
ax.scatter(s3.PRCP_mm_JJA, s3.growth_next, color="#2166ac", s=22, zorder=3)
for r in s3.itertuples():
    off = offs.get(r.year, (4,2))
    ax.annotate(f"{r.year}→{(r.year+1)%100:02d}", (r.PRCP_mm_JJA, r.growth_next), xytext=off, textcoords="offset points", fontsize=7, ha="right" if off[0]<0 else "left")
ax.axvline(323.7, color="#b2182b", lw=1, ls="--"); ax.text(321, 1.2, "summer\n2026", color="#b2182b", fontsize=7, ha="right", va="top")
ax.axhline(0, color="#bdbdbd", lw=0.6)
ax.set_xlabel("June–August rain, Ontario (mm)"); ax.set_ylabel("Change in damaged area\nnext year (log$_{10}$)")
ax.set_title("Dry summers came before growth"); ax.text(0.03, 0.04, "2017–25\nSpearman ρ = −0.58", transform=ax.transAxes, ha="left", va="bottom", fontsize=7)
ax.set_xlim(160, 365); ax.margins(y=0.1)
# Shows: Weather and next-year damage: scatter, June-August rain across, log10 change in aerial area next year up, 2017-2025; drier summers before growth, rho -0.58 (p 0.10, n 9); 2026 rain 323.7 mm marked.
# Changed: rho note moved to the lower left.
# Methods: fig6_rain_vs_growth.png
# 1. Daily rain from 69 GHCN-Daily stations in Ontario, summed June-August per station and averaged over stations each year.
# 2. Aerial-survey spongy moth area for Ontario each year from the Forest Insect Damage Event layer.
# 3. Change = log10((area next year + 100) / (area this year + 100)), so years with no damage can be used.
# 4. 2016 left out because its aerial area was not downloaded.
fig.savefig("fig6_rain_vs_growth.png", dpi=400)
check_figure(fig, "fig6_rain_vs_growth.png", final_width_in=3.5, min_pt=7, pictures=False)
plt.close(fig)

# Figure 1, zoomed so the outlines can be read
r0, c0, k = 520, 1230, 330
sl = (slice(r0, r0+k), slice(c0, c0+k)); fsub, asub = forest[sl], aer[sl]
v = fsub & np.isfinite(dj[sl])
print("window: forest in outline", asub[fsub].mean().round(3), "flag in", (dj[sl][v & asub] > .15).mean().round(3), "flag out", (dj[sl][v & ~asub] > .15).mean().round(3))
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.6), constrained_layout=True)
for ax, d, ttl, L in zip(axs, [dj[sl], da[sl]], ["June–July 2021: leaves stripped", "August 2021: canopy grown back"], "ab"):
    m = np.where(fsub, np.clip(d, 0, 0.3), np.nan)
    im = ax.imshow(m, cmap=cmap, vmin=0, vmax=0.3, interpolation="nearest")
    ax.contour(asub.astype(float), levels=[0.5], colors="#1f4e9c", linewidths=0.7)
    ax.set_xticks([]); ax.set_yticks([]); set_frame(ax, "boxed")
    ax.set_title(ttl); panel_letter(ax, L, dx=-0.04)
    ax.plot([12, 12 + 5000/60], [k-14, k-14], color="k", lw=2); ax.text(12 + 2500/60, k-20, "5 km", ha="center", fontsize=7)
cb = fig.colorbar(im, ax=axs, shrink=0.8, pad=0.02); cb.set_label("NDVI drop below 2023–25 normal"); cb.set_ticks([0, .1, .15, .2, .3]); cb.ax.tick_params(labelsize=7)
cb.ax.axhline(0.15, color="k", lw=0.8)
axs[1].legend(handles=[Line2D([], [], color="#1f4e9c", lw=1, label="Aerial survey outline, 2021"),
                       mpl.patches.Patch(color="#d9d9d9", label="not forest")], loc="upper right", fontsize=7, frameon=True, framealpha=0.9)
# Shows: Map, 20 km square of tile 17TQK (eastern Ontario), June-July vs August 2021 NDVI drop with aerial survey outlines; orange leaf loss in June mostly gone by August.
# Changed: zoomed from a 36 km to a 20 km square so outlines are readable; legend moved to panel b.
# Methods:
# 1. Sentinel-2 L2A scenes (cloud <70%), clouds removed with the scene classification layer, read at 60 m.
# 2. Per-pixel median NDVI for 10 Jun-20 Jul and 1 Aug-10 Sep 2021.
# 3. Normal = per-pixel median of the same windows in 2023-2025, after the outbreak ended.
# 4. Drop = normal minus 2021 value, shown for ESA WorldCover 2021 tree pixels only, clipped at 0-0.3.
# 5. Blue line: Ontario Forest Insect Damage Event polygons for spongy moth in 2021, rasterized to the same grid.
fig.savefig("fig1_map_17TQK_2021.png", dpi=400)
check_figure(fig, "fig1_map_17TQK_2021.png", final_width_in=7.2, min_pt=7, pictures=False)
plt.close(fig)
# corner coordinates for the caption
from pyproj import Transformer
tr = Transformer.from_crs("EPSG:32617", "EPSG:4326", always_xy=True)
x0 = 699960 + c0*60; y0 = 5000040 - r0*60
print(tr.transform(x0 + k*30, y0 - k*30))

# ── cell 55 · run_6gcxvrdsv41yzp12jkrpwvkphm · succeeded ────────────────────────────────────────────
import glob
t21 = TY[TY.year==2021]
print("2021 tiles: aerial ha", t21.aer_ha.sum().round(), "sat ha", t21.sat_ha.sum().round(), "forest ha", t21.forest_ha.sum().round())
q = TY[TY.year.isin([2024,2025])].groupby("tile").sat_ha.mean().sum(); print("quiet 2024-25 mean sat ha all tiles", round(q), "ratio 2021/quiet", round(t21.sat_ha.sum()/q,2))
for y in range(2019,2026): print(y, "sat", round(TY[TY.year==y].sat_ha.sum()), "aer", round(TY[TY.year==y].aer_ha.sum()))
nd = 0; nsc = {}
for f in glob.glob(S2 + "/*_20??.npz"):
    z = np.load(f); n = sum(len(str(z[k]).split(",")) for k in ["dates_jun","dates_aug"] if k in z.files); nd += n
print("scene-dates used", nd, "tile-years", len(glob.glob(S2 + "/*_20??.npz")))
print(t21[["tile","forest_ha","valid_share","sat_ha","aer_ha","flag_in","flag_out"]].round(3).to_string(index=False))
# tile centres
tiles = pd.read_parquet(C + "/s2_tiles.parquet") if os.path.exists(C + "/s2_tiles.parquet") else None
print(tiles.head(10) if tiles is not None else "")

# ── cell 56 · run_ztf07pt0a2wa0035xgqet42x8y · succeeded ────────────────────────────────────────────
print("tmax 2017-25", spearmanr(s3.TMAX_C, s3.growth_next), "rain", spearmanr(s3.PRCP_mm_JJA, s3.growth_next))
print(s3.sort_values("PRCP_mm_JJA")[["year","PRCP_mm_JJA","growth_next"]].round(2).to_string(index=False))

