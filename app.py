"""
backend/app.py
Flask REST API for the Voice-Based Transport Enquiry System.
"""

import io
import os
import sys
import logging
import datetime
from pathlib import Path

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS

# Allow imports from project root
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from database.db import (
    get_next_transport,
    get_transport_by_route,
    get_delayed_transport,
    get_user_history,
    log_query,
    get_most_queried_types,
    get_transport_analytics,
    get_frequently_queried_routes,
    get_daily_summary,
    get_or_create_guest_user,
)
from ml.intent_recognizer import parse_intent, build_response_prompt
from utils.voice import get_stt, get_tts

# ── App setup ─────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

DEFAULT_USER_ID = 1  # guest user


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _timedelta_to_str(td) -> str:
    """Convert timedelta / datetime.timedelta to HH:MM string."""
    if td is None:
        return ""
    total_seconds = int(td.total_seconds()) if hasattr(td, "total_seconds") else int(td)
    h, rem = divmod(abs(total_seconds), 3600)
    m, _   = divmod(rem, 60)
    return f"{h:02d}:{m:02d}"


def _serialize_row(row: dict) -> dict:
    """Make a DB row JSON-serializable (handle timedelta / datetime)."""
    clean = {}
    for k, v in row.items():
        if isinstance(v, datetime.timedelta):
            clean[k] = _timedelta_to_str(v)
        elif isinstance(v, (datetime.time, datetime.datetime)):
            clean[k] = str(v)
        elif isinstance(v, datetime.date):
            clean[k] = v.isoformat()
        else:
            clean[k] = v
    return clean


def _process_text_query(text: str, user_id: int = DEFAULT_USER_ID) -> dict:
    """Core pipeline: text → intent → DB → response."""
    parsed = parse_intent(text)

    rows         = []
    transport_id = None
    current_time = datetime.datetime.now().strftime("%H:%M:%S")

    intent = parsed.intent

    if intent in ("next_transport",):
        rows = get_next_transport(
            parsed.route_keyword,
            parsed.transport_type,
            current_time,
        )
    elif intent in ("schedule_info", "route_info", "duration_query", "availability_check"):
        rows = get_transport_by_route(parsed.route_keyword) if parsed.route_keyword else []
    elif intent == "delay_status":
        rows = get_delayed_transport()
        if parsed.route_keyword:
            rows = [r for r in rows if parsed.route_keyword.lower() in r.get("route", "").lower()]
    elif intent == "user_history":
        rows = get_user_history(user_id)
    elif intent == "analytics":
        rows = get_transport_analytics()
    elif intent == "greeting":
        response_text = (
            "Hello! I'm your Transport Assistant. "
            "You can ask me about bus/train schedules, seat availability, delays, or route details. "
            "Try: 'Next bus to Vijayawada' or 'Train schedule for Hyderabad to Chennai'."
        )
        return {"intent": intent, "response": response_text, "rows": [], "parsed": vars(parsed)}
    elif intent == "help":
        response_text = (
            "I can help you with:\n"
            "• Next available bus or train\n"
            "• Transport schedules and timings\n"
            "• Seat availability\n"
            "• Delay and status information\n"
            "• Journey duration\n"
            "• Your query history\n\n"
            "Example queries:\n"
            "  'Next bus to Vijayawada'\n"
            "  'Train to Chennai schedule'\n"
            "  'Is the Mumbai train delayed?'\n"
            "  'How many seats on Warangal bus?'"
        )
        return {"intent": intent, "response": response_text, "rows": [], "parsed": vars(parsed)}

    # Serialise DB rows
    clean_rows = [_serialize_row(r) for r in rows]

    # Build response text
    response_text = build_response_prompt(parsed, rows)

    # Log the query
    if rows and clean_rows:
        transport_id = clean_rows[0].get("transport_id")
    try:
        log_query(user_id, transport_id, text, intent, response_text)
    except Exception as exc:
        logger.warning("Could not log query: %s", exc)

    return {
        "intent":   intent,
        "response": response_text,
        "rows":     clean_rows,
        "parsed":   {
            "transport_type": parsed.transport_type,
            "route_keyword":  parsed.route_keyword,
            "dest_city":      parsed.dest_city,
            "confidence":     parsed.confidence,
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "time": datetime.datetime.now().isoformat()})


