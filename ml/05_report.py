"""Results table, risk bands and graphs from the saved scores (no retraining)."""
import json
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, pandas as pd
from sklearn.metrics import precision_recall_curve

ROOT = Path(__file__).resolve().parents[1]; M = ROOT / "models"; O = ROOT / "results"; O.mkdir(exist_ok=True)
NAMES = {"xgboost_extended": "XGBoost, 66 inputs", "xgboost": "XGBoost, 15 inputs", "random_forest": "Random Forest, 15 inputs", "logistic_regression": "Logistic Regression, 15 inputs"}
COL = dict(zip(NAMES, ["#257de0", "#f47230", "#00b894", "#f2a600"])); INK, SUB, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": INK, "axes.labelcolor": SUB, "xtick.color": SUB, "ytick.color": SUB,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 14})
R = {k: json.loads((M / f"{k}.json").read_text()) for k in NAMES}; Z = {k: np.load(M / f"{k}_scores.npz") for k in NAMES}
y = Z["xgboost"]["y_test"]
assert all(np.array_equal(z["y_test"], y) for z in Z.values()), "models were scored on different rows"
T = pd.DataFrame([{"Model": NAMES[k], **{m: r[m] for m in ("precision", "recall", "f1", "pr_auc", "roc_auc", "accuracy")}} for k, r in R.items()]).round(4)
T.to_csv(O / "model_comparison.csv", index=False); print(T.to_string(index=False))

def save(f, n): f.tight_layout(); f.savefig(O / n, dpi=150, facecolor="white"); plt.close(f)
# 1 class balance
f, ax = plt.subplots(figsize=(7, 2.6)); v = [569877, 20663]
ax.barh(["Genuine", "Fraud"], v, height=.45, color=COL["xgboost_extended"]); ax.invert_yaxis(); ax.set_xticks([]); ax.spines["bottom"].set_visible(False); ax.tick_params(length=0)
for i, x in enumerate(v): ax.text(x + 6000, i, f"{x:,} ({x/sum(v):.1%})", va="center")
ax.set_xlim(0, 720000); ax.set_title("Only 3.5% of the 590,540 transactions are fraud"); save(f, "1_class_balance.png")
# 2 PR-AUC
f, ax = plt.subplots(figsize=(7.5, 3.2)); a = [R[k]["pr_auc"] for k in NAMES]
ax.barh(list(NAMES.values()), a, height=.5, color=COL["xgboost_extended"]); ax.invert_yaxis(); ax.set_xticks([]); ax.spines["bottom"].set_visible(False); ax.tick_params(length=0)
for i, x in enumerate(a): ax.text(x + .006, i, f"{x:.3f}", va="center")
ax.axvline(y.mean(), color=SUB, lw=1, ls="--"); ax.text(y.mean() + .004, 3.62, f"random guess {y.mean():.3f}", color=SUB, fontsize=9, va="center")
ax.set_ylim(3.85, -.5); ax.set_xlim(0, .56); ax.set_title("PR-AUC on the newest 20% of transactions"); save(f, "2_pr_auc.png")
# 3 PR curves
f, ax = plt.subplots(figsize=(7.5, 5))
for k in NAMES:
    p, r, _ = precision_recall_curve(y, Z[k]["test"]); s = r > .01; ax.plot(r[s], p[s], color=COL[k], lw=2, label=f"{NAMES[k]} ({R[k]['pr_auc']:.3f})")
ax.axhline(y.mean(), color=SUB, lw=1, ls="--"); ax.grid(color=GRID, lw=.7); ax.set_axisbelow(True); ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="Recall: share of all frauds caught", ylabel="Precision: share of alerts that are fraud")
ax.legend(frameon=False, title="Model (PR-AUC)", alignment="left"); ax.set_title("Precision against recall, test data"); save(f, "3_precision_recall.png")
# 4 confusion matrix
c = np.array(R["xgboost_extended"]["confusion"]); s = c / c.sum(1, keepdims=True)
f, ax = plt.subplots(figsize=(5.6, 4.4)); ax.imshow(s, cmap=matplotlib.colors.LinearSegmentedColormap.from_list("b", ["#f3f8fe", "#257de0"]), vmin=0, vmax=1)
for i in range(2):
    for j in range(2): ax.text(j, i, f"{c[i,j]:,}\n{s[i,j]:.1%} of row", ha="center", va="center", color="white" if s[i, j] > .7 else INK, fontsize=12)
ax.set_xticks([0, 1], ["Genuine", "Fraud"]); ax.set_yticks([0, 1], ["Genuine", "Fraud"]); ax.set(xlabel="Model said", ylabel="Actually was"); ax.tick_params(length=0)
for q in ax.spines.values(): q.set_visible(False)
ax.set_title("XGBoost, 66 inputs: test results"); save(f, "4_confusion_matrix.png")
# risk bands: limits picked on validation, reported on test
z = Z["xgboost_extended"]; p, r, t = precision_recall_curve(z["y_val"], z["val"])
block = float(t[np.argmax(p[:-1] >= .80)]); verify = float(t[np.where(r[:-1] >= .75)[0][-1]])
band = np.select([z["test"] >= block, z["test"] >= verify], ["Block", "Verify"], "Approve")
B = pd.DataFrame({"band": band, "y": y}).groupby("band").y.agg(transactions="size", frauds="sum"); B["share"] = B.transactions / len(y); B["fraud_rate"] = B.frauds / B.transactions; B["share_of_all_fraud"] = B.frauds / y.sum()
B.round(4).to_csv(O / "risk_bands.csv"); (M / "risk_limits.json").write_text(json.dumps({"verify": verify, "block": block}, indent=1))
print("limits verify", round(verify, 3), "block", round(block, 3)); print(B.round(3).to_string())
