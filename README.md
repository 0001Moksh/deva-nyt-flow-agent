# 🛡️ Deva PMS Backend - Secure Admin Agent (FastAPI)

Production-grade, high-performance, and cyber-secure FastAPI backend for the **DPG ITM College University Project Management System Admin Agent (Deva)**.

Built with **LangGraph**, **LiteLLM (Groq & Gemini Fallback Gateway)**, **LangSmith Tracing**, **SQLAlchemy Database Connection Pooler**, **Sliding-Window Rate Limiting**, and an **Interactive Dynamic Widget & Form Engine**.

---

## 📋 Table of Contents
1. [Architecture Overview](#-architecture-overview)
2. [Quick Start & Setup](#-quick-start--setup)
3. [Authentication & Security](#-authentication--security)
4. [API Endpoints Reference](#-api-endpoints-reference)
5. [Interactive UI Widgets Protocol (Frontend Integration)](#-interactive-ui-widgets-protocol-frontend-integration)
6. [Server-Sent Events (SSE) Streaming Guide](#-server-sent-events-sse-streaming-guide)
7. [Destructive Operations & Two-Step Confirmation](#-destructive-operations--two-step-confirmation)
8. [Session & Memory Management](#-session--memory-management)
9. [Telemetry & LangSmith Tracing](#-telemetry--langsmith-tracing)
10. [Error Handling](#-error-handling)

---

## 🏗️ Architecture Overview

```
[ Frontend React / Next.js UI ]
             │
             ▼
   [ FastAPI Gateway ] ──> (JWT / API-Key Auth + Sliding Window Rate Limiter)
             │
             ▼
[ Deterministic Domain Router ] (Projects, Students, Supervisors, Teams, Submissions, Meetings, Forms, Tasks)
             │
             ▼
   [ LangGraph Engine ] ──> [ Multi-Turn Memory Store ] (Session Thread History)
             │
      ┌──────┴──────┐
      ▼             ▼
[ LiteLLM Fallback ] [ Safe Tool Executor ]
(Groq ──> Gemini)    (RBAC + Server Confirmation Manager)
                            │
                            ▼
              [ PostgreSQL (Supabase Pooler) + SMTP Mailer ]
```

---

## 🚀 Quick Start & Setup

### 1. Requirements
- Python 3.10+
- PostgreSQL Database (Supabase)

### 2. Install Dependencies
```bash
cd deva_backend
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your keys:
```bash
cp .env.example .env
```

Key environment variables:
- `GEMINI_API_KEY`: Google AI Studio Gemini API Key.
- `GROQ_API_KEY`: Groq Cloud API Key.
- `DATABASE_USERNAME`, `DATABASE_PASSWORD`, `DATABASE_HOST`: PostgreSQL credentials.
- `API_KEY`: Backend secret API key (default: `deva_admin_secret_api_key_2026`).
- `JWT_SECRET_KEY`: Secret used to sign/verify JWT tokens.
- `LANGCHAIN_TRACING_V2`: Set to `true` to stream traces to LangSmith.

### 4. Start the Server
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive OpenAPI documentation is available at:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

---

## 🔐 Authentication & Security

Every request to the agent API should include either a **Bearer JWT Token** or an **API Key Header**.

### Headers
```http
Authorization: Bearer <your-jwt-token>
# OR
X-API-Key: deva_admin_secret_api_key_2026
```

### Role-Based Access Control (RBAC)
- **`ADMIN`**: Full read, create, update, and confirmation-gated delete privileges.
- **`SUPERVISOR`**: Read, review, approve, reject, schedule meetings.
- **`STUDENT`**: Read project info, submit stage deliverables, vote on peer reviews.

---

## 📡 API Endpoints Reference

Base URL: `http://localhost:8000/api/v1`

### 1. Chat (Synchronous JSON)
`POST /api/v1/agent/chat`

Handles standard queries, executes database tools, preserves multi-turn session memory, and optionally returns structured widgets.

#### Request Body:
```json
{
  "query": "AI branch ke students jo kisi bhi team mein nahi hain unka count batao",
  "session_id": "sess_user_12345",
  "admin_id": "ADMIN001"
}
```

#### Response Body (`200 OK`):
```json
{
  "success": true,
  "response": "There are currently 52 students registered in the AI branch who are not part of any team.",
  "session_id": "sess_user_12345",
  "domains": ["students"],
  "widget": null,
  "trace": {
    "request_id": "e4293f9c-7057-4148-8dfa-8a4b3d75862b",
    "latency_ms": 780.2,
    "input_tokens": 1850,
    "output_tokens": 28,
    "total_tokens": 1878,
    "estimated_cost_usd": 0.000098,
    "tool_traces": [
      {
        "tool_name": "count_students",
        "latency_ms": 612.4,
        "success": true
      }
    ]
  }
}
```

---

### 2. Chat Streaming (Server-Sent Events)
`POST /api/v1/agent/chat/stream`

Streams real-time tokens, tool executions, and widget payloads as they happen.

#### Request Body:
```json
{
  "query": "Show me top ranked projects",
  "session_id": "sess_user_12345"
}
```

#### SSE Stream Events Emitted:
```
event: routing
data: {"domains": ["projects", "leaderboard"], "reason": "Keyword scores: {'projects': 2, 'leaderboard': 1}"}

event: tool_call
data: {"tool_name": "get_leaderboard", "latency_ms": 320.5, "success": true}

event: token
data: {"token": "Here are the "}

event: token
data: {"token": "top ranked projects "}

event: token
data: {"token": "in the institution: "}

event: done
data: {"session_id": "sess_user_12345", "trace": {...}}
```

---

### 3. Two-Step Confirmation for Destructive Actions
`POST /api/v1/agent/confirm`

When a destructive action (such as deleting a student, project, or supervisor) is requested, the agent pauses and generates a `confirmation_id`. The action is executed only when confirmed.

#### Request Body:
```json
{
  "confirmation_id": "conf_a7b2c9e10d3f"
}
```

#### Response Body (`200 OK`):
```json
{
  "success": true,
  "result": {
    "success": true,
    "message": "Student with rollno 23AI01 deleted",
    "rows_affected": 1
  },
  "tool_name": "delete_student_by_rollno",
  "operation": "DELETE"
}
```

---

### 4. Widget Action Submission
`POST /api/v1/agent/widget-action`

Submits data filled out in an interactive frontend widget (e.g. creating a project or scheduling a meeting) directly into the agent's tools.

#### Request Body:
```json
{
  "widget_id": "form_create_project",
  "target_tool": "create_project",
  "payload": {
    "project_title": "AI Campus Navigator",
    "project_description": "Smart indoor positioning system using BLE beacons.",
    "form_id": "form_01",
    "team_id": "team_01",
    "supervisor_id": "sup_01",
    "stage_status": "SYNOPSIS"
  },
  "session_id": "sess_user_12345"
}
```

#### Response Body (`200 OK`):
```json
{
  "success": true,
  "widget_id": "form_create_project",
  "tool_name": "create_project",
  "result": {
    "success": true,
    "message": "Project 'AI Campus Navigator' created successfully.",
    "project_id": "proj_9f2a71d0e1"
  }
}
```

---

### 5. Session Management
- `GET /api/v1/agent/sessions`: List all active session IDs.
- `GET /api/v1/agent/sessions/{session_id}/history`: Retrieve full chat history for a session.
- `DELETE /api/v1/agent/sessions/{session_id}`: Clear memory for a session.

---

### 6. Telemetry & Metrics (Admin Only)
- `GET /api/v1/agent/traces?limit=20`: Get recent request traces with token counts, latency, and tool logs.
- `GET /api/v1/agent/metrics`: Aggregated usage statistics (total requests, total tokens, provider breakdown, total cost).

---

### 7. Health Check
- `GET /api/v1/health`: Checks backend health and PostgreSQL pooler connectivity.

---

## 🧩 Interactive UI Widgets Protocol (Frontend Integration)

When the agent determines that an interactive widget or form is the best way to collect user input, the response includes a `widget` object.

### Supported Widget Types

#### 1. Form Widget (`widget_type: "form"`)
Rendered when creating a project, enrolling a student, configuring a form template, or scheduling a meeting.

```json
{
  "widget_type": "form",
  "widget_id": "form_create_student",
  "title": "Enroll New Student",
  "description": "Enter the student credentials and academic details.",
  "target_tool": "create_student",
  "submit_label": "Enroll Student",
  "fields": [
    {
      "name": "name",
      "label": "Full Name",
      "type": "text",
      "placeholder": "e.g. Rahul Sharma",
      "required": true
    },
    {
      "name": "rollno",
      "label": "Roll Number",
      "type": "text",
      "placeholder": "e.g. 23AI01",
      "required": true
    },
    {
      "name": "mail",
      "label": "Email Address",
      "type": "email",
      "placeholder": "rahul@college.edu",
      "required": true
    },
    {
      "name": "branch",
      "label": "Branch",
      "type": "select",
      "options": [
        {"label": "Artificial Intelligence (AI)", "value": "AI"},
        {"label": "Computer Science (CSE)", "value": "CSE"},
        {"label": "Electronics (ECE)", "value": "ECE"}
      ],
      "required": true
    }
  ]
}
```

**Frontend Rendering Guidance:**
1. Dynamically render an HTML `<form>` using the `fields` array.
2. Render inputs based on `type` (`text`, `number`, `email`, `select`, `date`, `time`, `textarea`).
3. On form submission, send `POST /api/v1/agent/widget-action` with `{ widget_id, target_tool, payload: formValues, session_id }`.

---

#### 2. Confirmation Widget (`widget_type: "confirmation"`)
Rendered when a critical or destructive action requires confirmation.

```json
{
  "widget_type": "confirmation",
  "widget_id": "widget_conf_a7b2c9e10d3f",
  "confirmation_id": "conf_a7b2c9e10d3f",
  "title": "Destructive Action Confirmation",
  "message": "Execute DELETE operation 'delete_student_by_rollno' on rollno 23AI01",
  "operation": "DELETE",
  "target": "delete_student_by_rollno",
  "severity": "danger",
  "confirm_label": "Confirm & Execute",
  "cancel_label": "Cancel"
}
```

**Frontend Rendering Guidance:**
1. Display a modal/dialog with a red warning banner.
2. On clicking **Confirm & Execute**, call `POST /api/v1/agent/confirm` with `{ "confirmation_id": "conf_a7b2c9e10d3f" }`.

---

## ⚡ Server-Sent Events (SSE) Streaming Guide

To implement real-time streaming in React / TypeScript:

```typescript
import { fetchEventSource } from '@microsoft/fetch-event-source';

async function streamAgentResponse(query: string, sessionId: string, onToken: (t: string) => void, onWidget: (w: any) => void) {
  await fetchEventSource('http://localhost:8000/api/v1/agent/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-API-Key': 'deva_admin_secret_api_key_2026',
    },
    body: JSON.stringify({
      query: query,
      session_id: sessionId,
    }),
    onmessage(ev) {
      if (ev.event === 'token') {
        const data = JSON.parse(ev.data);
        onToken(data.token);
      } else if (ev.event === 'widget') {
        const widgetData = JSON.parse(ev.data);
        onWidget(widgetData);
      } else if (ev.event === 'tool_call') {
        console.log('Tool Executed:', JSON.parse(ev.data));
      }
    },
    onerror(err) {
      console.error('SSE Stream Error:', err);
    }
  });
}
```

---

## 🧪 Testing

Run automated tests:
```bash
pytest
```

To test health and database connection:
```bash
curl http://localhost:8000/api/v1/health
```

---

## 👥 Authors & Credits
- **Architect & Developer**: Moksh Bhardwaj (CTO, NexYug Tech)
- **Platform**: DPG ITM College University Project Management System
