from __future__ import annotations

from flask import request

from utils.email_utils import send_support_email
from utils.response import ok, fail


class SupportController:
  @staticmethod
  def contact_support():
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    email = (body.get("email") or "").strip()
    message = (body.get("message") or "").strip()

    if not message:
      return fail("Message is required", http_code=400)

    subject = "SubGrow Support Request"

    text = (
      f"SubGrow support message\n\n"
      f"Name: {name or '-'}\n"
      f"Email: {email or '-'}\n\n"
      f"Message (EN/HI):\n{message}\n"
    )

    try:
      send_support_email(subject, text, reply_to=email or None)
      return ok("Support request sent", {})
    except Exception:
      return fail("Could not send support email. Please try again later.", http_code=500)

  @staticmethod
  def report_problem():
    body = request.get_json(silent=True) or {}
    user_id = body.get("user_id")
    email = (body.get("email") or "").strip()
    description = (body.get("description") or "").strip()
    steps = (body.get("steps") or "").strip()
    device = (body.get("device") or "").strip()
    app_version = (body.get("app_version") or "").strip()

    if not description:
      return fail("Problem description is required", http_code=400)

    subject = "SubGrow Problem Report"

    text_lines = [
      "SubGrow problem report",
      "",
      f"User ID: {user_id or '-'}",
      f"Email: {email or '-'}",
      f"Device: {device or '-'}",
      f"App version: {app_version or '-'}",
      "",
      "Description (EN/HI):",
      description,
    ]
    if steps:
      text_lines.extend(
        [
          "",
          "Steps to reproduce (EN/HI):",
          steps,
        ]
      )

    text = "\n".join(text_lines)

    try:
      send_support_email(subject, text, reply_to=email or None)
      return ok("Problem report sent", {})
    except Exception:
      return fail("Could not send report. Please try again later.", http_code=500)

