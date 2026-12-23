import json
import re
from typing import Any, Dict, List, TypedDict

from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

from app.config import settings
from app.graph.tools import fetch_flights, fetch_hotels_and_tips


class TripGraphState(TypedDict, total=False):
    thread_id: str
    origin: str
    destination: str
    dates_or_days: str
    travelers: int
    budget: float
    currency: str
    natural_query: str | None
    flights: List[Dict[str, Any]]
    flights_source: str
    hotels: List[Dict[str, Any]]
    hotels_source: str
    research_tip: str
    itinerary: List[Dict[str, Any]]
    budget_summary: Dict[str, Any]
    recommendation: str


def _parse_days(dates_or_days: str) -> int:
    match = re.search(r"(\d+)", dates_or_days or "")
    if match:
        return max(1, min(14, int(match.group(1))))
    return 3


def _fallback_itinerary(destination: str, num_days: int, notes: str | None) -> List[Dict[str, Any]]:
    plan: List[Dict[str, Any]] = []
    for day in range(1, num_days + 1):
        if day == 1:
            title = f"Arrival in {destination} & First Impressions"
            details = "Arrive, complete airport transfer and hotel check-in, take a relaxed walk nearby, and enjoy dinner."
        elif day == num_days and num_days > 1:
            title = f"Final Morning & Departure from {destination}"
            details = "Enjoy breakfast, pick up local keepsakes, check out, and head to the airport for your return flight."
        else:
            title = f"Explore {destination} — Highlights & Local Culture"
            details = "Dedicate daytime hours to top landmarks and viewpoints, with an unhurried evening meal."

        if notes:
            details = f"{details} (Preference: {notes})"
        plan.append({"day": day, "title": title, "details": details})
    return plan


async def flight_agent(state: TripGraphState) -> Dict[str, Any]:
    flights, source = await fetch_flights(
        origin=state["origin"],
        destination=state["destination"],
        travelers=state["travelers"],
        currency=state["currency"],
    )
    return {"flights": flights, "flights_source": source}


async def stay_research_agent(state: TripGraphState) -> Dict[str, Any]:
    hotels, tip, source = await fetch_hotels_and_tips(
        destination=state["destination"],
        dates_or_days=state["dates_or_days"],
        currency=state["currency"],
        notes=state.get("natural_query"),
    )
    return {"hotels": hotels, "research_tip": tip, "hotels_source": source}


async def itinerary_agent(state: TripGraphState) -> Dict[str, Any]:
    num_days = _parse_days(state["dates_or_days"])
    destination = state["destination"]
    notes = state.get("natural_query")

    if not settings.groq_api_key:
        return {"itinerary": _fallback_itinerary(destination, num_days, notes)}

    try:
        llm = ChatGroq(
            api_key=settings.groq_api_key,
            model=settings.groq_model or "llama-3.3-70b-versatile",
            temperature=0.3,
        )
        prompt = (
            f"Create a {num_days}-day travel itinerary for {state['travelers']} traveler(s) "
            f"going from {state['origin']} to {destination} with budget {state['budget']} {state['currency']}. "
            f"Extra notes: {notes or 'None'}. "
            "Return ONLY a valid JSON array of objects with keys: day (int), title (str), details (str)."
        )
        response = await llm.ainvoke(prompt)
        raw = response.content if isinstance(response.content, str) else str(response.content)
        json_match = re.search(r"\[[\s\S]*\]", raw)
        if json_match:
            parsed = json.loads(json_match.group(0))
            if isinstance(parsed, list) and parsed:
                cleaned = [
                    {
                        "day": int(item.get("day", idx + 1)),
                        "title": str(item.get("title", f"Day {idx + 1}")),
                        "details": str(item.get("details", "")),
                    }
                    for idx, item in enumerate(parsed[:num_days])
                ]
                return {"itinerary": cleaned}
    except Exception:
        pass

    return {"itinerary": _fallback_itinerary(destination, num_days, notes)}


async def budget_agent(state: TripGraphState) -> Dict[str, Any]:
    num_days = _parse_days(state["dates_or_days"])
    nights = max(1, num_days - 1)
    travelers = max(1, int(state["travelers"]))
    currency = state["currency"].upper()
    budget = float(state["budget"])
    multiplier = 1.0 if currency == "INR" else 0.012

    flights = state.get("flights") or []
    hotels = state.get("hotels") or []

    flight_cost = float(flights[0]["estimated_fare"]) if flights else round(6800 * travelers * multiplier, 2)
    nightly_rate = float(hotels[0]["price_per_night"]) if hotels else round(3400 * multiplier, 2)
    hotel_cost = round(nightly_rate * nights, 2)
    daily_activities_food = round(2400 * travelers * num_days * multiplier, 2)

    estimated_total = round(flight_cost + hotel_cost + daily_activities_food, 2)
    shortfall = round(max(0.0, estimated_total - budget), 2)

    tip = state.get("research_tip") or ""
    if shortfall > 0:
        rec = (
            f"Estimated total is {estimated_total:,.0f} {currency} against a {budget:,.0f} {currency} budget "
            f"(shortfall of {shortfall:,.0f} {currency}). Consider lower-fare flight options, a shorter stay, "
            f"or adjusting your budget. {tip}".strip()
        )
    else:
        rec = (
            f"Estimated total is {estimated_total:,.0f} {currency}, which fits within your {budget:,.0f} {currency} budget. "
            f"{tip}".strip()
        )

    return {
        "budget_summary": {
            "currency": currency,
            "budget": budget,
            "estimated_total": estimated_total,
            "shortfall": shortfall,
        },
        "recommendation": rec,
    }


def build_workflow(checkpointer: Any = None):
    graph = StateGraph(TripGraphState)
    graph.add_node("flight_agent", flight_agent)
    graph.add_node("stay_research_agent", stay_research_agent)
    graph.add_node("itinerary_agent", itinerary_agent)
    graph.add_node("budget_agent", budget_agent)

    graph.add_edge(START, "flight_agent")
    graph.add_edge("flight_agent", "stay_research_agent")
    graph.add_edge("stay_research_agent", "itinerary_agent")
    graph.add_edge("itinerary_agent", "budget_agent")
    graph.add_edge("budget_agent", END)

    return graph.compile(checkpointer=checkpointer)