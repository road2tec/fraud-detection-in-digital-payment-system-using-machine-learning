"""Build model features. Every history feature uses only EARLIER transactions of the same card."""
from pathlib import Path
import numpy as np, pandas as pd

P = Path(__file__).resolve().parents[1] / "data_processed"
EXT = [f"C{i}" for i in range(1, 15)] + [f"D{i}" for i in range(1, 16)] + ["dist1", "dist2", "card1", "card2", "card3", "card5", "addr1", "addr2"]
MS = [f"M{i}" for i in range(1, 10)]
CAT = ["ProductCD", "card4", "card6", "P_emaildomain", "R_emaildomain"]

t = pd.read_parquet(P / "train_transaction.parquet", columns=["TransactionID", "isFraud", "TransactionDT", "TransactionAmt"] + CAT + EXT + MS)
i = pd.read_parquet(P / "train_identity.parquet", columns=["TransactionID", "DeviceType", "id_30", "id_31", "id_01", "id_02", "id_05", "id_06", "id_11"])
d = t.merge(i, on="TransactionID", how="left", validate="1:1").sort_values(["TransactionDT", "TransactionID"], ignore_index=True)
del t, i

d["hour"] = (d.TransactionDT // 3600 % 24).astype("int8")   # relative clock: the dataset does not publish its start time
d["amt_log"] = np.log1p(d.TransactionAmt).astype("float32")
d["amt_cents"] = (d.TransactionAmt % 1).round(2).astype("float32")
d["same_email"] = np.where(d.R_emaildomain.isna() | d.P_emaildomain.isna(), -1, d.P_emaildomain == d.R_emaildomain).astype("int8")
d["os"] = d.id_30.str.split().str[0].str.lower()
d["browser"] = d.id_31.str.extract(r"(chrome|safari|firefox|edge|ie|samsung|opera)", expand=False)
d = d.drop(columns=["id_30", "id_31"])

# card history (past only)
key = d.groupby(["card1", "card2", "card3", "card5", "addr1"], dropna=False, sort=False).ngroup()
g = d.groupby(key, sort=False)
d["card_prev_count"] = g.cumcount().astype("float32")
past_sum = d.TransactionAmt.astype("float64").groupby(key, sort=False).cumsum() - d.TransactionAmt
avg = past_sum / d.card_prev_count.replace(0, np.nan)
d["amt_vs_card_avg"] = (d.TransactionAmt / avg).astype("float32")
d["hours_since_last"] = (g.TransactionDT.diff() / 3600).astype("float32")

n = len(d); a, b = int(n * .64), int(n * .80)
d["split"] = np.select([np.arange(n) < a, np.arange(n) < b], ["train", "val"], "test")

for c in CAT + ["DeviceType", "os", "browser"] + MS:       # rare values -> "other", learned on train only
    s = d[c].astype(object).where(d[c].notna(), "missing")
    keep = s[:a].value_counts(); keep = set(keep[keep >= 200].index) | {"missing", "other"}
    d[c] = pd.Categorical(s.where(s.isin(keep), "other"), categories=sorted(keep))
d.to_parquet(P / "features.parquet", index=False)
print(d.groupby("split", observed=True).isFraud.agg(["size", "sum", "mean"]), d.shape)
print(d[["hour", "card_prev_count", "amt_vs_card_avg", "hours_since_last"]].describe().round(2))
