from typing import Dict, Any
from sqlalchemy import text
from langchain_core.tools import tool
from app.db.session import engine

@tool
def run_safe_sql_select(sql_query: str) -> Dict[str, Any]:
    """Execute a strictly read-only SELECT SQL query with safety checks (max 50 rows)."""
    q = sql_query.strip()
    if not q.upper().startswith("SELECT"):
        return {"success": False, "error": "Security Error: Only SELECT queries are permitted in run_safe_sql_select."}
    
    # Check for disallowed keywords in select
    disallowed = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "GRANT", "REVOKE"]
    for word in disallowed:
        if f" {word} " in f" {q.upper()} ":
            return {"success": False, "error": f"Security Error: Disallowed keyword '{word}' detected."}

    try:
        with engine.connect() as conn:
            rows = conn.execute(text(q)).mappings().fetchmany(50)
            return {"success": True, "count": len(rows), "rows": [dict(r) for r in rows]}
    except Exception as e:
        return {"success": False, "error": str(e)}

SYSTEM_TOOLS = [
    run_safe_sql_select,
]
