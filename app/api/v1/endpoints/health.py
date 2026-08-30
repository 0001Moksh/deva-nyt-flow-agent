from fastapi import APIRouter
from app.db.session import test_db_connection
from app.config import settings

router = APIRouter()

@router.get("/health")
async def health_check():
    """Health check for the Deva backend and PostgreSQL connectivity."""
    db_ok = test_db_connection()
    return {
        "status": "healthy" if db_ok else "degraded",
        "app_name": settings.PROJECT_NAME,
        "environment": settings.APP_ENV,
        "database_connected": db_ok,
        "langsmith_tracing": settings.LANGCHAIN_TRACING_V2,
    }
