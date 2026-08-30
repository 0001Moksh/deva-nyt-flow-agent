from typing import Dict, Any, List, Optional
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def list_submissions_by_stage(stage: str, status: Optional[str] = None, limit: int = 15) -> Dict[str, Any]:
    """List submissions for a specific stage (SYNOPSIS, PROGRESS1, PROGRESS2, FINAL)."""
    table_map = {
        "synopsis": "synopsis",
        "progress1": "progress1",
        "progress2": "progress2",
        "final": "final_submission",
        "final_submission": "final_submission",
    }
    table = table_map.get(stage.lower())
    if not table:
        return {"success": False, "error": f"Invalid stage '{stage}'. Choose from synopsis, progress1, progress2, final."}

    try:
        query = f"SELECT * FROM {table} WHERE 1=1"
        params = {"limit": limit}
        if status:
            query += " AND status = :st"
            params["st"] = status.upper()
        query += " ORDER BY uploaded_at DESC LIMIT :limit"
        with engine.connect() as conn:
            rows = conn.execute(text(query), params).mappings().all()
            return {"success": True, "stage": stage, "count": len(rows), "submissions": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_pending_supervisor_reviews(limit: int = 15) -> Dict[str, Any]:
    """List all submissions across all stages currently awaiting supervisor review (status = 'PENDING_SUPERVISOR_REVIEW')."""
    try:
        results = []
        stages = [
            ("synopsis", "synopsis_id"),
            ("progress1", "progress1_id"),
            ("progress2", "progress2_id"),
            ("final_submission", "final_id"),
        ]
        with engine.connect() as conn:
            for table, id_col in stages:
                query = f"""
                    SELECT '{table}' AS stage, {id_col} AS submission_id, project_id, leader_id,
                           file_name, file_url, uploaded_at, team_review_status
                    FROM {table}
                    WHERE status = 'PENDING_SUPERVISOR_REVIEW'
                    ORDER BY uploaded_at DESC LIMIT :limit
                """
                rows = conn.execute(text(query), {"limit": limit}).mappings().all()
                results.extend([dict(r) for r in rows])
        return {"success": True, "total_pending": len(results), "submissions": results[:limit]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_all_documents_for_project(project_id: str) -> Dict[str, Any]:
    """Retrieve all submissions and stage milestones uploaded for a specific project."""
    try:
        docs = {}
        with engine.connect() as conn:
            for stage, table in [("synopsis", "synopsis"), ("progress1", "progress1"), ("progress2", "progress2"), ("final", "final_submission")]:
                rows = conn.execute(
                    text(f"SELECT * FROM {table} WHERE project_id = :pid ORDER BY version_no DESC"),
                    {"pid": project_id}
                ).mappings().all()
                docs[stage] = [dict(r) for r in rows]
        return {"success": True, "project_id": project_id, "deliverables": docs}
    except Exception as e:
        return {"success": False, "error": str(e)}

SUBMISSION_TOOLS = [
    list_submissions_by_stage,
    list_pending_supervisor_reviews,
    get_all_documents_for_project,
]
