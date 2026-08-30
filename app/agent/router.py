from collections import defaultdict
from typing import Dict, List, Optional
from pydantic import BaseModel, Field, field_validator
from app.config import settings

class RouteDecision(BaseModel):
    domains: list[str] = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str

    @field_validator("domains")
    @classmethod
    def domains_must_be_valid(cls, v):
        for d in v:
            if d not in settings.VALID_DOMAINS:
                raise ValueError(f"Invalid domain: {d}")
        return v

DOMAIN_KEYWORDS = {
    "projects": [
        "project", "projects", "leaderboard", "rank", "score", "dashboard",
        "unassigned project", "stage", "final score", "admin score"
    ],
    "students": [
        "student", "students", "rollno", "roll number", "batch", "branch", "branches",
        "ai", "cse", "ece", "me", "civil", "otp_verified", "unassigned student",
        "kitne", "count", "number of", "how many", "unassigned", "enroll", "student details"
    ],
    "supervisors": [
        "supervisor", "supervisors", "request", "approve supervisor", "reject supervisor",
        "faculty", "guide", "advisor"
    ],
    "teams": [
        "team", "teams", "leader", "member", "members", "join request", "unassigned",
        "team size", "team length"
    ],
    "submissions": [
        "synopsis", "progress1", "progress2", "final submission", "submission",
        "document", "revision", "peer review", "supervisor review", "deliverable"
    ],
    "meetings": [
        "meeting", "meetings", "attendance", "reschedule", "online", "offline",
        "schedule meeting", "meeting link", "session"
    ],
    "forms": [
        "form", "forms", "template", "templates", "timeline", "deadline", "fields"
    ],
    "tasks": [
        "task", "tasks", "overdue", "priority", "due date", "assigned task"
    ],
    "notifications": [
        "notification", "notifications", "otp", "email", "mail", "send email", "chat"
    ],
    "admin": [
        "admin", "admins", "password", "department", "admin settings"
    ],
    "leaderboard": [
        "leaderboard", "rank", "top ranked", "highest score"
    ],
    "system": [
        "sql", "safe query", "system", "health", "database stats"
    ],
}

def route_request(user_query: str, last_domains: Optional[List[str]] = None) -> RouteDecision:
    q = user_query.lower().strip()
    scores: Dict[str, int] = defaultdict(int)
    for domain, kws in DOMAIN_KEYWORDS.items():
        for kw in kws:
            if kw in q:
                scores[domain] += 1

    if not scores:
        if last_domains:
            return RouteDecision(
                domains=last_domains,
                confidence=0.85,
                reason=f"Follow-up query: preserved active domain context ({', '.join(last_domains)})"
            )
        return RouteDecision(
            domains=["projects", "students"],
            confidence=0.5,
            reason="No explicit domain match; defaulting to general overview [projects, students]"
        )

    ranked = sorted(scores.items(), key=lambda x: -x[1])
    top = ranked[0][1]
    selected = [d for d, s in ranked if s >= top][:2]
    conf = min(0.99, 0.55 + 0.1 * top)
    return RouteDecision(
        domains=selected,
        confidence=conf,
        reason=f"Keyword scores: {dict(ranked[:4])}"
    )
