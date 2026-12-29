import sys
import asyncio
import json
from contextlib import asynccontextmanager

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from fastapi import FastAPI, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agents import run_supervisor_mission, extraction_agent, verification_agent
from db import (
    list_missions, save_playbook, list_playbooks, delete_playbook,
    create_schedule, list_schedules, get_due_schedules, mark_schedule_ran, delete_schedule
)
from integrations import send_to_webhook

async def _scheduler_loop():
    """Checks SQLite every 60s and runs due scheduled missions automatically."""
    while True:
        try:
            await asyncio.sleep(60)
            due = get_due_schedules()
            for job in due:
                mark_schedule_ran(job["id"], job["interval_minutes"])
                async for _ in run_supervisor_mission(
                    job["goal"], job["target_count"], webhook_url=job.get("webhook_url")
                ):
                    pass
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[Scheduler Error] {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_scheduler_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

app = FastAPI(title="BrowserPilot V3 API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Extension Endpoint ---
class TabAnalyzeRequest(BaseModel):
    goal: str
    url: str
    page_text: str
    emails: list[str] = []
    phones: list[str] = []

@app.post("/api/extension/extract-tab")
async def extract_current_tab(req: TabAnalyzeRequest):
    raw = await extraction_agent(req.goal, req.url, req.page_text, {"emails": req.emails, "phones": req.phones})
    verified, seen = [], set()
    for item in raw:
        ok, record, _ = verification_agent(item, req.url, seen)
        if ok:
            seen.add(record["name"].lower())
            verified.append(record)
    return {"companies": verified}

# --- Mission Stream (Supports Playbook Replay + Webhook) ---
@app.get("/api/stream")
async def stream_mission(
    request: Request,
    goal: str = Query(...),
    target: int = Query(10, ge=1, le=50),
    playbook_id: int | None = Query(default=None),
    webhook_url: str | None = Query(default=None),
):
    async def event_generator():
        try:
            async for event in run_supervisor_mission(goal, target, playbook_id, webhook_url):
                if await request.is_disconnected():
                    break
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'log': f'[Error] {e}', 'done': True})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

# --- History Endpoints ---
@app.get("/api/missions")
def api_list_missions():
    return {"missions": list_missions()}

# --- Playbook Endpoints ---
class PlaybookCreate(BaseModel):
    name: str
    goal: str
    urls: list[str]

@app.get("/api/playbooks")
def api_list_playbooks():
    return {"playbooks": list_playbooks()}

@app.post("/api/playbooks")
def api_create_playbook(req: PlaybookCreate):
    pid = save_playbook(req.name, req.goal, req.urls)
    return {"id": pid}

@app.delete("/api/playbooks/{playbook_id}")
def api_delete_playbook(playbook_id: int):
    delete_playbook(playbook_id)
    return {"deleted": True}

# --- Schedule Endpoints ---
class ScheduleCreate(BaseModel):
    goal: str
    target_count: int = 10
    interval_minutes: int = 1440
    webhook_url: str | None = None

@app.get("/api/schedules")
def api_list_schedules():
    return {"schedules": list_schedules()}

@app.post("/api/schedules")
def api_create_schedule(req: ScheduleCreate):
    sid = create_schedule(req.goal, req.target_count, req.interval_minutes, req.webhook_url)
    return {"id": sid}

@app.delete("/api/schedules/{schedule_id}")
def api_delete_schedule(schedule_id: int):
    delete_schedule(schedule_id)
    return {"deleted": True}

# --- Manual Webhook / Google Sheets Push ---
class WebhookPushRequest(BaseModel):
    webhook_url: str
    goal: str
    companies: list[dict]
    report: dict | None = None

@app.post("/api/webhook/send")
async def api_send_webhook(req: WebhookPushRequest):
    msg = await send_to_webhook(req.webhook_url, req.goal, req.companies, req.report)
    return {"message": msg}