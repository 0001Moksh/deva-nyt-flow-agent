import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine
from app.db.mailer import send_email

@tool
def send_email_notification(to_email: str, subject: str, body: str) -> Dict[str, Any]:
    """Send an email notification directly to a student, supervisor, or admin."""
    return send_email(to_email=to_email, subject=subject, body=body)

@tool
def create_system_notification(user_id: str, role: str, message: str) -> Dict[str, Any]:
    """Create an in-app system notification for a specific user."""
    try:
        notif_id = f"notif_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        query = """
            INSERT INTO notification (id, user_id, role, message, is_read, created_at)
            VALUES (:id, :uid, :role, :msg, false, :now)
        """
        with engine.begin() as conn:
            conn.execute(text(query), {
                "id": notif_id, "uid": user_id, "role": role.upper(),
                "msg": message, "now": now
            })
            return {"success": True, "message": "Notification dispatched", "notification_id": notif_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

NOTIFICATION_TOOLS = [
    send_email_notification,
    create_system_notification,
]
