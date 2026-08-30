import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def count_students(
    branch: Optional[str] = None,
    batch: Optional[str] = None,
    enroll_status: Optional[str] = None,
    not_in_team: bool = False
) -> Dict[str, Any]:
    """Direct DB count of students matching specific filters (branch, batch, enroll_status, not_in_team).
    ALWAYS use this tool when answering 'how many students', 'count', or 'number of students'.
    """
    try:
        query = "SELECT COUNT(*) FROM students s WHERE 1=1"
        params = {}
        if branch:
            query += " AND s.branch ILIKE :branch"
            params["branch"] = f"%{branch}%"
        if batch:
            query += " AND s.batch = :batch"
            params["batch"] = batch
        if enroll_status:
            query += " AND s.enroll_status = :status"
            params["status"] = enroll_status
        if not_in_team:
            query += """ AND s.student_id NOT IN (
                SELECT jsonb_array_elements_text(team_member_array) FROM team
                UNION
                SELECT leader_id FROM team
            )"""
        with engine.connect() as conn:
            count = conn.execute(text(query), params).scalar() or 0
            filters_applied = {k: v for k, v in {"branch": branch, "batch": batch, "enroll_status": enroll_status, "not_in_team": not_in_team}.items() if v}
            return {"success": True, "count": count, "filters": filters_applied}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def count_students_not_in_any_team(
    branch: Optional[str] = None,
    batch: Optional[str] = None
) -> Dict[str, Any]:
    """Direct DB count of unassigned students not in any team, with optional branch or batch filter."""
    try:
        query = """
            SELECT COUNT(*) FROM students s
            WHERE s.student_id NOT IN (
                SELECT jsonb_array_elements_text(team_member_array) FROM team
                UNION
                SELECT leader_id FROM team
            )
        """
        params = {}
        if branch:
            query += " AND s.branch ILIKE :branch"
            params["branch"] = f"%{branch}%"
        if batch:
            query += " AND s.batch = :batch"
            params["batch"] = batch
        with engine.connect() as conn:
            count = conn.execute(text(query), params).scalar() or 0
            return {"success": True, "unassigned_students_count": count, "branch": branch, "batch": batch}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def count_total_students() -> Dict[str, Any]:
    """Quick count of overall total registered students in the institution."""
    try:
        with engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM students")).scalar()
            return {"success": True, "total_students": count}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_students(
    enroll_status: Optional[str] = None,
    batch: Optional[str] = None,
    branch: Optional[str] = None,
    limit: int = 15,
    offset: int = 0
) -> Dict[str, Any]:
    """List students with optional filters on enroll_status, batch, branch, with pagination (default limit 15)."""
    try:
        where_clauses = ["1=1"]
        params = {"limit": limit, "offset": offset}
        if enroll_status:
            where_clauses.append("enroll_status = :status")
            params["status"] = enroll_status
        if batch:
            where_clauses.append("batch = :batch")
            params["batch"] = batch
        if branch:
            where_clauses.append("branch ILIKE :branch")
            params["branch"] = f"%{branch}%"
        where_str = " AND ".join(where_clauses)

        count_query = f"SELECT COUNT(*) FROM students WHERE {where_str}"
        data_query = f"""
            SELECT student_id, name, rollno, batch, branch, enroll_status, performance_score, otp_verified
            FROM students WHERE {where_str}
            ORDER BY create_at DESC LIMIT :limit OFFSET :offset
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
                "students": [dict(r) for r in rows]
            }
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def list_students_not_in_any_team(
    branch: Optional[str] = None,
    batch: Optional[str] = None,
    limit: int = 15,
    offset: int = 0
) -> Dict[str, Any]:
    """List students who are not part of any team/project, with branch/batch filtering and pagination (default limit 15)."""
    try:
        where_clauses = [
            """s.student_id NOT IN (
                SELECT jsonb_array_elements_text(team_member_array) FROM team
                UNION
                SELECT leader_id FROM team
            )"""
        ]
        params = {"limit": limit, "offset": offset}
        if branch:
            where_clauses.append("s.branch ILIKE :branch")
            params["branch"] = f"%{branch}%"
        if batch:
            where_clauses.append("s.batch = :batch")
            params["batch"] = batch
        where_str = " AND ".join(where_clauses)

        count_query = f"SELECT COUNT(*) FROM students s WHERE {where_str}"
        data_query = f"""
            SELECT s.student_id, s.name, s.rollno, s.batch, s.branch
            FROM students s
            WHERE {where_str}
            ORDER BY s.rollno ASC
            LIMIT :limit OFFSET :offset
        """
        with engine.connect() as conn:
            total_count = conn.execute(text(count_query), params).scalar() or 0
            rows = conn.execute(text(data_query), params).mappings().all()
            return {
                "success": True,
                "total_unassigned_matched": total_count,
                "showing_count": len(rows),
                "offset": offset,
                "has_more": (offset + len(rows)) < total_count,
                "students": [dict(r) for r in rows]
            }
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_student_by_rollno(rollno: str) -> Dict[str, Any]:
    """Find student by exact roll number."""
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT student_id, name, mail, rollno, batch, branch, enroll_status, performance_score, otp_verified FROM students WHERE rollno = :roll"),
                {"roll": rollno}
            ).mappings().first()
            return {"success": True, "student": dict(row) if row else None}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_student_by_email(email: str) -> Dict[str, Any]:
    """Find student by email."""
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT student_id, name, mail, rollno, batch, branch, enroll_status, performance_score, otp_verified FROM students WHERE mail = :mail"),
                {"mail": email}
            ).mappings().first()
            return {"success": True, "student": dict(row) if row else None}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def create_student(
    name: str,
    rollno: str,
    mail: str,
    branch: str,
    batch: str,
    password: str = "Student@123",
    enroll_status: str = "ENROLLED"
) -> Dict[str, Any]:
    """Enroll a new student into the system."""
    try:
        student_id = f"stu_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc)
        query = """
            INSERT INTO students (student_id, name, rollno, mail, branch, batch, password, enroll_status, create_at, otp_verified, performance_score, email_notifications)
            VALUES (:id, :name, :rollno, :mail, :branch, :batch, :pass, :status, :created, false, 100.0, true)
        """
        with engine.begin() as conn:
            conn.execute(text(query), {
                "id": student_id, "name": name, "rollno": rollno, "mail": mail,
                "branch": branch.upper(), "batch": batch, "pass": password,
                "status": enroll_status.upper(), "created": now
            })
            return {"success": True, "message": f"Student {name} ({rollno}) created successfully", "student_id": student_id}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def update_student_enroll_status(student_id: str, new_status: str) -> Dict[str, Any]:
    """Update student enrollment status (ENROLLED, ACTIVE, PENDING, REJECTED)."""
    try:
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE students SET enroll_status = :st WHERE student_id = :id"),
                {"st": new_status.upper(), "id": student_id}
            )
            return {"success": True, "message": f"Student {student_id} status updated to {new_status}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def delete_student_by_rollno(rollno: str, confirm: bool = False) -> Dict[str, Any]:
    """Delete a student by roll number (requires server confirmation)."""
    if not confirm:
        return {"success": False, "requires_confirmation": True, "action": f"Delete student with rollno {rollno}"}
    try:
        with engine.begin() as conn:
            res = conn.execute(text("DELETE FROM students WHERE rollno = :r"), {"r": rollno})
            return {"success": True, "message": f"Student with rollno {rollno} deleted", "rows_affected": res.rowcount}
    except Exception as e:
        return {"success": False, "error": str(e)}

STUDENT_TOOLS = [
    count_students,
    count_students_not_in_any_team,
    count_total_students,
    list_students,
    list_students_not_in_any_team,
    get_student_by_rollno,
    get_student_by_email,
    create_student,
    update_student_enroll_status,
    delete_student_by_rollno,
]
