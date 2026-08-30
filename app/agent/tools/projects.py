import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def get_admin_dashboard_stats() -> Dict[str, Any]:
    """High-level metrics across the entire institution for the Admin dashboard."""
    try:
        with engine.connect() as conn:
            proj_count = conn.execute(text("SELECT COUNT(*) FROM project")).scalar()
            stu_count = conn.execute(text("SELECT COUNT(*) FROM students")).scalar()
            sup_count = conn.execute(text("SELECT COUNT(*) FROM supervisor")).scalar()
            team_count = conn.execute(text("SELECT COUNT(*) FROM team")).scalar()
            req_pending = conn.execute(text("SELECT COUNT(*) FROM requests WHERE status = 'PENDING'")).scalar()
            unassigned_proj = conn.execute(text("SELECT COUNT(*) FROM project WHERE supervisor_id IS NULL")).scalar()
            return {
                "success": True,
                "total_projects": proj_count,
                "total_students": stu_count,
                "total_supervisors": sup_count,
                "total_teams": team_count,
                "pending_supervisor_requests": req_pending,
                "unassigned_projects": unassigned_proj,
            }
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def count_total_projects(
    stage: Optional[str] = None,
    supervisor_id: Optional[str] = None,
    unassigned_only: bool = False
) -> Dict[str, Any]:
    """Direct DB count of total registered projects with optional stage and supervisor filters."""
    try:
        query = "SELECT COUNT(*) FROM project WHERE 1=1"
        params = {}
        if stage:
            query += " AND stage_status = :st"
            params["st"] = stage.upper()
        if supervisor_id:
            query += " AND supervisor_id = :sup"
            params["sup"] = supervisor_id
        if unassigned_only:
            query += " AND supervisor_id IS NULL"
        with engine.connect() as conn:
            count = conn.execute(text(query), params).scalar() or 0
            return {"success": True, "total_projects": count, "filters": {"stage": stage, "supervisor_id": supervisor_id, "unassigned_only": unassigned_only}}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_projects(
    stage: Optional[str] = None,
    supervisor_id: Optional[str] = None,
    unassigned_only: bool = False,
    limit: int = 15,
    offset: int = 0
) -> Dict[str, Any]:
    """List projects with stage, supervisor filtering and pagination (default limit 15)."""
    try:
        where_clauses = ["1=1"]
        params = {"limit": limit, "offset": offset}
        if stage:
            where_clauses.append("stage_status = :st")
            params["st"] = stage.upper()
        if supervisor_id:
            where_clauses.append("supervisor_id = :sup")
            params["sup"] = supervisor_id
        if unassigned_only:
            where_clauses.append("supervisor_id IS NULL")
        where_str = " AND ".join(where_clauses)

        count_query = f"SELECT COUNT(*) FROM project WHERE {where_str}"
        data_query = f"""
            SELECT project_id, project_tittle, stage_status, status, supervisor_id, team_id, created_at
            FROM project WHERE {where_str}
            ORDER BY created_at DESC LIMIT :limit OFFSET :offset
        """
        with engine.connect() as conn:
            total_count = conn.execute(text(count_query), params).scalar() or 0
            rows = conn.execute(text(data_query), params).mappings().all()
            return {
                "success": True,
                "total_matched": total_count,
                "showing_count": len(rows),
                "offset": offset,
                "has_more": (offset + len(rows)) < total_count,
                "projects": [dict(r) for r in rows]
            }
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_project_details(project_id: str) -> Dict[str, Any]:
    """Retrieve full information about a specific project by ID."""
    try:
        with engine.connect() as conn:
            proj = conn.execute(text("SELECT * FROM project WHERE project_id = :id"), {"id": project_id}).mappings().first()
            if not proj:
                return {"success": False, "error": f"Project '{project_id}' not found."}
            return {"success": True, "project": dict(proj)}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def search_projects_by_keyword(keyword: str, limit: int = 15) -> Dict[str, Any]:
    """Search projects by keyword in title or description."""
    try:
        query = """
            SELECT project_id, project_tittle, project_description, stage_status, status, supervisor_id
            FROM project
            WHERE project_tittle ILIKE :kw OR project_description ILIKE :kw
            ORDER BY created_at DESC LIMIT :limit
        """
        with engine.connect() as conn:
            rows = conn.execute(text(query), {"kw": f"%{keyword}%", "limit": limit}).mappings().all()
            return {"success": True, "keyword": keyword, "count": len(rows), "projects": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_leaderboard(limit: int = 10) -> Dict[str, Any]:
    """Ranked leaderboard of top performing projects."""
    try:
        query = """
            SELECT l.rank, l.score, l.project_id, p.project_tittle, l.supervisor_id, l.team_id
            FROM leaderboard l
            LEFT JOIN project p ON l.project_id = p.project_id
            ORDER BY l.rank ASC NULLS LAST, l.score DESC
            LIMIT :limit
        """
        with engine.connect() as conn:
            rows = conn.execute(text(query), {"limit": limit}).mappings().all()
            return {"success": True, "count": len(rows), "leaderboard": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def create_project(
    project_title: str,
    project_description: str,
    form_id: str,
    team_id: str,
    supervisor_id: Optional[str] = None,
    stage_status: str = "SYNOPSIS",
    status: str = "ACTIVE"
) -> Dict[str, Any]:
    """Create and register a new project in the system."""
    try:
        project_id = f"proj_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        query = """
            INSERT INTO project (project_id, project_tittle, project_description, form_id, team_id, supervisor_id, stage_status, status, created_at)
            VALUES (:id, :title, :desc, :fid, :tid, :sid, :stage, :status, :created)
        """
        with engine.begin() as conn:
            conn.execute(text(query), {
                "id": project_id, "title": project_title, "desc": project_description,
                "fid": form_id, "tid": team_id, "sid": supervisor_id,
                "stage": stage_status.upper(), "status": status.upper(), "created": now
            })
            return {"success": True, "message": f"Project '{project_title}' created successfully.", "project_id": project_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def assign_supervisor_to_project(project_id: str, supervisor_id: str, assigned_by: str = "ADMIN") -> Dict[str, Any]:
    """Assign or reassign a faculty supervisor to a project."""
    try:
        with engine.begin() as conn:
            old = conn.execute(text("SELECT supervisor_id FROM project WHERE project_id = :pid"), {"pid": project_id}).scalar()
            conn.execute(
                text("UPDATE project SET supervisor_id = :sid, old_supervisor = :old, supervisor_assigned_by = :by WHERE project_id = :pid"),
                {"sid": supervisor_id, "old": old, "by": assigned_by, "pid": project_id}
            )
            # Record in supervisor history
            hist_id = f"sh_{uuid.uuid4().hex[:8]}"
            conn.execute(
                text("INSERT INTO supervisor_history (id, project_id, old_supervisor_id, new_supervisor_id, changed_by, created_at) VALUES (:hid, :pid, :old, :new, :by, :now)"),
                {"hid": hist_id, "pid": project_id, "old": old, "new": supervisor_id, "by": assigned_by, "now": datetime.now(timezone.utc)}
            )
            return {"success": True, "message": f"Supervisor {supervisor_id} assigned to project {project_id}."}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def delete_project_by_id(project_id: str, confirm: bool = False) -> Dict[str, Any]:
    """Delete a project by ID (requires server confirmation)."""
    if not confirm:
        return {"success": False, "requires_confirmation": True, "action": f"Delete project {project_id}"}
    try:
        with engine.begin() as conn:
            res = conn.execute(text("DELETE FROM project WHERE project_id = :id"), {"id": project_id})
            return {"success": True, "message": f"Project {project_id} deleted successfully.", "rows_affected": res.rowcount}
    except Exception as e:
        return {"success": False, "error": str(e)}

PROJECT_TOOLS = [
    get_admin_dashboard_stats,
    count_total_projects,
    list_projects,
    get_project_details,
    search_projects_by_keyword,
    get_leaderboard,
    create_project,
    assign_supervisor_to_project,
    delete_project_by_id,
]
