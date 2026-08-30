"""
Interactive Widgets & Dynamic Clarification System for Deva Frontend.
Provides schemas and helpers for returning interactive UI components to the frontend.
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class WidgetField(BaseModel):
    name: str = Field(..., description="Field parameter name submitted in form payload")
    label: str = Field(..., description="User-facing field title")
    type: str = Field(..., description="Field input type: text, number, select, date, time, textarea, checkbox, email")
    placeholder: Optional[str] = None
    default_value: Optional[Any] = None
    required: bool = True
    options: Optional[List[Dict[str, str]]] = Field(None, description="Key-value options for select/dropdown fields")
    help_text: Optional[str] = None

class FormWidget(BaseModel):
    widget_type: str = "form"
    widget_id: str
    title: str
    description: Optional[str] = None
    target_tool: str = Field(..., description="Tool name to execute upon form submission")
    submit_label: str = "Submit"
    fields: List[WidgetField]

class ConfirmationWidget(BaseModel):
    widget_type: str = "confirmation"
    widget_id: str
    confirmation_id: str
    title: str = "Confirm Action"
    message: str
    operation: str
    target: str
    severity: str = "danger"  # danger, warning, info
    confirm_label: str = "Confirm & Execute"
    cancel_label: str = "Cancel"

class TableWidget(BaseModel):
    widget_type: str = "table"
    widget_id: str
    title: str
    columns: List[str]
    rows: List[Dict[str, Any]]
    total_count: int
    has_more: bool = False

class ActionWidget(BaseModel):
    widget_type: str = "actions"
    widget_id: str
    title: str
    actions: List[Dict[str, Any]]  # list of action buttons with labels and payload

# Standard Pre-built Form Templates
def create_project_form_widget(widget_id: str = "form_create_project") -> Dict[str, Any]:
    return FormWidget(
        widget_id=widget_id,
        title="Create New College Project",
        description="Fill out the project details below to register a new project in the system.",
        target_tool="create_project",
        submit_label="Create Project",
        fields=[
            WidgetField(name="project_title", label="Project Title", type="text", placeholder="e.g. AI-Powered Smart Campus", required=True),
            WidgetField(name="project_description", label="Description", type="textarea", placeholder="Detailed project overview...", required=True),
            WidgetField(name="form_id", label="Form Template ID", type="text", placeholder="e.g. FORM2026_AI", required=True),
            WidgetField(name="team_id", label="Team ID", type="text", placeholder="e.g. team_01", required=True),
            WidgetField(name="supervisor_id", label="Supervisor ID", type="text", placeholder="e.g. sup_01 (Optional)", required=False),
            WidgetField(name="stage_status", label="Initial Stage", type="select", default_value="SYNOPSIS", options=[
                {"label": "Synopsis", "value": "SYNOPSIS"},
                {"label": "Progress 1", "value": "PROGRESS1"},
                {"label": "Progress 2", "value": "PROGRESS2"},
                {"label": "Final", "value": "FINAL"},
            ]),
        ]
    ).model_dump()

def create_student_form_widget(widget_id: str = "form_create_student") -> Dict[str, Any]:
    return FormWidget(
        widget_id=widget_id,
        title="Enroll New Student",
        description="Enter the student credentials and academic details.",
        target_tool="create_student",
        submit_label="Enroll Student",
        fields=[
            WidgetField(name="name", label="Full Name", type="text", placeholder="e.g. Rahul Sharma", required=True),
            WidgetField(name="rollno", label="Roll Number", type="text", placeholder="e.g. 23AI01", required=True),
            WidgetField(name="mail", label="Email Address", type="email", placeholder="rahul@college.edu", required=True),
            WidgetField(name="branch", label="Branch", type="select", options=[
                {"label": "Artificial Intelligence (AI)", "value": "AI"},
                {"label": "Computer Science (CSE)", "value": "CSE"},
                {"label": "Electronics (ECE)", "value": "ECE"},
                {"label": "Mechanical (ME)", "value": "ME"},
                {"label": "Civil (CE)", "value": "CIVIL"},
            ], required=True),
            WidgetField(name="batch", label="Batch", type="text", placeholder="e.g. 2023-2027", required=True),
            WidgetField(name="password", label="Initial Password", type="text", default_value="Student@123", required=True),
        ]
    ).model_dump()

def create_meeting_form_widget(widget_id: str = "form_schedule_meeting") -> Dict[str, Any]:
    return FormWidget(
        widget_id=widget_id,
        title="Schedule Project Review Meeting",
        description="Configure meeting date, time, mode, and project details.",
        target_tool="create_meeting",
        submit_label="Schedule Meeting",
        fields=[
            WidgetField(name="project_id", label="Project ID", type="text", placeholder="e.g. PROJ_001", required=True),
            WidgetField(name="supervisor_id", label="Supervisor ID", type="text", placeholder="e.g. SUP_001", required=True),
            WidgetField(name="meeting_date", label="Meeting Date", type="date", required=True),
            WidgetField(name="meeting_time", label="Meeting Time", type="time", required=True),
            WidgetField(name="mode", label="Mode", type="select", default_value="ONLINE", options=[
                {"label": "Online (Google Meet / Zoom)", "value": "ONLINE"},
                {"label": "Offline (Campus Lab / Room)", "value": "OFFLINE"},
            ]),
            WidgetField(name="stage", label="Project Stage", type="select", default_value="SYNOPSIS", options=[
                {"label": "Synopsis", "value": "SYNOPSIS"},
                {"label": "Progress 1", "value": "PROGRESS1"},
                {"label": "Progress 2", "value": "PROGRESS2"},
                {"label": "Final Submission", "value": "FINAL"},
            ]),
            WidgetField(name="location_or_link", label="Location / Meeting Link", type="text", placeholder="https://meet.google.com/xyz or Lab 302", required=False),
        ]
    ).model_dump()
