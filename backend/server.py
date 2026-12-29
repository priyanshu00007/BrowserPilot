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
from ollama import AsyncClient

import config
from tool_registry import list_tools
from agents import run_supervisor_mission, extraction_agent, verification_agent
from db import (
    list_missions, save_playbook, list_playbooks, delete_playbook,
    create_schedule, list_schedules, get_due_schedules, mark_schedule_ran, delete_schedule
)
from integrations import send_to_webhook

async def _scheduler_loop():
    while True:
        try:
            await asyncio.sleep(60)
            for job in get_due_schedules():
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

app = FastAPI(title="BrowserPilot V3 Pro API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 108+ Tools & Knowledge Base ---
@app.get("/api/tools")
def api_get_tools(category: str | None = Query(default=None)):
    all_tools = list_tools()
    categories = sorted(list({t["category"] for t in all_tools}))
    return {"total": len(all_tools), "categories": ["All"] + categories, "tools": list_tools(category)}

# --- Live Settings (No Server Restart Needed) ---
class SettingsUpdate(BaseModel):
    firecrawl_api_key: str | None = None
    ai_provider: str | None = None
    ollama_model: str | None = None
    cloud_base_url: str | None = None
    cloud_api_key: str | None = None
    cloud_model: str | None = None
    headless: bool | None = None

@app.get("/api/settings")
def api_get_settings():
    return config.get_public_settings()

@app.post("/api/settings")
def api_save_settings(req: SettingsUpdate):
    updates = {}
    if req.firecrawl_api_key is not None: updates["FIRECRAWL_API_KEY"] = req.firecrawl_api_key
    if req.ai_provider is not None: updates["AI_PROVIDER"] = req.ai_provider
    if req.ollama_model is not None: updates["OLLAMA_MODEL"] = req.ollama_model
    if req.cloud_base_url is not None: updates["CLOUD_BASE_URL"] = req.cloud_base_url
    if req.cloud_api_key is not None: updates["CLOUD_API_KEY"] = req.cloud_api_key
    if req.cloud_model is not None: updates["CLOUD_MODEL"] = req.cloud_model
    if req.headless is not None: updates["HEADLESS"] = "true" if req.headless else "false"
    config.save_settings(updates)
    return config.get_public_settings()

# --- Ollama Model Manager & Live Downloader ---
@app.get("/api/ollama/models")
async def api_ollama_models():
    try:
        client = AsyncClient(host=config.OLLAMA_HOST)
        res = await client.list()
        raw_models = getattr(res, "models", None) or (res.get("models", []) if isinstance(res, dict) else [])
        names = []
        for m in raw_models:
            name = getattr(m, "model", None) or getattr(m, "name", None) or (m.get("model") or m.get("name") if isinstance(m, dict) else None)
            if name:
                names.append(name)
        return {"models": names}
    except Exception as e:
        return {"models": [], "error": str(e)}

@app.get("/api/ollama/pull")
async def api_ollama_pull(model: str = Query(...)):
    async def pull_gen():
        try:
            client = AsyncClient(host=config.OLLAMA_HOST)
            stream = await client.pull(model=model, stream=True)
            async for chunk in stream:
                status = getattr(chunk, "status", None) or (chunk.get("status") if isinstance(chunk, dict) else "downloading")
                completed = getattr(chunk, "completed", None) or (chunk.get("completed") if isinstance(chunk, dict) else 0) or 0
                total = getattr(chunk, "total", None) or (chunk.get("total") if isinstance(chunk, dict) else 0) or 0
                pct = round((completed / total) * 100, 1) if total else 0
                yield f"data: {json.dumps({'status': status, 'percent': pct})}\n\n"
            yield f"data: {json.dumps({'status': 'complete', 'percent': 100, 'done': True})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e), 'done': True})}\n\n"

    return StreamingResponse(pull_gen(), media_type="text/event-stream")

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

# --- Mission Stream ---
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

# --- History, Playbooks, Schedules, Webhooks ---
@app.get("/api/missions")
def api_list_missions():
    return {"missions": list_missions()}

class PlaybookCreate(BaseModel):
    name: str
    goal: str
    urls: list[str]

@app.get("/api/playbooks")
def api_list_playbooks():
    return {"playbooks": list_playbooks()}

@app.post("/api/playbooks")
def api_create_playbook(req: PlaybookCreate):
    return {"id": save_playbook(req.name, req.goal, req.urls)}

@app.delete("/api/playbooks/{playbook_id}")
def api_delete_playbook(playbook_id: int):
    delete_playbook(playbook_id)
    return {"deleted": True}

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
    return {"id": create_schedule(req.goal, req.target_count, req.interval_minutes, req.webhook_url)}

@app.delete("/api/schedules/{schedule_id}")
def api_delete_schedule(schedule_id: int):
    delete_schedule(schedule_id)
    return {"deleted": True}

class WebhookPushRequest(BaseModel):
    webhook_url: str
    goal: str
    companies: list[dict]
    report: dict | None = None

@app.post("/api/webhook/send")
async def api_send_webhook(req: WebhookPushRequest):
    msg = await send_to_webhook(req.webhook_url, req.goal, req.companies, req.report)
    return {"message": msg}