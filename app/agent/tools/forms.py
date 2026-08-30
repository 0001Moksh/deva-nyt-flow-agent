import json
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def list_forms(limit: int = 15) -> Dict[str, Any]:
    """List all project configuration forms and templates."""
    try:
        query = "SELECT form_id, access_branch, access_batch, created_by, create_at FROM form ORDER BY create_at DESC LIMIT :limit"
        with engine.connect() as conn:
            rows = conn.execute(text(query), {"limit": limit}).mappings().all()
            return {"success": True, "count": len(rows), "forms": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_form_details(form_id: str) -> Dict[str, Any]:
    """Get complete JSON schema and timeline for a form template."""
    try:
        with engine.connect() as conn:
            f = conn.execute(text("SELECT * FROM form WHERE form_id = :fid"), {"fid": form_id}).mappings().first()
            if not f:
                return {"success": False, "error": f"Form {form_id} not found."}
            t = conn.execute(text("SELECT * FROM timeline WHERE form_id = :fid"), {"fid": form_id}).mappings().first()
            return {"success": True, "form": dict(f), "timeline": dict(t) if t else None}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def create_form_template(
    access_branch: str,
    access_batch: str,
    created_by: str = "ADMIN",
    json_of_fields: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Create a new project form configuration."""
    try:
        form_id = f"form_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        fields = json_of_fields or {"standard_fields": ["title", "abstract", "tech_stack"]}
        query = """
            INSERT INTO form (form_id, access_branch, access_batch, created_by, create_at, json_of_fields)
            VALUES (:fid, :branch, :batch, :by, :now, :fields::jsonb)
        """
        with engine.begin() as conn:
            conn.execute(text(query), {
                "fid": form_id, "branch": access_branch.upper(), "batch": access_batch,
                "by": created_by, "now": now, "fields": json.dumps(fields)
            })
            return {"success": True, "message": f"Form template {form_id} created for {access_branch} ({access_batch}).", "form_id": form_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

FORM_TOOLS = [
    list_forms,
    get_form_details,
    create_form_template,
]
