import sys
import asyncio
import json

# Required on Windows 11 for Playwright async subprocesses inside FastAPI
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from fastapi import FastAPI, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from agents import run_supervisor_mission

app = FastAPI(title="BrowserPilot Qwen API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/stream")
async def stream_mission(
    request: Request,
    goal: str = Query(...),
    target: int = Query(10, ge=1, le=50),
):
    async def event_generator():
        try:
            async for event in run_supervisor_mission(goal, target):
                if await request.is_disconnected():
                    break
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'log': f'[Error] {e}', 'done': True})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")