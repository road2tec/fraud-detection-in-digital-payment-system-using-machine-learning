"""Loads the trained XGBoost model and scores one or many transactions."""
import json, math, re
import numpy as np, pandas as pd, xgboost as xgb
from config import ROOT

M = ROOT / "models"
META = json.loads((M / "xgboost_extended_columns.json").read_text())
COLS, CATS = META["columns"], META["categories"]
CODE = {c: {v: i for i, v in enumerate(vs)} for c, vs in CATS.items()}
INFO = json.loads((M / "model_info.json").read_text())
VERIFY, BLOCK = INFO["limits"]["verify"], INFO["limits"]["block"]
BOOSTER = xgb.Booster(model_file=str(M / "xgboost_extended_model.ubj")); BOOSTER.set_param({"nthread": 2})
POOL = pd.read_parquet(M / "demo_pool.parquet").astype({c: str for c in CATS}).set_index("TransactionID", drop=False)
EDITABLE = ["ProductCD", "card4", "card6", "P_emaildomain", "R_emaildomain", "DeviceType", "os", "browser"]
GROUPS = [("Amount", r"amt_log|amt_cents"), ("Time of day", r"hour$"), ("Email domains", r"same_email|[PR]_email"),
          ("This card's past payments", r"card_prev_count|amt_vs_card_avg|hours_since_last"), ("Device", r"DeviceType|os$|browser"),
          ("Payment category", r"ProductCD"), ("Card and billing area", r"card\d|addr"), ("Linked activity counts (masked)", r"C\d+$"),
          ("Days since earlier events (masked)", r"D\d+$"), ("Match checks (masked)", r"M\d$"), ("Identity and distance (masked)", r"id_|dist")]
GROUP_OF = [next(g for g, p in GROUPS if re.match(p, c)) for c in COLS]

def action(score): return "block" if score >= BLOCK else "verify" if score >= VERIFY else "approve"

def matrix(rows):
    X = np.empty((len(rows), len(COLS)), dtype=np.float32)
    for i, r in enumerate(rows):
        for j, c in enumerate(COLS):
            X[i, j] = CODE[c].get(r[c], CODE[c]["other"]) if c in CATS else (np.nan if r[c] is None else r[c])
    return xgb.DMatrix(X, feature_names=COLS, feature_types=["c" if c in CATS else "q" for c in COLS], enable_categorical=True)

def with_changes(row, ch):
    """Apply the form's edits and recompute every input that depends on them."""
    r = dict(row)
    r.update({k: ch[k] for k in EDITABLE if ch.get(k) is not None})
    if ch.get("hour") is not None: r["hour"] = ch["hour"]
    amt = ch.get("amount")
    if amt is not None and round(amt, 2) != round(float(row["TransactionAmt"]), 2):
        ratio = row["amt_vs_card_avg"]
        if ratio and not math.isnan(ratio): r["amt_vs_card_avg"] = amt / (row["TransactionAmt"] / ratio)
        r.update(TransactionAmt=amt, amt_log=math.log1p(amt), amt_cents=round(amt % 1, 2))
    if any(r[k] != row[k] for k in ("P_emaildomain", "R_emaildomain")):
        p, q = r["P_emaildomain"], r["R_emaildomain"]
        r["same_email"] = -1 if "missing" in (p, q) else int(p == q)
    return r

def score(rows): return [float(x) for x in BOOSTER.predict(matrix(rows))]

def score_one(row):
    d = matrix([row]); s = float(BOOSTER.predict(d)[0])
    c = BOOSTER.predict(d, pred_contribs=True)[0][:-1]           # SHAP values, in log-odds
    g = {}
    for name, v in zip(GROUP_OF, c): g[name] = g.get(name, 0.0) + float(v)
    reasons = [{"name": k, "effect": round(v, 3)} for k, v in sorted(g.items(), key=lambda x: -abs(x[1]))][:6]
    return s, reasons

def top_features(n=10):
    """Return the top-n model features ranked by XGBoost gain importance."""
    gains = BOOSTER.get_score(importance_type="gain")
    group_by_col = dict(zip(COLS, GROUP_OF))
    ranked = sorted(gains.items(), key=lambda x: -x[1])[:n]
    return [{"name": k, "group": group_by_col.get(k, "Other"), "gain": round(v, 1)} for k, v in ranked]
