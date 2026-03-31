# 🚌 Voice-Based Transport Enquiry System

A complete voice-enabled transport enquiry system for bus and train schedules in Andhra Pradesh & Telangana, built with Python, Flask, Streamlit, and MySQL.

---

## 📁 Project Structure

```
voice_transport/
├── backend/
│   └── app.py               # Flask REST API
├── database/
│   ├── db.py                # MySQL connection pool + query helpers
│   └── schema.sql           # Tables, sample data, views, stored procedures
├── frontend/
│   └── streamlit_app.py     # Streamlit UI
├── ml/
│   └── intent_recognizer.py # NLP intent parsing
├── utils/
│   └── voice.py             # STT (SpeechRecognition) + TTS (gTTS/pyttsx3)
├── .env.example             # Environment variable template
├── requirements.txt
└── README.md
```

---

## 🛠️ Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Python | 3.10+ | |
| MySQL | 8.0+ | Community Edition is fine |
| pip | latest | |
| PortAudio | any | Required for microphone input (see below) |

---

## ⚙️ Step 1 — Install Dependencies

### Create a virtual environment (recommended)
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### Install Python packages
```bash
pip install -r requirements.txt
```

### PortAudio (needed for microphone / PyAudio)
```bash
# Ubuntu / Debian
sudo apt-get install portaudio19-dev python3-pyaudio

# macOS
brew install portaudio

# Windows — install the pre-built wheel
pip install pipwin
pipwin install pyaudio
```

> **Note:** If you don't need microphone input (using file upload or text only), you can skip PyAudio.

---

## 🗄️ Step 2 — Set Up MySQL

### 2a. Start MySQL and create the database
```bash
mysql -u root -p
```

```sql
-- inside MySQL shell
SOURCE /path/to/voice_transport/database/schema.sql;
-- or
\. /path/to/voice_transport/database/schema.sql
```

This will:
- Create `transport_db`
- Create tables: `users`, `transport`, `queries`
- Insert sample data (8 users, 18 transport routes, 12 queries)
- Create views: `daily_query_summary`, `transport_usage_analytics`, `frequently_queried_routes`
- Create stored procedures: `log_user_query`, `get_next_transport`

### 2b. Configure environment variables
```bash
cp .env.example .env
# Edit .env and set your MySQL password
```

Or set them directly in your shell:
```bash
export DB_HOST=localhost
export DB_PORT=3306
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=transport_db
```

---

## 🚀 Step 3 — Run the Backend (Flask API)

```bash
cd voice_transport
python backend/app.py
```

You should see:
```
INFO  database.db  MySQL connection pool created.
 * Running on http://0.0.0.0:5000
```

### Verify the API is running:
```bash
curl http://localhost:5000/api/health
# → {"status":"ok","time":"2024-..."}
```

### Test a text query:
```bash
curl -X POST http://localhost:5000/api/query/text \
  -H "Content-Type: application/json" \
  -d '{"text": "next bus to Vijayawada", "user_id": 1}'
```

---

## 🖥️ Step 4 — Launch the Frontend (Streamlit)

In a **new terminal** (with the virtual env activated):

```bash
cd voice_transport
streamlit run frontend/streamlit_app.py
```

The app will open at **http://localhost:8501**

---

## 🎙️ Step 5 — Test Voice Commands

### Method A: Text Input (always works)
1. Open http://localhost:8501
2. Type a query in the text box
3. Click **Ask**

### Method B: Audio File Upload
1. Record a WAV file (e.g., using Audacity or your phone)
2. Upload it via the "Upload WAV audio" widget
3. Click **Transcribe Audio**

### Method C: Microphone (requires PyAudio + mic hardware)
The STT module can be called programmatically:
```python
from utils.voice import get_stt
stt = get_stt("en-IN")
success, text = stt.from_microphone()
print(text)
```

### Example queries to try:
```
"Next bus to Vijayawada"
"Train schedule from Hyderabad to Chennai"
"Are there any delayed trains?"
"How many seats available on the Warangal bus?"
"How long is the journey to Bangalore?"
"Show transport analytics"
```

---

## 🌐 API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/query/text` | POST | Process text query |
| `/api/query/voice` | POST | Process audio upload |
| `/api/tts` | POST | Text-to-speech MP3 |
| `/api/transport/next` | GET | Next departures |
| `/api/transport/schedule` | GET | Full schedule by route |
| `/api/transport/delayed` | GET | Delayed/cancelled services |
| `/api/analytics/types` | GET | Most queried types |
| `/api/analytics/routes` | GET | Popular routes |
| `/api/analytics/transport` | GET | Transport usage analytics |
| `/api/analytics/daily` | GET | Daily query summary |
| `/api/user/{id}/history` | GET | User query history |
| `/api/transport/simulate_delay` | POST | Simulate random delay |

---

## 🗄️ Database Views & Procedures

### Views
```sql
-- Daily query summary
SELECT * FROM daily_query_summary;

-- Transport usage analytics (occupancy, query count)
SELECT * FROM transport_usage_analytics;

-- Most frequently queried routes
SELECT * FROM frequently_queried_routes;
```

### Stored Procedures
```sql
-- Log a user query
CALL log_user_query(1, 1, 'next bus Vijayawada', 'next_transport', 'Found 3 buses', @qid);
SELECT @qid;

-- Get next transport
CALL get_next_transport('Vijayawada', 'bus', '09:00:00');
```

### Analytical Queries
```sql
-- Most queried transport type
SELECT t.type, COUNT(q.query_id) AS query_count
FROM queries q JOIN transport t ON q.transport_id = t.transport_id
GROUP BY t.type ORDER BY query_count DESC;

-- Users with multiple queries in a day
SELECT u.name, DATE(q.query_time) AS day, COUNT(*) AS queries
FROM queries q JOIN users u ON q.user_id = u.user_id
GROUP BY u.user_id, DATE(q.query_time)
HAVING queries > 1;

-- User transport history
SELECT u.name, t.type, t.route, t.departure_time, q.query_time
FROM queries q
JOIN users u ON q.user_id = u.user_id
JOIN transport t ON q.transport_id = t.transport_id
ORDER BY q.query_time DESC;
```

---

## 🚀 Production Deployment

### Streamlit Cloud
1. Push code to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Set secrets in Streamlit Cloud dashboard (DB credentials, API_BASE)
4. Deploy `frontend/streamlit_app.py`

### Render (Flask backend)
1. Create a `render.yaml` or use the Render dashboard
2. Set `gunicorn backend.app:app` as the start command
3. Add environment variables

### Docker (optional)
```bash
# Build
docker build -t voice-transport .

# Run
docker run -p 5000:5000 -p 8501:8501 \
  -e DB_HOST=host.docker.internal \
  -e DB_PASSWORD=yourpass \
  voice-transport
```

---

## ♿ Accessibility Features

- All responses are read aloud via gTTS (no hardware needed)
- High-contrast dark UI
- Keyboard-navigable Streamlit interface
- Text input fallback when microphone is unavailable
- ARIA labels on interactive elements

---

## 🔧 Troubleshooting

| Problem | Solution |
|---------|----------|
| `mysql.connector.errors.InterfaceError` | Check DB credentials in `.env` |
| `No module named 'pyaudio'` | See PortAudio install above; mic not required |
| `gTTS` TTS not playing | Check internet connection; fallback to pyttsx3 |
| Streamlit can't reach backend | Ensure Flask is running on port 5000 |
| `speech_recognition` errors | Use file upload or text input instead |