@app.route("/api/query/text", methods=["POST"])
def text_query():
    """Process a text query."""
    body    = request.get_json(force=True)
    text    = (body.get("text") or "").strip()
    user_id = int(body.get("user_id", DEFAULT_USER_ID))

    if not text:
        return jsonify({"error": "text field is required"}), 400

    result = _process_text_query(text, user_id)
    return jsonify(result)


@app.route("/api/query/voice", methods=["POST"])
def voice_query():
    """
    Process audio file upload (WAV/WebM) → STT → same pipeline as text_query.
    Expects multipart/form-data with field 'audio'.
    """
    if "audio" not in request.files:
        return jsonify({"error": "No audio file uploaded"}), 400

    audio_file = request.files["audio"]
    audio_bytes = audio_file.read()
    user_id = int(request.form.get("user_id", DEFAULT_USER_ID))

    stt = get_stt()
    success, transcription = stt.from_audio_bytes(audio_bytes)

    if not success:
        return jsonify({"error": transcription, "transcription": ""}), 422

    result = _process_text_query(transcription, user_id)
    result["transcription"] = transcription
    return jsonify(result)


@app.route("/api/tts", methods=["POST"])
def text_to_speech():
    """Convert text to MP3 and stream it back."""
    body     = request.get_json(force=True)
    text     = (body.get("text") or "").strip()
    language = body.get("language", "en")

    if not text:
        return jsonify({"error": "text is required"}), 400

    tts      = get_tts(language)
    mp3_data = tts.to_mp3_bytes(text)

    if mp3_data is None:
        return jsonify({"error": "TTS unavailable"}), 503

    return send_file(
        io.BytesIO(mp3_data),
        mimetype="audio/mpeg",
        as_attachment=False,
        download_name="response.mp3",
    )


@app.route("/api/transport/next", methods=["GET"])
def api_next_transport():
    route = request.args.get("route", "")
    ttype = request.args.get("type",  "")
    time  = request.args.get("time",  datetime.datetime.now().strftime("%H:%M:%S"))
    rows  = get_next_transport(route, ttype, time)
    return jsonify([_serialize_row(r) for r in rows])


@app.route("/api/transport/schedule", methods=["GET"])
def api_schedule():
    route = request.args.get("route", "")
    rows  = get_transport_by_route(route)
    return jsonify([_serialize_row(r) for r in rows])


@app.route("/api/transport/delayed", methods=["GET"])
def api_delayed():
    rows = get_delayed_transport()
    return jsonify([_serialize_row(r) for r in rows])


@app.route("/api/analytics/types", methods=["GET"])
def api_types():
    return jsonify(get_most_queried_types())


@app.route("/api/analytics/routes", methods=["GET"])
def api_routes():
    return jsonify(get_frequently_queried_routes())


@app.route("/api/analytics/transport", methods=["GET"])
def api_transport_analytics():
    rows = get_transport_analytics()
    return jsonify([_serialize_row(r) for r in rows])


@app.route("/api/analytics/daily", methods=["GET"])
def api_daily():
    rows = get_daily_summary()
    return jsonify([_serialize_row(r) for r in rows])


@app.route("/api/user/<int:user_id>/history", methods=["GET"])
def api_user_history(user_id: int):
    rows = get_user_history(user_id)
    return jsonify([_serialize_row(r) for r in rows])


@app.route("/api/transport/simulate_delay", methods=["POST"])
def simulate_delay():
    """Randomly update delays for demo purposes."""
    import random
    from database.db import execute_query
    transport_ids = [r["transport_id"] for r in execute_query("SELECT transport_id FROM transport")]
    if not transport_ids:
        return jsonify({"message": "No transport found"}), 404

    tid   = random.choice(transport_ids)
    delay = random.randint(5, 45)
    execute_query(
        "UPDATE transport SET delay_minutes = %s, status = 'delayed' WHERE transport_id = %s",
        (delay, tid), fetch=False, commit=True,
    )
    row = execute_query("SELECT * FROM transport WHERE transport_id = %s", (tid,))
    return jsonify({"updated": _serialize_row(row[0]) if row else {}, "delay_added": delay})


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
