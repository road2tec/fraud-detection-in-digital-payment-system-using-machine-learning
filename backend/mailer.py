"""Sends the OTP by Gmail. The code is never shown on the website."""
import logging, smtplib, ssl
from email.message import EmailMessage
import config

def send_otp(to, name, code, amount):
    """Returns "" if Gmail accepted the message, otherwise the reason it was not sent."""
    if not (config.SMTP_USER and config.SMTP_PASSWORD): return "setup"
    if to.endswith(".test"): return "address"      # reserved for testing, cannot receive mail
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = "Your FraudLens payment code", f"FraudLens <{config.SMTP_USER}>", to
    m.set_content(f"Hello {name},\n\nYour one-time code is {code}.\n\nIt confirms a payment of ${amount:,.2f} and works for 5 minutes. "
                  "If you did not start this payment, ignore this email and do not share the code.\n\nFraudLens (college project, no real money moves)")
    try:
        with smtplib.SMTP_SSL(config.SMTP_HOST, 465, timeout=12, context=ssl.create_default_context()) as s:
            s.login(config.SMTP_USER, config.SMTP_PASSWORD); s.send_message(m)
        return ""
    except (smtplib.SMTPException, OSError) as e:
        logging.getLogger("uvicorn.error").warning("OTP email failed: %s", type(e).__name__)
        return "login" if isinstance(e, smtplib.SMTPAuthenticationError) else "network"
