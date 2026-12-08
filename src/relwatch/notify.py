from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage


def send_email(subject: str, body: str, env=os.environ) -> None:
    user = env.get("SMTP_USER")
    password = env.get("SMTP_PASSWORD")
    if not user or not password:
        raise RuntimeError("Set SMTP_USER and SMTP_PASSWORD (for Gmail, an app password) in the environment.")
    msg = EmailMessage()
    msg["Subject"] = " ".join(subject.split())  # a subject can never contain a newline
    msg["From"] = user
    msg["To"] = env.get("ALERT_TO") or user
    msg.set_content(body)
    host, port = env.get("SMTP_HOST", "smtp.gmail.com"), int(env.get("SMTP_PORT", "465"))
    with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=30) as s:
        s.login(user, password)
        s.send_message(msg)
