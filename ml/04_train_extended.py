"""Low-memory XGBoost with the extended inputs (same time split and metrics as 03_train.py).

Columns are read one at a time into float32 and binned to 1 byte each, so this fits on an 8 GB laptop.
"""
import gc, json, time
from pathlib import Path
import numpy as np, pandas as pd, pyarrow.parquet as pq, xgboost as xgb
from sklearn.metrics import accuracy_score, average_precision_score, confusion_matrix, precision_recall_curve, precision_recall_fscore_support, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]; M = ROOT / "models"; F = ROOT / "data_processed/features.parquet"
NUM = ["amt_log", "amt_cents", "hour", "same_email", "card_prev_count", "amt_vs_card_avg", "hours_since_last"]
NUM += [f"C{i}" for i in range(1, 15)] + [f"D{i}" for i in range(1, 16)]
NUM += ["dist1", "dist2", "card1", "card2", "card3", "card5", "addr1", "addr2", "id_01", "id_02", "id_05", "id_06", "id_11"]
CAT = ["ProductCD", "card4", "card6", "P_emaildomain", "R_emaildomain", "DeviceType", "os", "browser"] + [f"M{i}" for i in range(1, 10)]
cols = NUM + CAT

n = pq.ParquetFile(F).metadata.num_rows
a, b = int(n * .64), int(n * .80)                       # identical boundaries to 02_features.py
y = pq.read_table(F, columns=["isFraud"])["isFraud"].to_numpy()
X = np.empty((n, len(cols)), dtype=np.float32)
cats = {}
for j, c in enumerate(cols):
    s = pd.read_parquet(F, columns=[c])[c]
    if c in CAT:
        cats[c] = list(s.cat.categories); X[:, j] = s.cat.codes
    else:
        X[:, j] = s
kw = dict(feature_names=cols, feature_types=["c" if c in CAT else "q" for c in cols], enable_categorical=True, nthread=4)
dtr = xgb.QuantileDMatrix(X[:a], y[:a], max_bin=128, **kw)
dva = xgb.DMatrix(X[a:b], y[a:b], **kw)   # plain DMatrix: predicting on a QuantileDMatrix is very slow
dte = xgb.DMatrix(X[b:], y[b:], **kw)
del X; gc.collect()
t0 = time.time()
m = xgb.train(dict(objective="binary:logistic", eta=.08, max_depth=8, min_child_weight=5, subsample=.8, colsample_bytree=.7,
                   scale_pos_weight=5, tree_method="hist", max_bin=128, eval_metric="aucpr", nthread=4, seed=42),
              dtr, 800, evals=[(dva, "val")], early_stopping_rounds=40, verbose_eval=100)
fit = time.time() - t0
rng = (0, m.best_iteration + 1)
pv, pt = m.predict(dva, iteration_range=rng), m.predict(dte, iteration_range=rng)
yv, yt = y[a:b], y[b:]
pr, rc, th = precision_recall_curve(yv, pv)
thr = float(th[np.argmax(2 * pr[:-1] * rc[:-1] / (pr[:-1] + rc[:-1] + 1e-12))])
h = pt >= thr
P, R, F1, _ = precision_recall_fscore_support(yt, h, average="binary")
r = dict(model="xgboost_extended", inputs=len(cols), fit_seconds=round(fit, 1), threshold=thr, val_pr_auc=average_precision_score(yv, pv),
         pr_auc=average_precision_score(yt, pt), roc_auc=roc_auc_score(yt, pt), precision=P, recall=R, f1=F1,
         accuracy=accuracy_score(yt, h), confusion=confusion_matrix(yt, h).tolist())
M.joinpath("xgboost_extended.json").write_text(json.dumps(r, indent=1))
m[: m.best_iteration + 1].save_model(M / "xgboost_extended_model.ubj")
M.joinpath("xgboost_extended_columns.json").write_text(json.dumps(dict(columns=cols, categories=cats)))
np.savez_compressed(M / "xgboost_extended_scores.npz", val=pv, test=pt, y_val=yv, y_test=yt)
gain = pd.Series(m.get_score(importance_type="total_gain")); gain = (gain / gain.sum()).nlargest(12)
gain.round(4).to_json(M / "xgboost_extended_importance.json")
print("trees", m.best_iteration + 1, gain.round(3).to_dict())
print(json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()}))
