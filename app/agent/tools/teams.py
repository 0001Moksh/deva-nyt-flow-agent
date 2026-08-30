import json
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def count_total_teams(is_complete: Optional[bool] = None) -> Dict[str, Any]:
    """Count teams in the database with optional completion filter."""
    try:
        query = "SELECT COUNT(*) FROM team WHERE 1=1"
        params = {}
        if is_complete is not None:
            query += " AND team_complete_status = :st"
            params["st"] = is_complete
        with engine.connect() as conn:
            count = conn.execute(text(query), params).scalar() or 0
            return {"success": True, "total_teams": count, "is_complete": is_complete}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_teams(is_complete: Optional[bool] = None, limit: int = 15) -> Dict[str, Any]:
    """List teams with member count, leader, and project details."""
    try:
        query = """
            SELECT t.team_id, t.leader_id, s.name AS leader_name, t.project_id,
                   p.project_tittle, t.team_length, t.team_complete_status, t.created_at
            FROM team t
            LEFT JOIN students s ON t.leader_id = s.student_id
            LEFT JOIN project p ON t.project_id = p.project_id
            WHERE 1=1
        """
        params = {"limit": limit}
        if is_complete is not None:
            query += " AND t.team_complete_status = :st"
            params["st"] = is_complete
        query += " ORDER BY t.created_at DESC LIMIT :limit"
        with engine.connect() as conn:
            rows = conn.execute(text(query), params).mappings().all()
            return {"success": True, "count": len(rows), "teams": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_team_details(team_id: str) -> Dict[str, Any]:
    """Get full details of a team including members and join statuses."""
    try:
        with engine.connect() as conn:
            team_row = conn.execute(text("SELECT * FROM team WHERE team_id = :id"), {"id": team_id}).mappings().first()
            if not team_row:
                return {"success": False, "error": f"Team '{team_id}' not found."}
            status_row = conn.execute(text("SELECT * FROM team_member_status WHERE team_id = :id"), {"id": team_id}).mappings().first()
            return {
                "success": True,
                "team": dict(team_row),
                "member_status": dict(status_row) if status_row else None
            }
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def create_team(leader_id: str, member_ids: List[str], project_id: Optional[str] = None) -> Dict[str, Any]:
    """Create a new team with a designated team leader and members."""
    try:
        team_id = f"team_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        all_members = list(set(member_ids))
        length = len(all_members) + 1  # leader + members

        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO team (team_id, leader_id, project_id, team_length, team_complete_status, team_member_array, created_at)
                    VALUES (:tid, :lid, :pid, :len, true, :members::jsonb, :now)
                """),
                {
                    "tid": team_id, "lid": leader_id, "pid": project_id,
                    "len": length, "members": json.dumps(all_members), "now": now
                }
            )
            conn.execute(
                text("""
                    INSERT INTO team_member_status (team_id, join_member_array, not_join_member_array, rejected_member_array)
                    VALUES (:tid, :joined::jsonb, '[]'::jsonb, '[]'::jsonb)
                """),
                {"tid": team_id, "joined": json.dumps(all_members)}
            )
            return {"success": True, "message": f"Team {team_id} created with leader {leader_id}", "team_id": team_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

TEAM_TOOLS = [
    count_total_teams,
    list_teams,
    get_team_details,
    create_team,
]
