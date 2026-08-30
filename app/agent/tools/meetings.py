import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone, date
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def list_meetings(
    project_id: Optional[str] = None,
    supervisor_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 15
) -> Dict[str, Any]:
    """List project review meetings with filters for project, supervisor, and status."""
    try:
        query = "SELECT * FROM meeting WHERE 1=1"
        params = {"limit": limit}
        if project_id:
            query += " AND project_id = :pid"
            params["pid"] = project_id
        if supervisor_id:
            query += " AND supervisor_id = :sid"
            params["sid"] = supervisor_id
        if status:
            query += " AND status = :st"
            params["st"] = status.upper()
        query += " ORDER BY meeting_date DESC, meeting_time DESC LIMIT :limit"
        with engine.connect() as conn:
            rows = conn.execute(text(query), params).mappings().all()
            return {"success": True, "count": len(rows), "meetings": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_meetings_today() -> Dict[str, Any]:
    """List all review meetings scheduled for today."""
    try:
        today = date.today()
        query = "SELECT * FROM meeting WHERE meeting_date = :today AND status = 'SCHEDULED' ORDER BY meeting_time ASC"
        with engine.connect() as conn:
            rows = conn.execute(text(query), {"today": today}).mappings().all()
            return {"success": True, "today": str(today), "count": len(rows), "meetings": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def create_meeting(
    project_id: str,
    supervisor_id: str,
    meeting_date: str,
    meeting_time: str,
    stage: str = "SYNOPSIS",
    mode: str = "ONLINE",
    location_or_link: Optional[str] = None
) -> Dict[str, Any]:
    """Schedule a new project review meeting between supervisor and team."""
    try:
        meeting_id = f"mtg_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        query = """
            INSERT INTO meeting (meeting_id, project_id, supervisor_id, meeting_date, meeting_time, stage, mode, status, location_or_link, created_at)
            VALUES (:mid, :pid, :sid, :mdate, :mtime, :stage, :mode, 'SCHEDULED', :loc, :now)
        """
        with engine.begin() as conn:
            conn.execute(text(query), {
                "mid": meeting_id, "pid": project_id, "sid": supervisor_id,
                "mdate": meeting_date, "mtime": meeting_time, "stage": stage.upper(),
                "mode": mode.upper(), "loc": location_or_link, "now": now
            })
            return {"success": True, "message": f"Meeting scheduled for {meeting_date} at {meeting_time}", "meeting_id": meeting_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def reschedule_meeting(
    meeting_id: str,
    new_date: str,
    new_time: str,
    rescheduled_by: str = "ADMIN"
) -> Dict[str, Any]:
    """Reschedule an existing meeting to a new date and time."""
    try:
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            current = conn.execute(text("SELECT meeting_date, meeting_time FROM meeting WHERE meeting_id = :mid"), {"mid": meeting_id}).mappings().first()
            if not current:
                return {"success": False, "error": f"Meeting {meeting_id} not found."}
            conn.execute(
                text("""
                    UPDATE meeting
                    SET meeting_date = :ndate, meeting_time = :ntime,
                        original_meeting_date = :odate, original_meeting_time = :otime,
                        rescheduled_at = :now, rescheduled_by = :by
                    WHERE meeting_id = :mid
                """),
                {
                    "ndate": new_date, "ntime": new_time,
                    "odate": current["meeting_date"], "otime": current["meeting_time"],
                    "now": now, "by": rescheduled_by, "mid": meeting_id
                }
            )
            return {"success": True, "message": f"Meeting {meeting_id} rescheduled to {new_date} at {new_time}."}
    except Exception as e:
        return {"success": False, "error": str(e)}

MEETING_TOOLS = [
    list_meetings,
    list_meetings_today,
    create_meeting,
    reschedule_meeting,
]
