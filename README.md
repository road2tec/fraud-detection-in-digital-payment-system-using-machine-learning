# FraudLens — Fraud Detection in Digital Payment Systems using Machine Learning

FraudLens is an end-to-end digital payment fraud detection web application powered by **XGBoost** with **SHAP** feature-group explanations, a **FastAPI** backend, **MongoDB** persistence, and a **React + Vite** frontend.

---

## Features

- **Real-time Fraud Scoring:** Scores digital payment transactions using a trained 66-feature XGBoost model (`models/xgboost_extended_model.ubj`).
- **Explainable Decisions (SHAP):** Breaks down each risk score into human-readable factor groups (Amount, Time of day, Email domains, Card velocity, Device, Billing area, etc.).
- **Three-Tier Risk Action:**
  - **Approve** (`score < 0.137`) — transaction proceeds immediately.
  - **Verify** (`0.137 <= score < 0.634`) — triggers a real email OTP challenge via Gmail SMTP.
  - **Block** (`score >= 0.634`) — transaction is blocked.
- **Interactive Demo & Live Stream:** Test custom/edited transactions, replay sampled transactions from `models/demo_pool.parquet`, and monitor activity in the admin dashboard.
- **Feature Importance & Latency Monitoring:** Displays live per-transaction XGBoost + SHAP scoring latency (ms) and a Top 10 model feature importance (gain) chart on the Admin Dashboard.
- **Authentication:** User and admin accounts with `bcrypt` password hashing and JWT session tokens.

---

## Dataset

This project is trained on the **IEEE-CIS Fraud Detection** dataset (Vesta Corporation) from Kaggle:

- **Dataset Link:** [https://www.kaggle.com/c/ieee-fraud-detection](https://www.kaggle.com/c/ieee-fraud-detection)

> **Note:** Raw dataset files (`ieee-fraud-detection/` and `data_processed/`) are excluded from this repository due to GitHub's 100 MB file-size limit. The trained production model (`models/xgboost_extended_model.ubj`) and demo transaction pool (`models/demo_pool.parquet`) are included, so you can run the web app immediately without downloading the dataset.

If you want to **retrain the models from scratch**:
1. Download the dataset from [Kaggle](https://www.kaggle.com/c/ieee-fraud-detection) and extract it into `ieee-fraud-detection/` in the project root (`train_transaction.csv`, `train_identity.csv`, `test_transaction.csv`, `test_identity.csv`).
2. Run the ML pipeline scripts in order (see [Retraining Pipeline](#retraining-pipeline)).

---

## Model Performance

Evaluated on **118,108** held-out test transactions (**4,064** fraud cases):

| Model | Inputs | Precision | Recall | F1 | PR-AUC | ROC-AUC | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|
| **XGBoost (Extended)** | **66** | **0.5195** | **0.4464** | **0.4801** | **0.4831** | **0.8941** | **0.9667** |
| XGBoost (Baseline) | 15 | 0.2278 | 0.2842 | 0.2529 | 0.1764 | 0.7980 | 0.9422 |
| Logistic Regression | 15 | 0.1866 | 0.2943 | 0.2284 | 0.1433 | 0.7734 | 0.9316 |
| Random Forest | 15 | 0.1864 | 0.2773 | 0.2229 | 0.1415 | 0.7630 | 0.9335 |

Evaluation plots (`1_class_balance.png`, `2_pr_auc.png`, `3_precision_recall.png`, `4_confusion_matrix.png`) and CSV summaries are available in `results/`.

---

## Tech Stack

- **ML & Data:** Python 3.11, XGBoost 2.1.4, pandas, PyArrow, NumPy
- **Backend:** FastAPI, Uvicorn, PyMongo (MongoDB), PyJWT, bcrypt
- **Frontend:** React 19, Vite 6, React Router, Lucide Icons

---

## Quick Start

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** (only needed if rebuilding the frontend)
- **MongoDB** running locally

### Run the App (Windows PowerShell)

```powershell
.\start.ps1
```

Then open **[http://localhost:8010](http://localhost:8010)** in your browser.

`start.ps1` automatically:
1. Finds a Python environment with the required libraries (or creates `.venv` and installs `backend/requirements.txt`).
2. Builds `frontend/` if `frontend/dist/index.html` is missing.
3. Starts the FastAPI server on `127.0.0.1:8010`.

### Environment & Email OTP Setup

On first run, `backend/.env` is created automatically (including the default admin credentials).  
To enable **email OTP delivery** for transactions in the `Verify` band, set your Gmail credentials in `backend/.env` and restart the server:

```env
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-gmail-app-password
```

> Use a Gmail **App Password** (not your regular account password) and sign in with a real email address, as the OTP is sent strictly via email and is never displayed on the webpage.

---

## Project Structure

```text
├── backend/
│   ├── config.py          # Environment & path configuration
│   ├── mailer.py          # Gmail SMTP OTP sender
│   ├── main.py            # FastAPI routes (auth, scoring, OTP, admin)
│   ├── scoring.py         # XGBoost + SHAP scoring engine
│   ├── requirements.txt   # Python dependencies
│   └── tests/test_api.py  # API & scoring tests
├── frontend/
│   ├── src/               # React components & pages
│   ├── public/            # Static assets & stream data
│   └── package.json       # Node dependencies
├── ml/
│   ├── 01_prepare.py      # Merge & prepare raw Kaggle CSVs to Parquet
│   ├── 02_features.py     # Feature engineering (66 extended features)
│   ├── 03_train.py        # Train baseline models (LR, RF, XGBoost)
│   ├── 04_train_extended.py # Train 66-feature XGBoost model
│   ├── 05_report.py       # Generate comparison tables & plots
│   └── 06_demo_pool.py    # Build demo_pool.parquet & model_info.json
├── models/                # Production model, columns, thresholds & demo pool
├── results/               # Evaluation plots & CSV metrics
└── start.ps1              # One-command launcher
```

---

## Retraining Pipeline

After placing the extracted Kaggle dataset in `ieee-fraud-detection/`, run in order:

```powershell
python ml/01_prepare.py
python ml/02_features.py
python ml/03_train.py --model logistic_regression
python ml/03_train.py --model random_forest
python ml/03_train.py --model xgboost
python ml/04_train_extended.py
python ml/05_report.py
python ml/06_demo_pool.py
```

---

## Running Tests

```powershell
python -m pytest backend/tests
```
