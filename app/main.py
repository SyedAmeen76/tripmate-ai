import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.config import settings
from app.db.postgres import get_checkpointer
from app.graph.workflow import build_workflow

app = FastAPI(title="TripMate AI", version="0.2.0")

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


class TripPlanRequest(BaseModel):
    origin: str = Field(..., min_length=2)
    destination: str = Field(..., min_length=2)
    dates_or_days: str = Field(default="3 Days", min_length=1)
    travelers: int = Field(default=2, ge=1, le=20)
    budget: float = Field(..., gt=0)
    currency: str = Field(default="INR")
    natural_query: Optional[str] = None
    thread_id: Optional[str] = None


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    try:
        return templates.TemplateResponse(request, "index.html", {})
    except TypeError:
        return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
async def health():
    db_configured = bool((settings.database_url or "").strip())
    return {
        "status": "ok",
        "database": "configured" if db_configured else "unavailable",
    }


@app.get("/api/providers")
async def providers():
    keys = {
        "groq": bool((settings.groq_api_key or "").strip()),
        "aviationstack": bool((settings.aviationstack_api_key or "").strip()),
        "tavily": bool((settings.tavily_api_key or "").strip()),
    }
    return {
        "providers": {k: ("configured" if v else "missing") for k, v in keys.items()},
        "live_ready": all(keys.values()),
    }


@app.post("/api/plan")
async def create_plan(req: TripPlanRequest):
    try:
        thread_id = req.thread_id or f"thread-{uuid.uuid4().hex[:8]}"
        config = {"configurable": {"thread_id": thread_id}}

        initial_state = {
            "thread_id": thread_id,
            "origin": req.origin.strip().upper(),
            "destination": req.destination.strip(),
            "dates_or_days": req.dates_or_days.strip(),
            "travelers": req.travelers,
            "budget": float(req.budget),
            "currency": req.currency.strip().upper(),
            "natural_query": req.natural_query.strip() if req.natural_query else None,
        }

        async with get_checkpointer() as checkpointer:
            workflow = build_workflow(checkpointer=checkpointer)
            result = await workflow.ainvoke(initial_state, config=config)

        return {
            "thread_id": thread_id,
            "origin": result.get("origin", initial_state["origin"]),
            "destination": result.get("destination", initial_state["destination"]),
            "dates_or_days": result.get("dates_or_days", initial_state["dates_or_days"]),
            "travelers": result.get("travelers", initial_state["travelers"]),
            "flights_source": result.get("flights_source", "demo"),
            "hotels_source": result.get("hotels_source", "demo"),
            "flights": result.get("flights", []),
            "hotels": result.get("hotels", []),
            "itinerary": result.get("itinerary", []),
            "budget_summary": result.get("budget_summary", {}),
            "recommendation": result.get("recommendation", ""),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))