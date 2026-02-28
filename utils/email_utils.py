import os
import smtplib
from email.message import EmailMessage
from typing import Optional

from config import config


def send_support_email(subject: str, body: str, reply_to: Optional[str] = None) -> None:
  """
  Send a simple text email to the support inbox.
  Uses basic SMTP settings from environment variables.

  Required env:
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SUPPORT_EMAIL
  """
  host = os.getenv("SMTP_HOST")
  port = int(os.getenv("SMTP_PORT", "587"))
  username = os.getenv("SMTP_USER")
  password = os.getenv("SMTP_PASSWORD")
  to_addr = os.getenv("SUPPORT_EMAIL", "support@subgrow.app")

  if not host or not username or not password:
    # In debug mode, fail silently; in production this should be configured.
    if config.DEBUG:
      print("send_support_email: SMTP not configured; skipping send.")
      print("SUBJECT:", subject)
      print("BODY:", body)
      return
    raise RuntimeError("SMTP configuration missing")

  msg = EmailMessage()
  msg["Subject"] = subject
  msg["From"] = username
  msg["To"] = to_addr
  if reply_to:
    msg["Reply-To"] = reply_to
  msg.set_content(body)

  with smtplib.SMTP(host, port) as server:
    server.starttls()
    server.login(username, password)
    server.send_message(msg)

