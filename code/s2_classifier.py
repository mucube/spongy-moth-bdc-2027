# Block-level AI classifier: does a 1.2 km block lie mostly inside the aerial-survey outline?
# Trained on outbreak years, tested on tiles held out of training (leave one tile out).
import os, numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.ensemble import HistGradientBoostingClassifier
C = os.environ["CS_WORKDIR"] + "/.cache"
B = pd.read_parquet(C + "/blocks_all.parquet")
B = B[B.year.isin([2020, 2021, 2022])].copy()
B["label"] = (B.aer >= 0.5).astype(int)
FEATS = ["flag", "drop_med", "drop_p90", "ndmi_drop", "regreen", "base", "aug_drop"]
B = B.dropna(subset=FEATS).reset_index(drop=True)
B["pred_gbm"] = np.nan
for t in B.tile.unique():
    tr, te = B[B.tile != t], B[B.tile == t]
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced", random_state=2026)
    m.fit(tr[FEATS], tr.label)
    B.loc[te.index, "pred_gbm"] = m.predict_proba(te[FEATS])[:, 1]
rows = []
for t, d in B.groupby("tile"):
    if d.label.nunique() < 2 or d.label.sum() < 30: continue
    rows.append(dict(tile=t, blocks=len(d), inside=int(d.label.sum()),
                     auc_simple=roc_auc_score(d.label, d.flag), auc_ai=roc_auc_score(d.label, d.pred_gbm),
                     ap_simple=average_precision_score(d.label, d.flag), ap_ai=average_precision_score(d.label, d.pred_gbm)))
T = pd.DataFrame(rows)
allr = dict(tile="all", blocks=len(B), inside=int(B.label.sum()),
            auc_simple=roc_auc_score(B.label, B.flag), auc_ai=roc_auc_score(B.label, B.pred_gbm),
            ap_simple=average_precision_score(B.label, B.flag), ap_ai=average_precision_score(B.label, B.pred_gbm))
T = pd.concat([T, pd.DataFrame([allr])])
T.to_csv("classifier_heldout_tiles.csv", index=False)
print(T.round(3).to_string(index=False))
# feature importance by permutation on pooled held-out predictions is costly; report simple univariate AUCs instead
for f in FEATS:
    a = roc_auc_score(B.label, B[f]); print(f, round(max(a, 1 - a), 3), "(sign +)" if a >= 0.5 else "(sign -)")
B.to_parquet(C + "/blocks_pred.parquet")
