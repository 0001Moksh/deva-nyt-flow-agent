from fastapi import APIRouter
from app.api.v1.endpoints import chat, confirm, widgets, sessions, telemetry, health

api_router = APIRouter()

# Mount agent sub-routes
api_router.include_router(chat.router, prefix="/agent", tags=["Chat & Agent"])
api_router.include_router(confirm.router, prefix="/agent", tags=["Confirmations"])
api_router.include_router(widgets.router, prefix="/agent", tags=["Widgets & Forms"])
api_router.include_router(sessions.router, prefix="/agent", tags=["Sessions & Memory"])
api_router.include_router(telemetry.router, prefix="/agent", tags=["Telemetry & Metrics"])
api_router.include_router(health.router, tags=["Health"])
