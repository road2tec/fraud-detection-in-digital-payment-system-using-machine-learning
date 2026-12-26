# FraudLens: fraud detection in digital payments

Run `start.ps1`, then open http://localhost:8010 (MongoDB must be running).
The admin email and password are in `backend/.env`, which is created on the first run.

| Folder | What it holds |
|---|---|
| `ml/` | Data preparation, training and graphs. Run 01, 02, 03 (`logistic_regression`, `random_forest`, `xgboost`), 04, 05, 06 in order |
| `models/`, `results/` | Trained models, scores, tables and graphs |
| `backend/` | FastAPI, model scoring, login, OTP and admin routes. Tests: `python -m pytest backend/tests` |
| `frontend/` | React website. After changes run `npm run build` in this folder |

Dataset: IEEE-CIS Fraud Detection (Vesta Corporation), Kaggle, https://www.kaggle.com/c/ieee-fraud-detection

## Emailing the OTP
Set `SMTP_USER` (a Gmail address) and `SMTP_PASSWORD` (its App Password) in `backend/.env`, then restart. The OTP is never shown on the page, so this step is needed to finish a payment that asks for an OTP. Use an account with a real email address.
