"""
frontend/streamlit_app.py
Streamlit UI for the Voice-Based Transport Enquiry System.
"""

import os
import sys
import time
import base64
import datetime
import logging
import requests
import pandas as pd
import streamlit as st
from pathlib import Path

# ── Path setup ────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

logger = logging.getLogger(__name__)

API_BASE = os.getenv("API_BASE", "http://localhost:5000/api")

# ─────────────────────────────────────────────────────────────────────────────
# Page config  (must be first Streamlit call)
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="VoiceTransit — Transport Enquiry",
    page_icon="🚌",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# Custom CSS
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;700&display=swap');

  html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }

  .main-header {
    background: linear-gradient(135deg, #0f2027, #203a43, #2c5364);
    color: #ffffff;
    padding: 2rem 2.5rem;
    border-radius: 16px;
    margin-bottom: 1.5rem;
    font-family: 'Space Mono', monospace;
  }
  .main-header h1 { font-size: 2.2rem; margin: 0; letter-spacing: -0.5px; }
  .main-header p  { margin: 0.3rem 0 0; color: #a0c4d8; font-size: 1rem; }

  .query-box {
    background: #1a1a2e;
    border: 2px solid #16213e;
    border-radius: 12px;
    padding: 1.5rem;
    margin-bottom: 1rem;
    color: #eee;
  }

  .result-card {
    background: #0f3460;
    border-left: 5px solid #e94560;
    border-radius: 10px;
    padding: 1.2rem 1.5rem;
    margin: 0.8rem 0;
    color: #f0f0f0;
    font-size: 0.95rem;
    line-height: 1.6;
    white-space: pre-wrap;
  }

  .status-ontime   { color: #4caf50; font-weight: 700; }
  .status-delayed  { color: #ff9800; font-weight: 700; }
  .status-cancelled{ color: #f44336; font-weight: 700; }

  .metric-card {
    background: #16213e;
    border-radius: 10px;
    padding: 1rem;
    text-align: center;
    color: #eee;
  }
  .metric-card .val { font-size: 2rem; font-weight: 700; color: #e94560; font-family: 'Space Mono', monospace; }
  .metric-card .lbl { font-size: 0.85rem; color: #aaa; }

  .voice-btn {
    background: linear-gradient(135deg, #e94560, #c62a47);
    color: white;
    border: none;
    border-radius: 50%;
    width: 80px; height: 80px;
    font-size: 2rem;
    cursor: pointer;
    box-shadow: 0 4px 20px rgba(233,69,96,0.4);
    transition: transform 0.2s, box-shadow 0.2s;
  }
  .voice-btn:hover { transform: scale(1.1); box-shadow: 0 8px 30px rgba(233,69,96,0.6); }

  div[data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }

  .stTextInput input {
    background: #1a1a2e !important;
    color: #fff !important;
    border: 2px solid #e94560 !important;
    border-radius: 8px !important;
  }

  .sidebar .sidebar-content { background: #0f2027; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def api_post(endpoint: str, payload: dict) -> dict:
    try:
        r = requests.post(f"{API_BASE}/{endpoint}", json=payload, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("⚠️ Cannot connect to backend. Make sure the Flask server is running on port 5000.")
        return {}
    except Exception as exc:
        st.error(f"API error: {exc}")
        return {}


def api_get(endpoint: str, params: dict = None) -> list:
    try:
        r = requests.get(f"{API_BASE}/{endpoint}", params=params or {}, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("⚠️ Cannot connect to backend. Make sure the Flask server is running.")
        return []
    except Exception as exc:
        st.error(f"API error: {exc}")
        return []


def play_tts(text: str, language: str = "en"):
    """Request TTS MP3 from backend and auto-play it via HTML audio tag."""
    try:
        r = requests.post(
            f"{API_BASE}/tts",
            json={"text": text[:400], "language": language},
            timeout=10,
        )
        if r.status_code == 200:
            b64 = base64.b64encode(r.content).decode()
            audio_html = f"""
            <audio autoplay>
              <source src="data:audio/mpeg;base64,{b64}" type="audio/mpeg">
            </audio>
            """
            st.markdown(audio_html, unsafe_allow_html=True)
    except Exception as exc:
        logger.warning("TTS playback failed: %s", exc)


def status_badge(status: str) -> str:
    icons = {"on_time": "✅", "delayed": "⚠️", "cancelled": "❌"}
    return icons.get(status, "❓")


def render_transport_table(rows: list):
    if not rows:
        st.info("No results found.")
        return
    df = pd.DataFrame(rows)
    display_cols = [c for c in [
        "type", "route", "departure_time", "arrival_time",
        "journey_duration", "operator", "available_seats",
        "total_seats", "delay_minutes", "status"
    ] if c in df.columns]
    df_display = df[display_cols].copy()
    df_display.columns = [c.replace("_", " ").title() for c in display_cols]
    st.dataframe(df_display, use_container_width=True, hide_index=True)


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 🚌 VoiceTransit")
    st.markdown("---")

    page = st.radio(
        "Navigate",
        ["🎙️ Voice Query", "📋 Schedule", "⚠️ Delays", "📊 Analytics", "ℹ️ Help"],
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.markdown("**Language**")
    language = st.selectbox("", ["en", "hi", "te", "ta"], index=0,
                            format_func=lambda x: {"en": "🇬🇧 English", "hi": "🇮🇳 Hindi",
                                                    "te": "Telugu", "ta": "Tamil"}[x])

    st.markdown("---")
    st.markdown("**User ID** (demo)")
    user_id = st.number_input("", min_value=1, max_value=8, value=1, label_visibility="collapsed")

    st.markdown("---")
    if st.button("🎲 Simulate Delay"):
        try:
            r = requests.post(f"{API_BASE}/transport/simulate_delay", timeout=5)
            if r.status_code == 200:
                data = r.json()
                st.success(f"Delay simulated: +{data.get('delay_added',0)} min on transport #{data.get('updated',{}).get('transport_id','?')}")
        except Exception:
            st.warning("Backend not reachable.")

    st.markdown("---")
    st.caption(f"⏰ {datetime.datetime.now().strftime('%d %b %Y  %H:%M')}")


# ─────────────────────────────────────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
  <h1>🚌 VoiceTransit</h1>
  <p>Voice-Based Transport Enquiry System · Andhra Pradesh & Telangana</p>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page: Voice Query
# ─────────────────────────────────────────────────────────────────────────────
if "🎙️ Voice Query" in page:
    st.subheader("Ask Your Transport Query")
    col_a, col_b = st.columns([2, 1])

    with col_a:
        st.markdown("#### ⌨️ Text Input")
        query_text = st.text_input(
            "Type your query:",
            placeholder="e.g. Next bus to Vijayawada, Train to Chennai schedule",
            label_visibility="visible",
        )
        ask_btn = st.button("🔍 Ask", type="primary", use_container_width=True)

    with col_b:
        st.markdown("#### 🎙️ Voice Input")
        st.markdown("""
        <div style="text-align:center; padding: 1rem;">
          <p style="color:#aaa; font-size:0.85rem;">Use microphone button in<br>the widget below, or<br>upload a WAV file.</p>
        </div>
        """, unsafe_allow_html=True)
        audio_file = st.file_uploader("Upload WAV audio", type=["wav", "webm", "ogg"],
                                       label_visibility="collapsed")
        audio_btn  = st.button("🎤 Transcribe Audio", use_container_width=True)

    st.markdown("---")

    # ── Quick example queries ─────────────────────────────────────────────────
    st.markdown("**Quick queries:**")
    example_queries = [
        "Next bus to Vijayawada",
        "Train to Chennai schedule",
        "Is the Mumbai train delayed?",
        "Seats available Hyderabad Warangal bus",
        "How long is the Bangalore train journey?",
        "Show delayed transport",
    ]
    cols = st.columns(3)
    for i, eq in enumerate(example_queries):
        if cols[i % 3].button(eq, key=f"eq_{i}"):
            query_text = eq
            ask_btn = True

    # ── Process text query ────────────────────────────────────────────────────
    if ask_btn and query_text:
        with st.spinner("Processing your query…"):
            result = api_post("query/text", {"text": query_text, "user_id": user_id})

        if result:
            intent   = result.get("intent", "unknown")
            response = result.get("response", "")
            rows     = result.get("rows", [])
            parsed   = result.get("parsed", {})

            # Intent badge
            intent_colors = {
                "next_transport": "#e94560", "schedule_info": "#2196f3",
                "availability_check": "#4caf50", "delay_status": "#ff9800",
                "route_info": "#9c27b0", "duration_query": "#00bcd4",
            }
            color = intent_colors.get(intent, "#666")
            st.markdown(
                f'<span style="background:{color};color:white;padding:3px 10px;border-radius:12px;font-size:0.8rem;">'
                f'Intent: {intent.replace("_"," ").title()}</span>',
                unsafe_allow_html=True,
            )
            if parsed.get("route_keyword"):
                st.caption(f"Route detected: **{parsed['route_keyword']}** | "
                           f"Type: **{parsed.get('transport_type','any').upper() or 'Any'}** | "
                           f"Confidence: **{parsed.get('confidence',0):.0%}**")

            # Response text
            st.markdown(f'<div class="result-card">{response}</div>', unsafe_allow_html=True)

            # TTS playback
            if response and len(response) < 500:
                tts_text = response.split("\n")[0]  # read first line aloud
                play_tts(tts_text, language)

            # Table
            if rows:
                st.markdown("#### 📊 Results")
                render_transport_table(rows)

    # ── Process audio query ───────────────────────────────────────────────────
    if audio_btn and audio_file:
        with st.spinner("Transcribing audio…"):
            files   = {"audio": (audio_file.name, audio_file.read(), audio_file.type)}
            data    = {"user_id": user_id}
            try:
                r = requests.post(f"{API_BASE}/query/voice", files=files, data=data, timeout=15)
                result = r.json()
            except Exception as exc:
                result = {}
                st.error(f"Audio processing failed: {exc}")

        if result and not result.get("error"):
            st.success(f"🎤 Transcribed: *{result.get('transcription', '')}*")
            response = result.get("response", "")
            rows     = result.get("rows", [])
            st.markdown(f'<div class="result-card">{response}</div>', unsafe_allow_html=True)
            play_tts(response[:400], language)
            if rows:
                render_transport_table(rows)
        elif result.get("error"):
            st.error(f"Error: {result['error']}")


# ─────────────────────────────────────────────────────────────────────────────
# Page: Schedule
# ─────────────────────────────────────────────────────────────────────────────
elif "📋 Schedule" in page:
    st.subheader("Transport Schedule")

    col1, col2, col3 = st.columns(3)
    with col1:
        route_kw = st.text_input("Route / City", placeholder="e.g. Vijayawada")
    with col2:
        t_type = st.selectbox("Type", ["", "bus", "train"],
                              format_func=lambda x: {"": "All", "bus": "Bus", "train": "Train"}[x])
    with col3:
        search_btn = st.button("🔍 Search Schedule", type="primary", use_container_width=True)

    if search_btn or route_kw:
        rows = api_get("transport/schedule", {"route": route_kw})
        if t_type:
            rows = [r for r in rows if r.get("type") == t_type]

        st.markdown(f"**{len(rows)} service(s) found**")
        if rows:
            # Show as enhanced table
            df = pd.DataFrame(rows)
            if "status" in df.columns:
                df["status"] = df["status"].apply(
                    lambda s: f"{status_badge(s)} {s.replace('_',' ').title()}"
                )
            render_transport_table(rows)
        else:
            st.info("No services found. Try a different route keyword.")

    # Next departures
    st.markdown("---")
    st.markdown("#### ⏱️ Next Departures Right Now")
    now_rows = api_get("transport/next", {"route": "", "type": ""})
    if now_rows:
        render_transport_table(now_rows[:8])


# ─────────────────────────────────────────────────────────────────────────────
# Page: Delays
# ─────────────────────────────────────────────────────────────────────────────
elif "⚠️ Delays" in page:
    st.subheader("Live Delay Status")

    if st.button("🔄 Refresh", type="secondary"):
        st.rerun()

    rows = api_get("transport/delayed")
    if not rows:
        st.success("✅ All services are running on time!")
    else:
        st.warning(f"⚠️ {len(rows)} service(s) have delays or cancellations.")
        for r in rows:
            status = r.get("status", "")
            icon   = status_badge(status)
            delay  = r.get("delay_minutes", 0)
            dep    = str(r.get("departure_time", ""))[:5]
            actual = str(r.get("actual_departure", dep))[:5]
            st.markdown(f"""
            <div class="result-card">
              {icon} <strong>{r.get('type','').upper()}</strong> — {r.get('route','')}
              <br>Scheduled: {dep} → Actual: {actual}
              <br>Delay: <strong style="color:#ff9800">{delay} minutes</strong>
              &nbsp;&nbsp;Status: <strong>{status.replace('_',' ').title()}</strong>
            </div>
            """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page: Analytics
# ─────────────────────────────────────────────────────────────────────────────
elif "📊 Analytics" in page:
    st.subheader("Analytics Dashboard")

    tab1, tab2, tab3, tab4 = st.tabs(["Transport Usage", "Popular Routes", "Daily Queries", "Query Types"])

    with tab1:
        rows = api_get("analytics/transport")
        if rows:
            df = pd.DataFrame(rows)
            st.markdown("#### Occupancy & Query Frequency")
            if "occupancy_pct" in df.columns and "route" in df.columns:
                top = df.sort_values("occupancy_pct", ascending=False).head(10)
                st.bar_chart(top.set_index("route")["occupancy_pct"])
            render_transport_table(rows)

    with tab2:
        rows = api_get("analytics/routes")
        if rows:
            df = pd.DataFrame(rows)
            st.markdown("#### Most Queried Routes")
            if "query_count" in df.columns and "route" in df.columns:
                st.bar_chart(df.set_index("route")["query_count"])
            st.dataframe(df, use_container_width=True, hide_index=True)

    with tab3:
        rows = api_get("analytics/daily")
        if rows:
            df = pd.DataFrame(rows)
            st.markdown("#### Daily Query Summary")
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No query history yet.")

    with tab4:
        rows = api_get("analytics/types")
        if rows:
            df = pd.DataFrame(rows)
            st.markdown("#### Queries by Transport Type")
            if "query_count" in df.columns and "type" in df.columns:
                st.bar_chart(df.set_index("type")["query_count"])
            st.dataframe(df, use_container_width=True, hide_index=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page: Help
# ─────────────────────────────────────────────────────────────────────────────
elif "ℹ️ Help" in page:
    st.subheader("How to Use VoiceTransit")

    st.markdown("""
    ### 🎙️ Voice Commands
    Speak naturally! Here are some example queries:

    | Query | What it does |
    |-------|-------------|
    | *Next bus to Vijayawada* | Shows upcoming buses to Vijayawada |
    | *Train schedule Hyderabad Chennai* | Full train schedule for the route |
    | *Is the Mumbai train delayed?* | Shows delay/status info |
    | *How many seats on Warangal bus?* | Seat availability |
    | *How long is the Bangalore train?* | Journey duration |
    | *Show my transport history* | Your past queries |

    ### 📱 Features
    - **🎤 Voice Input**: Upload a WAV recording or use microphone (if hardware available)
    - **⌨️ Text Input**: Type any natural language query
    - **🔊 Voice Output**: Responses are read aloud automatically
    - **📊 Analytics**: View usage statistics and popular routes
    - **⚠️ Real-time Delays**: Simulated live delay tracking

    ### 🛠️ Technical Setup
    1. Install MySQL and run `database/schema.sql`
    2. Configure `DB_PASSWORD` environment variable
    3. Start backend: `python backend/app.py`
    4. Launch frontend: `streamlit run frontend/streamlit_app.py`

    ### ♿ Accessibility
    - All responses are spoken aloud via TTS
    - High-contrast UI for visual impairments
    - Keyboard-navigable interface
    - Screen reader compatible labels
    """)

    st.markdown("---")
    st.markdown("**API Health Check**")
    if st.button("🔍 Check Backend Status"):
        try:
            r = requests.get(f"{API_BASE}/health", timeout=3)
            if r.status_code == 200:
                st.success(f"✅ Backend is running! Server time: {r.json().get('time')}")
            else:
                st.error(f"Backend returned status {r.status_code}")
        except Exception:
            st.error("❌ Backend is not reachable. Run `python backend/app.py` first.")
