import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def list_tasks_for_project(project_id: str, stage: Optional[str] = None) -> Dict[str, Any]:
    """List tasks assigned within a project."""
    try:
        query = "SELECT * FROM project_tasks WHERE project_id = :pid"
        params = {"pid": project_id}
        if stage:
            query += " AND stage_status = :st"
            params["st"] = stage.upper()
        query += " ORDER BY created_at DESC"
        with engine.connect() as conn:
            rows = conn.execute(text(query), params).mappings().all()
            return {"success": True, "project_id": project_id, "count": len(rows), "tasks": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def create_project_task(
    project_id: str,
    title: str,
    description: Optional[str] = None,
    stage_status: str = "SYNOPSIS",
    assignee_id: Optional[str] = None,
    priority: str = "MEDIUM"
) -> Dict[str, Any]:
    """Create and assign a milestone task to a project or student."""
    try:
        task_id = f"task_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        query = """
            INSERT INTO project_tasks (task_id, project_id, title, description, stage_status, assignee_id, priority, status, created_at)
            VALUES (:tid, :pid, :title, :desc, :stage, :assignee, :prio, 'TODO', :now)
        """
        with engine.begin() as conn:
            conn.execute(text(query), {
                "tid": task_id, "pid": project_id, "title": title,
                "desc": description, "stage": stage_status.upper(),
                "assignee": assignee_id, "prio": priority.upper(), "now": now
            })
            return {"success": True, "message": f"Task '{title}' created for project {project_id}.", "task_id": task_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

TASK_TOOLS = [
    list_tasks_for_project,
    create_project_task,
]
