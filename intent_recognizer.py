"""
ml/intent_recognizer.py
Lightweight NLP intent recognition using keyword/regex matching.
No external ML library required — works offline and is fast.
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Optional, List

logger = logging.getLogger(__name__)

# ── Known city / station names ────────────────────────────────────────────────
KNOWN_CITIES = [
    "hyderabad", "vijayawada", "vizag", "visakhapatnam",
    "warangal", "tirupati", "nalgonda", "karimnagar",
    "bengaluru", "bangalore", "chennai", "mumbai", "delhi",
    "secunderabad", "guntur", "rajahmundry", "nellore",
]

# ── Intent patterns ───────────────────────────────────────────────────────────
INTENT_PATTERNS = [
    # next_transport — "next bus/train to X"
    (
        r"\b(next|upcoming|nearest|coming)\b.*\b(bus|train|transport)\b",
        "next_transport",
    ),
    (
        r"\b(bus|train)\b.*\b(next|upcoming|soon|available)\b",
        "next_transport",
    ),
    # schedule_info — "schedule / timings / when does X leave"
    (
        r"\b(schedule|timetable|timings?|time|when|what time|departure|arrival)\b",
        "schedule_info",
    ),
    # availability_check — "seats / available / booked"
    (
        r"\b(seat|seats|available|availability|booked|capacity|full)\b",
        "availability_check",
    ),
    # delay_status — "delayed / late / on time"
    (
        r"\b(delay|delayed|late|on.?time|status|running)\b",
        "delay_status",
    ),
    # route_info — "route / stops / via / how to go"
    (
        r"\b(route|stops?|via|path|how to go|way to)\b",
        "route_info",
    ),
    # duration — "how long / duration / travel time"
    (
        r"\b(how long|duration|travel time|journey time|takes?)\b",
        "duration_query",
    ),
    # fare — "fare / price / cost / ticket"
    (
        r"\b(fare|price|cost|ticket|charge|fee)\b",
        "fare_query",
    ),
    # history — "my history / past queries / what I asked"
    (
        r"\b(history|past|previous|my queries|my bookings)\b",
        "user_history",
    ),
    # analytics — "analytics / statistics / report"
    (
        r"\b(analytics|statistics|stats|report|summary)\b",
        "analytics",
    ),
    # greeting
    (
        r"^(hi|hello|hey|good (morning|afternoon|evening)|namaste)\b",
        "greeting",
    ),
    # help
    (
        r"\b(help|assist|support|what can you|commands?)\b",
        "help",
    ),
]


@dataclass
class ParsedIntent:
    intent: str                  = "unknown"
    transport_type: str          = ""          # 'bus' | 'train' | ''
    route_keyword: str           = ""          # extracted city/route
    source_city: str             = ""
    dest_city: str               = ""
    confidence: float            = 0.0
    raw_text: str                = ""
    keywords: List[str]          = field(default_factory=list)


def parse_intent(text: str) -> ParsedIntent:
    """
    Parse a natural-language query and return a ParsedIntent.

    Examples
    --------
    >>> parse_intent("next bus to Vijayawada")
    ParsedIntent(intent='next_transport', transport_type='bus',
                 route_keyword='Vijayawada', ...)
    """
    original = text
    text_lower = text.lower().strip()
    result = ParsedIntent(raw_text=original)

    # ── 1. Detect transport type ─────────────────────────────────────────────
    if re.search(r"\btrain\b", text_lower):
        result.transport_type = "train"
    elif re.search(r"\bbus\b", text_lower):
        result.transport_type = "bus"

    # ── 2. Extract city names ────────────────────────────────────────────────
    found_cities = [c for c in KNOWN_CITIES if re.search(rf"\b{c}\b", text_lower)]
    result.keywords = found_cities

    if found_cities:
        # Heuristic: first city = source if "from" precedes it; else destination
        result.dest_city = found_cities[-1].title()
        if len(found_cities) > 1:
            result.source_city = found_cities[0].title()

        # Build a route keyword: "City1 → City2" if both, else just dest
        if result.source_city and result.dest_city:
            result.route_keyword = result.dest_city
        else:
            result.route_keyword = result.dest_city

    # ── 3. Match intent patterns ─────────────────────────────────────────────
    best_intent = "unknown"
    best_score  = 0
    for pattern, intent in INTENT_PATTERNS:
        m = re.search(pattern, text_lower)
        if m:
            # Score by length of matched string (longer = more specific)
            score = len(m.group(0))
            if score > best_score:
                best_score  = score
                best_intent = intent

    result.intent     = best_intent
    result.confidence = min(1.0, best_score / 20.0)  # rough normalisation

    # ── 4. Fallback: if city found but no intent, assume next_transport ──────
    if result.intent == "unknown" and result.route_keyword:
        result.intent     = "next_transport"
        result.confidence = 0.4

    logger.debug("ParsedIntent: %s", result)
    return result


def build_response_prompt(parsed: ParsedIntent, db_rows: list) -> str:
    """
    Compose a human-readable response string from DB results.
    This is used for both the UI display and TTS output.
    """
    if not db_rows:
        if parsed.route_keyword:
            return (
                f"Sorry, no {parsed.transport_type or 'transport'} found "
                f"for route '{parsed.route_keyword}' at this time."
            )
        return "Sorry, I couldn't find any results. Please try a different query."

    intent = parsed.intent

    if intent in ("next_transport", "schedule_info", "route_info"):
        lines = [f"Found {len(db_rows)} option(s):\n"]
        for i, row in enumerate(db_rows, 1):
            dep   = str(row.get("departure_time", ""))[:5]
            arr   = str(row.get("arrival_time", ""))[:5]
            dur   = str(row.get("journey_duration", ""))
            seats = row.get("available_seats", "N/A")
            status= row.get("status", "")
            delay = row.get("delay_minutes", 0)
            status_str = ""
            if status == "delayed":
                status_str = f" ⚠️ Delayed by {delay} min"
            elif status == "cancelled":
                status_str = " ❌ Cancelled"
            else:
                status_str = " ✅ On time"
            lines.append(
                f"{i}. {row.get('type','').upper()} — {row.get('route','')}\n"
                f"   Departs: {dep} | Arrives: {arr} | Duration: {dur}\n"
                f"   Seats available: {seats} | {status_str}\n"
                f"   Operator: {row.get('operator','N/A')}"
            )
        return "\n".join(lines)

    if intent == "delay_status":
        delayed = [r for r in db_rows if r.get("status") in ("delayed", "cancelled") or r.get("delay_minutes", 0) > 0]
        if not delayed:
            return "Great news! All transport on this route is running on time. ✅"
        lines = [f"⚠️ {len(delayed)} service(s) have delays:\n"]
        for r in delayed:
            lines.append(
                f"  • {r.get('type','').upper()} {r.get('route','')} — "
                f"Delayed by {r.get('delay_minutes',0)} minutes "
                f"(Status: {r.get('status','')})"
            )
        return "\n".join(lines)

    if intent == "availability_check":
        lines = []
        for r in db_rows:
            seats = r.get("available_seats", 0)
            total = r.get("total_seats", 0)
            pct   = int((seats / total * 100)) if total else 0
            bar   = "🟢" if pct > 50 else ("🟡" if pct > 20 else "🔴")
            lines.append(
                f"{bar} {r.get('type','').upper()} {r.get('route','')} @ "
                f"{str(r.get('departure_time',''))[:5]} — "
                f"{seats}/{total} seats free ({pct}%)"
            )
        return "\n".join(lines) if lines else "No availability data found."

    if intent == "duration_query":
        lines = []
        for r in db_rows:
            dur = str(r.get("journey_duration", ""))
            lines.append(
                f"  {r.get('type','').upper()} {r.get('route','')} "
                f"takes {dur} (departs {str(r.get('departure_time',''))[:5]})"
            )
        return "Journey durations:\n" + "\n".join(lines)

    # Generic fallback
    return f"Found {len(db_rows)} result(s) for your query."
