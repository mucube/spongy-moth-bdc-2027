# Main satellite analyses on all tiles: agreement, AI classifier, recovery.
import os, numpy as np, pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.ensemble import HistGradientBoostingClassifier
exec(open(os.environ["CS_WORKDIR"] + "/s2_blocks.py").read())
C = os.environ["CS_WORKDIR"] + "/.cache"
TILES = ["17TQK", "18TUQ", "17TNK", "17TPK", "17TNJ", "17TQL", "17TNH", "17TMH"]

blocks_all, tileyear, recov, regreen_rows = [], [], [], []
for t in TILES:
    b, df = blocks(t)
    blocks_all.append(b)
    # tile-year totals (forest pixels with valid data), 60 m pixel = 0.36 ha
    for y, d in df.groupby("year"):
        v = d.drop_jun.notna()
        tileyear.append(dict(tile=t, year=y, forest_ha=len(d) * 0.36, valid_share=v.mean(),
                             sat_ha=(d.drop_jun[v] > THR).sum() * 0.36 / v.mean(),
                             aer_ha=(d.ldd > 0).sum() * 0.36,
                             flag_in=d.flag[(d.ldd > 0) & v].mean(), flag_out=d.flag[(d.ldd == 0) & v].mean()))
    # recovery: number of aerial-mapped years 2020-2022, pixels not mapped in 2019
    w = df.pivot_table(index="pix", columns="year", values=["ldd", "ndvi_jun", "ndvi_aug", "drop_jun", "regreen"])
    yrs_hit = (w["ldd"][[2020, 2021, 2022]] > 0).sum(1)
    ok = (w["ldd"][2019] == 0)
    r = pd.DataFrame(dict(tile=t, hits=yrs_hit[ok].clip(upper=2),
                          d_jun=(w["ndvi_jun"][2025] - w["ndvi_jun"][2019])[ok],
                          d_aug=(w["ndvi_aug"][2025] - w["ndvi_aug"][2019])[ok],
                          d_jun24=(w["ndvi_jun"][2024] - w["ndvi_jun"][2019])[ok],
                          sat2021=(w["drop_jun"][2021] > THR)[ok],
                          sat2020=(w["drop_jun"][2020] > THR)[ok],
                          sat2022=(w["drop_jun"][2022] > THR)[ok]))
    recov.append(r)
    # same-summer regreening of 2021 satellite-flagged pixels
    f21 = df[(df.year == 2021) & (df.drop_jun > THR)]
    regreen_rows.append(dict(tile=t, n=len(f21), jun=f21.ndvi_jun.median(), aug=f21.ndvi_aug.median(),
                             base_aug=f21.base_aug.median(), back=(f21.drop_aug < 0.05).mean()))
    print(t, "done", flush=True)

B = pd.concat(blocks_all); B.to_parquet(C + "/blocks_all.parquet")
TY = pd.DataFrame(tileyear); TY.to_csv("satellite_vs_aerial_tileyear.csv", index=False)
R = pd.concat(recov); R.to_parquet(C + "/recovery_pixels.parquet")
RG = pd.DataFrame(regreen_rows); RG.to_csv("regreening_2021.csv", index=False)
print(TY.round(3).to_string())
print(RG.round(3).to_string())
