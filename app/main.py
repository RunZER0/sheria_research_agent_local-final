import json
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .research_controller import ResearchController
from .config import get_settings
from .schemas import ChatRequest
from .store import LocalStore

load_dotenv()

settings = get_settings()
store = LocalStore(settings.sqlite_file)

app = FastAPI(title="Sheria Research Agent Local")

static_dir = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def index():
    return FileResponse(static_dir / "index.html")


@app.get("/health")
async def health():
    return {
        "ok": True,
        "model": settings.deepseek_model,
        "thinking": settings.deepseek_thinking,
        "has_deepseek_key": bool(settings.deepseek_api_key),
        "has_brave_key": bool(settings.brave_api_key),
    }


@app.post("/api/chat")
async def chat(request: ChatRequest):
    async def stream_events():
        try:
            controller = ResearchController(settings, store)
            async for item in controller.run(request):
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        except Exception as exc:
            # Emit a sanitized error event without stack traces or secrets
            payload = {
                "type": "error",
                "label": "Runtime error",
                "summary": "An internal error occurred during the run.",
                "payload": {
                    "error": exc.__class__.__name__,
                    "message": str(exc),
                },
            }
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(stream_events(), media_type="text/event-stream")
