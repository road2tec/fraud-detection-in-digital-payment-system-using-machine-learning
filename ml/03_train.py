"""Train on the oldest 64%, tune on the next 16%, report on the newest 20%. Usage: 03_train.py <model>"""
import json, sys, time
from pathlib import Path
import joblib, numpy as np, pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve, precision_recall_fscore_support, roc_auc_score, accuracy_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]; M = ROOT / "models"; M.mkdir(exist_ok=True)
NUM = ["amt_log", "amt_cents", "hour", "same_email", "card_prev_count", "amt_vs_card_avg", "hours_since_last"]
CAT = ["ProductCD", "card4", "card6", "P_emaildomain", "R_emaildomain", "DeviceType", "os", "browser"]
name = sys.argv[1]
num, cat = NUM, CAT
d = pd.read_parquet(ROOT / "data_processed/features.parquet", columns=num + cat + ["isFraud", "split"])
S = {s: d[d.split == s] for s in ("train", "val", "test")}; del d
X = {s: v[num + cat] for s, v in S.items()}; y = {s: v.isFraud.to_numpy() for s, v in S.items()}; del S
t0 = time.time()
if name == "logistic_regression":
    m = make_pipeline(make_column_transformer(
        (make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), num),
        (OneHotEncoder(handle_unknown="ignore", dtype=np.float32), cat)), LogisticRegression(class_weight="balanced", max_iter=300))
    m.fit(X["train"], y["train"])
elif name == "random_forest":
    m = make_pipeline(make_column_transformer((SimpleImputer(strategy="constant", fill_value=-1), num),
        (OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1, dtype=np.float32), cat)),
        RandomForestClassifier(200, max_depth=18, min_samples_leaf=5, max_samples=.4, class_weight="balanced_subsample", n_jobs=4, random_state=42))
    m.fit(X["train"], y["train"])
elif name == "xgboost":
    m = XGBClassifier(n_estimators=800, learning_rate=.08, max_depth=8, min_child_weight=5, subsample=.8, colsample_bytree=.7,
        scale_pos_weight=5, tree_method="hist", max_bin=128, enable_categorical=True, eval_metric="aucpr", early_stopping_rounds=40, n_jobs=4, random_state=42)
    m.fit(X["train"], y["train"], eval_set=[(X["val"], y["val"])], verbose=False)
else:
    sys.exit("model must be logistic_regression, random_forest or xgboost")
fit = time.time() - t0
p = {s: m.predict_proba(X[s])[:, 1] for s in ("val", "test")}
pr, rc, th = precision_recall_curve(y["val"], p["val"])
thr = float(th[np.argmax(2 * pr[:-1] * rc[:-1] / (pr[:-1] + rc[:-1] + 1e-12))])   # best F1 on validation, never on test
h = p["test"] >= thr
P, R, F, _ = precision_recall_fscore_support(y["test"], h, average="binary")
r = dict(model=name, inputs=len(num + cat), fit_seconds=round(fit, 1), threshold=thr, val_pr_auc=average_precision_score(y["val"], p["val"]),
    pr_auc=average_precision_score(y["test"], p["test"]), roc_auc=roc_auc_score(y["test"], p["test"]), precision=P, recall=R, f1=F,
    accuracy=accuracy_score(y["test"], h), confusion=confusion_matrix(y["test"], h).tolist())
json.dump(r, open(M / f"{name}.json", "w"), indent=1); joblib.dump(m, M / f"{name}.pkl", compress=3)
np.savez_compressed(M / f"{name}_scores.npz", val=p["val"], test=p["test"], y_val=y["val"], y_test=y["test"])
if name.startswith("xgb"): print("trees", m.best_iteration, "top", pd.Series(m.feature_importances_, num + cat).nlargest(8).round(3).to_dict())
print(json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()}))
