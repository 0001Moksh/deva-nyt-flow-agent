import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def count_supervisors(branch: Optional[str] = None, enroll_status: Optional[str] = None) -> Dict[str, Any]:
    """Direct DB count of faculty supervisors with optional filters."""
    try:
        query = "SELECT COUNT(*) FROM supervisor WHERE 1=1"
        params = {}
        if branch:
            query += " AND branch ILIKE :branch"
            params["branch"] = f"%{branch}%"
        if enroll_status:
            query += " AND enroll_status = :st"
            params["st"] = enroll_status.upper()
        with engine.connect() as conn:
            count = conn.execute(text(query), params).scalar() or 0
            return {"success": True, "total_supervisors": count}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_supervisors(branch: Optional[str] = None, enroll_status: Optional[str] = None, limit: int = 15) -> Dict[str, Any]:
    """List faculty supervisors with branch and enrollment status filters."""
    try:
        query = "SELECT supervisor_id, name, mail, branch, enroll_status, performance_score FROM supervisor WHERE 1=1"
        params = {"limit": limit}
        if branch:
            query += " AND branch ILIKE :branch"
            params["branch"] = f"%{branch}%"
        if enroll_status:
            query += " AND enroll_status = :st"
            params["st"] = enroll_status.upper()
        query += " ORDER BY create_at DESC LIMIT :limit"
        with engine.connect() as conn:
            rows = conn.execute(text(query), params).mappings().all()
            return {"success": True, "count": len(rows), "supervisors": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_pending_supervisor_requests(limit: int = 15) -> Dict[str, Any]:
    """List pending supervisor registration requests requiring Admin approval."""
    try:
        query = "SELECT request_id, supervisor_name, mail, department, phone_number, created_at FROM requests WHERE status = 'PENDING' ORDER BY created_at DESC LIMIT :limit"
        with engine.connect() as conn:
            rows = conn.execute(text(query), {"limit": limit}).mappings().all()
            return {"success": True, "count": len(rows), "requests": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def approve_supervisor_request(request_id: int, approved_by: str = "ADMIN") -> Dict[str, Any]:
    """Approve a supervisor onboarding request and create their supervisor account."""
    try:
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            req = conn.execute(text("SELECT * FROM requests WHERE request_id = :id"), {"id": request_id}).mappings().first()
            if not req:
                return {"success": False, "error": f"Request ID {request_id} not found."}
            
            sup_id = f"sup_{uuid.uuid4().hex[:10]}"
            conn.execute(
                text("""
                    INSERT INTO supervisor (supervisor_id, name, mail, branch, password, enroll_status, create_at, otp_verified, performance_score, email_notifications)
                    VALUES (:id, :name, :mail, :dept, :pwd, 'ACTIVE', :created, false, 100.0, true)
                """),
                {
                    "id": sup_id, "name": req["supervisor_name"], "mail": req["mail"],
                    "dept": req["department"], "pwd": req["password"] or "Supervisor@123",
                    "created": now
                }
            )
            conn.execute(
                text("UPDATE requests SET status = 'APPROVED', approved_at = :now, approved_by = :by WHERE request_id = :id"),
                {"now": now, "by": approved_by, "id": request_id}
            )
            return {"success": True, "message": f"Supervisor request {request_id} approved. Created supervisor {sup_id}.", "supervisor_id": sup_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def reject_supervisor_request(request_id: int, reason: str = "Does not meet department requirements") -> Dict[str, Any]:
    """Reject a supervisor onboarding request."""
    try:
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE requests SET status = 'REJECTED', rejection_reason = :r WHERE request_id = :id"),
                {"r": reason, "id": request_id}
            )
            return {"success": True, "message": f"Supervisor request {request_id} rejected."}
    except Exception as e:
        return {"success": False, "error": str(e)}

SUPERVISOR_TOOLS = [
    count_supervisors,
    list_supervisors,
    list_pending_supervisor_requests,
    approve_supervisor_request,
    reject_supervisor_request,
]
