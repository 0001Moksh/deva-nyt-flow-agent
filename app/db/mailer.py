import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, Any
from app.config import settings

def send_email(to_email: str, subject: str, body: str, html: bool = False) -> Dict[str, Any]:
    """Send transactional email via SMTP."""
    try:
        if not settings.MAIL_USERNAME or not settings.MAIL_PASSWORD:
            return {"success": False, "error": "Mail credentials not configured."}

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.MAIL_FROM or settings.MAIL_USERNAME
        msg["To"] = to_email
        msg.attach(MIMEText(body, "html" if html else "plain"))

        with smtplib.SMTP(settings.MAIL_HOST, settings.MAIL_PORT) as server:
            if settings.MAIL_SMTP_STARTTLS:
                server.starttls()
            if settings.MAIL_SMTP_AUTH:
                server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
            server.send_message(msg)

        return {"success": True, "message": f"Email sent successfully to {to_email}"}
    except Exception as e:
        return {"success": False, "error": str(e)}
