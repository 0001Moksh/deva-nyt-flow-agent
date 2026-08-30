from sqlalchemy import create_engine, text
from app.config import settings

engine = create_engine(
    settings.get_database_url(),
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_timeout=30,
)

def test_db_connection() -> bool:
    """Test connection to PostgreSQL database."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            return True
    except Exception:
        return False
