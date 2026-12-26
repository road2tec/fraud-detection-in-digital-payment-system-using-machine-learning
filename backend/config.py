"""Settings. On first run a private backend/.env is created with random secrets."""
import os, secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = Path(__file__).with_name(".env")
if not ENV.exists():
    ENV.write_text(f"MONGO_URL=mongodb://127.0.0.1:27017\nDB_NAME=fraudlens\nJWT_SECRET={secrets.token_hex(32)}\n"
                   f"ADMIN_EMAIL=admin@fraudlens.test\nADMIN_PASSWORD={secrets.token_urlsafe(12)}\n"
                   "# Gmail address and its 16-letter App Password, to email OTPs. Needed for the OTP step.\nSMTP_USER=\nSMTP_PASSWORD=\n", encoding="utf-8")
for line in ENV.read_text(encoding="utf-8").splitlines():
    k, _, v = line.partition("=")
    if k.strip() and not k.startswith("#"): os.environ.setdefault(k.strip(), v.strip())
MONGO_URL, DB_NAME, JWT_SECRET = os.environ["MONGO_URL"], os.environ["DB_NAME"], os.environ["JWT_SECRET"]
SMTP_HOST = os.environ.get("SMTP_HOST") or "smtp.gmail.com"
SMTP_USER = os.environ.get("SMTP_USER", "").strip()
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "").replace(" ", "")      # Gmail shows App Passwords with spaces
ADMIN_EMAIL, ADMIN_PASSWORD = os.environ["ADMIN_EMAIL"].lower(), os.environ["ADMIN_PASSWORD"]
