"""Pick real, unseen test transactions for the website demo, plus the landing-page stream."""
import json
from pathlib import Path
import numpy as np, pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]; M = ROOT / "models"
meta = json.loads((M / "xgboost_extended_columns.json").read_text())
z = np.load(M / "xgboost_extended_scores.npz")
F = ROOT / "data_processed/features.parquet"
n = pq.ParquetFile(F).metadata.num_rows; start = int(n * .80)
rng = np.random.default_rng(42)
natural = rng.choice(len(z["test"]), 1500, replace=False)                       # same fraud rate as the test data
rest = np.setdiff1d(np.flatnonzero(z["y_test"] == 1), natural)
extra = rng.choice(rest, 100, replace=False)                                    # more fraud examples for the picker
idx = np.concatenate([natural, extra])
cols = ["TransactionID", "TransactionAmt", "isFraud"] + meta["columns"]
d = pq.read_table(F, columns=cols).take(idx + start).to_pandas()
assert (d.isFraud.to_numpy() == z["y_test"][idx]).all()
d["saved_score"] = z["test"][idx]; d["natural"] = np.arange(len(idx)) < 1500
d.to_parquet(M / "demo_pool.parquet", index=False)

lim = json.loads((M / "risk_limits.json").read_text())
s = z["test"]; y = z["y_test"]
band = np.where(s >= lim["block"], 2, np.where(s >= lim["verify"], 1, 0))
info = {"limits": lim, "test_rows": len(s), "test_frauds": int(y.sum()),
        "bands": [{"name": k, "transactions": int((band == i).sum()), "frauds": int(y[band == i].sum())} for i, k in enumerate(["approve", "verify", "block"])],
        "models": [json.loads((M / f"{k}.json").read_text()) for k in ("xgboost_extended", "xgboost", "logistic_regression", "random_forest")]}
(M / "model_info.json").write_text(json.dumps(info, indent=1))
t = d[d.natural].iloc[:700]
(ROOT / "frontend/public/stream.json").write_text(json.dumps({"bands": info["bands"], "test_rows": info["test_rows"], "test_frauds": info["test_frauds"],
    "tx": [[round(float(a), 2), round(float(p), 3)] for a, p in zip(t.TransactionAmt, t.saved_score)]}, separators=(",", ":")))
print(len(d), "pool rows,", int(d.isFraud.sum()), "frauds;", [b["transactions"] for b in info["bands"]])
