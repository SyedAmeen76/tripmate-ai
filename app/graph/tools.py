from typing import Any, Dict, List, Tuple
import httpx

from app.config import settings


def _extract_iata(text: str) -> str:
    """Extract a 3-letter IATA code if present like 'Bora Bora (BOB)' -> 'BOB', else uppercase token."""
    cleaned = (text or "").strip()
    if "(" in cleaned and ")" in cleaned:
        inside = cleaned.split("(", 1)[1].split(")", 1)[0].strip().upper()
        if len(inside) == 3 and inside.isalpha():
            return inside
    tokens = [t.strip("() ,.-").upper() for t in cleaned.split()]
    for tok in tokens:
        if len(tok) == 3 and tok.isalpha():
            return tok
    return cleaned[:3].upper() if cleaned else "UNK"


async def fetch_flights(
    origin: str,
    destination: str,
    travelers: int,
    currency: str,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fetch flights from AviationStack if API key is set; otherwise return demo options."""
    multiplier = 1.0 if currency.upper() == "INR" else 0.012
    base_fare = round(6800 * max(1, travelers) * multiplier, 2)

    if not settings.aviationstack_api_key:
        return (
            [
                {
                    "airline": "Global Air Connect",
                    "flight_code": "TM-101",
                    "route": f"{origin.upper()} → {destination}",
                    "schedule": "08:15 AM – 11:45 AM",
                    "estimated_fare": base_fare,
                },
                {
                    "airline": "SkyLine Express",
                    "flight_code": "TM-204",
                    "route": f"{origin.upper()} → {destination}",
                    "schedule": "04:30 PM – 08:10 PM",
                    "estimated_fare": round(base_fare * 1.12, 2),
                },
            ],
            "demo",
        )

    dep_iata = _extract_iata(origin)
    arr_iata = _extract_iata(destination)

    params = {
        "access_key": settings.aviationstack_api_key,
        "dep_iata": dep_iata,
        "arr_iata": arr_iata,
        "limit": 3,
    }

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get("http://api.aviationstack.com/v1/flights", params=params)
            resp.raise_for_status()
            payload = resp.json()

        rows = payload.get("data") or []
        if not rows:
            raise ValueError("No flight records returned by AviationStack")

        normalized: List[Dict[str, Any]] = []
        for idx, item in enumerate(rows[:3]):
            airline_name = (item.get("airline") or {}).get("name") or "Commercial Carrier"
            flight_code = (item.get("flight") or {}).get("iata") or f"AV-{100 + idx}"
            dep_time = ((item.get("departure") or {}).get("scheduled") or "TBD")[:16]
            arr_time = ((item.get("arrival") or {}).get("scheduled") or "TBD")[:16]
            normalized.append(
                {
                    "airline": airline_name,
                    "flight_code": flight_code,
                    "route": f"{dep_iata} → {arr_iata}",
                    "schedule": f"{dep_time} – {arr_time}",
                    "estimated_fare": round(base_fare * (1 + idx * 0.08), 2),
                }
            )
        return normalized, "verified"

    except Exception:
        return (
            [
                {
                    "airline": "Fallback Air Route",
                    "flight_code": "TM-FALLBACK",
                    "route": f"{origin.upper()} → {destination}",
                    "schedule": "09:00 AM – 12:30 PM",
                    "estimated_fare": base_fare,
                }
            ],
            "demo",
        )


async def fetch_hotels_and_tips(
    destination: str,
    dates_or_days: str,
    currency: str,
    notes: str | None = None,
) -> Tuple[List[Dict[str, Any]], str, str]:
    """Search hotels and destination tips via Tavily if API key is set; otherwise use demo data."""
    multiplier = 1.0 if currency.upper() == "INR" else 0.012
    nightly_rate = round(3400 * multiplier, 2)

    default_hotels = [
        {
            "name": f"{destination} Harbor View Stay",
            "area": "Central / Scenic District",
            "price_per_night": nightly_rate,
            "notes": "Convenient transit access and guest-rated comfort.",
        },
        {
            "name": f"{destination} Boutique Retreat",
            "area": "Quiet Leisure Quarter",
            "price_per_night": round(nightly_rate * 1.25, 2),
            "notes": "Ideal for relaxed stays and easy sightseeing.",
        },
    ]
    default_tip = (
        f"Plan {dates_or_days} in {destination} around early-morning outings and pre-booked airport transfers."
        + (f" Noted preference: {notes}" if notes else "")
    )

    if not settings.tavily_api_key:
        return default_hotels, default_tip, "demo"

    query = f"best hotels and travel tips for {destination} for {dates_or_days}" + (
        f" {notes}" if notes else ""
    )

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": settings.tavily_api_key,
                    "query": query,
                    "max_results": 3,
                    "include_answer": True,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        results = data.get("results") or []
        hotels: List[Dict[str, Any]] = []
        for idx, r in enumerate(results[:2]):
            title = (r.get("title") or f"{destination} Stay Option {idx + 1}")[:70]
            snippet = (r.get("content") or "Verified search result.")[:130]
            hotels.append(
                {
                    "name": title,
                    "area": destination,
                    "price_per_night": round(nightly_rate * (1 + idx * 0.15), 2),
                    "notes": snippet,
                }
            )

        tip = data.get("answer") or default_tip
        if not hotels:
            return default_hotels, tip, "demo"
        return hotels, tip, "verified"

    except Exception:
        return default_hotels, default_tip, "demo"