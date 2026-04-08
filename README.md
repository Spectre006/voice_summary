# Work Order Audio Summarizer

A Flask web application that fetches work orders from a local SQLite database, displays them in a table, and reads them aloud using an AI-generated summary in the technician's chosen language.

---

## Features

- Fetch work orders one at a time from a local SQLite database
- Display 8 key fields in a clean responsive table
- AI-generated natural language summary via Claude API
- Multilingual voice playback — English, French, Hindi, Arabic, Mandarin
- Female voice preference with smart device voice matching
- Voice warning banner if the selected language TTS voice is not installed
- Priority colour-coded badges (P1–P5)
- Apple Core Data timestamp conversion (seconds since 2001-01-01)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        USER'S BROWSER                               │
│                                                                     │
│   [ Fetch Work Order ]  [ 🇬🇧 English ▼ ]  [ 🎤 Red mic ]           │
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Work Order Table (8 fields)                                │   │
│   │  WO Number · Site · Asset · Location · Priority             │   │
│   │  Scheduled Start · Scheduled Finish · Description           │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│   JavaScript (Vanilla)                                              │
│   ├── fetchWorkOrder()      → GET  /api/workorder?offset=N         │
│   ├── speakInLanguage()     → POST /api/summarize                  │
│   ├── pickVoiceForLang()    → Web Speech API voice selector        │
│   └── Web Speech API        → Device TTS engine (speaks aloud)     │
└────────────────────┬──────────────────────────┬────────────────────┘
                     │ HTTP                      │ HTTP
                     ▼                           ▼
┌────────────────────────────────────────────────────────────────────┐
│                     FLASK BACKEND  (app.py)                        │
│                         Port 5050                                  │
│                                                                     │
│   GET  /api/workorder                                              │
│   ├── Queries SQLite → ZWORKORDER table                            │
│   ├── Converts Apple Core Data timestamps                          │
│   └── Returns JSON (8 fields)                                      │
│                                                                     │
│   POST /api/summarize                                              │
│   ├── Receives work order JSON + language code                     │
│   ├── Builds language-specific prompt                              │
│   ├── Calls OpenAI API (gpt-4o-mini)                  │
│   └── Returns { summary: "<natural language text>" }              │
└────────────────────┬──────────────────────────┬────────────────────┘
                     │                           │
                     ▼                           ▼
┌───────────────────────────┐   ┌───────────────────────────────────┐
│   SQLite Database         │   │   OpenAI API               │
│   db_archive.sqlite       │   │   gpt-4o-mini                │
│                           │   │                                   │
│   Table: ZWORKORDER       │   │   Input:  Work order fields       │
│   ├── ZWORKORDERNUM       │   │           + language instruction  │
│   ├── ZSITEID             │   │                                   │
│   ├── ZASSETNUMBER        │   │   Output: Conversational summary  │
│   ├── ZLOCATIONDESCRIPTION│   │           in chosen language      │
│   ├── ZPRIORITY           │   │                                   │
│   ├── ZSCHEDULEDSTARTDATE │   │   Retry: up to 4× with            │
│   ├── ZSCHEDULEDENDDATE   │   │   exponential backoff             │
│   └── ZWODESCRIPTION      │   └───────────────────────────────────┘
└───────────────────────────┘
```

---

## Data Flow

### 1 — Fetch Work Order
```
Browser                      Flask                        SQLite
   │                            │                            │
   │── GET /api/workorder ──────►│                            │
   │      ?offset=N             │── SELECT ... LIMIT 1 ─────►│
   │                            │      OFFSET N              │
   │                            │◄── Row data ───────────────│
   │                            │  convert_timestamp()       │
   │◄── JSON (8 fields) ────────│                            │
   │  Render table              │                            │
```

### 2 — Speak in Language
```
Browser                      Flask                     Claude API
   │                            │                            │
   │  User picks language        │                            │
   │  (e.g. Arabic)             │                            │
   │                            │                            │
   │── POST /api/summarize ─────►│                            │
   │   { ...workOrder,          │  Build Arabic prompt       │
   │     language: "ar" }       │── stream(prompt) ─────────►│
   │                            │                            │
   │                            │◄── Summary in Arabic ──────│
   │◄── { summary: "..." } ─────│                            │
   │                            │                            │
   │  Web Speech API                                         │
   │  pickVoiceForLang("ar")                                 │
   │  → finds "Maged" or                                     │
   │    "Google العربية"                                     │
   │  → SpeechSynthesis.speak()                              │
   │  🔊 Spoken aloud                                        │
```

---

## Project Structure

```
voice_summary/
├── app.py                  # Flask app — all backend + embedded HTML/CSS/JS
├── db_archive.sqlite       # SQLite database (Apple Core Data format)
├── requirements.txt        # Python dependencies
├── .claude/
│   └── launch.json         # Dev server configuration
└── README.md               # This file
```

---

## API Reference

### `GET /api/workorder`

Fetches one work order at a time using an offset cursor.

**Query Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `offset`  | int  | `0`     | Row offset (increments on each fetch) |

**Response `200 OK`**

```json
{
  "wo_num": "WO2937",
  "site_id": "PER",
  "asset": "AHU-0001",
  "location": "12th Floor Room 12 Guest room",
  "priority": 5,
  "scheduled_start": "2026-03-16 00:01",
  "scheduled_finish": "2026-03-28 00:01",
  "description": "Monthly Maint of AHU"
}
```

**Response `404`**
```json
{ "error": "No more work orders available." }
```

---

### `POST /api/summarize`

Generates an AI spoken summary of a work order in the chosen language.

**Request Body**

```json
{
  "wo_num": "WO2937",
  "site_id": "PER",
  "asset": "AHU-0001",
  "location": "12th Floor Room 12",
  "priority": 5,
  "scheduled_start": "2026-03-16 00:01",
  "scheduled_finish": "2026-03-28 00:01",
  "description": "Monthly Maint of AHU",
  "language": "ar",
  "language_label": "Arabic"
}
```

**Response `200 OK`**

```json
{
  "summary": "لديك أمر عمل WO2937 في الطابق الثاني عشر، الغرفة 12. المهمة هي الصيانة الشهرية لوحدة معالجة الهواء AHU-0001، وهي مجدولة من 16 مارس حتى 28 مارس."
}
```

**Response `400`**
```json
{ "error": "No data provided." }
```

**Response `500`**
```json
{ "error": "Invalid Anthropic API key. Set ANTHROPIC_API_KEY." }
```

---

## Supported Languages

| Code | Language | Claude Script | TTS Lang Code | Preferred Voice (iOS) | Preferred Voice (Android) |
|------|----------|---------------|---------------|-----------------------|---------------------------|
| `en` | English  | English       | `en-US`       | Samantha              | Google US English         |
| `fr` | French   | French        | `fr-FR`       | Amélie                | Google français           |
| `hi` | Hindi    | Devanagari    | `hi-IN`       | Lekha                 | Google हिन्दी             |
| `ar` | Arabic   | Arabic (RTL)  | `ar-SA`       | Maged                 | Google العربية            |
| `zh` | Mandarin | Simplified Chinese | `zh-CN`  | Ting-Ting             | Google 普通话（中国大陆）  |

### Voice Selection Logic

The app uses a three-tier fallback strategy for every language:

```
1. Exact name match    →  Try each name in the voiceNames preference list
2. Language prefix     →  Any installed voice whose lang starts with e.g. "ar", "zh"
3. No voice found      →  Show yellow warning banner with install instructions
```

### Translation Rules (applied by Claude)

- Work order number, site ID and asset name are **never translated** (kept as-is)
- All descriptive content (location, description) is **fully translated**
- Arabic uses Modern Standard Arabic (الفصحى) in Arabic script
- Mandarin uses Simplified Chinese (简体中文) as spoken in Mainland China

---

## Database

The app reads from an Apple Core Data SQLite database (`db_archive.sqlite`).

**Timestamp conversion:**
Apple Core Data stores timestamps as seconds elapsed since `2001-01-01 00:00:00 UTC` (not the Unix epoch of 1970). The `convert_timestamp()` function handles this conversion:

```python
CORE_DATA_EPOCH = datetime.datetime(2001, 1, 1)
dt = CORE_DATA_EPOCH + datetime.timedelta(seconds=float(ts))
```

**Table queried:** `ZWORKORDER`

| DB Column              | API Field          | Type      |
|------------------------|--------------------|-----------|
| `ZWORKORDERNUM`        | `wo_num`           | VARCHAR   |
| `ZSITEID`              | `site_id`          | VARCHAR   |
| `ZASSETNUMBER`         | `asset`            | VARCHAR   |
| `ZLOCATIONDESCRIPTION` | `location`         | VARCHAR   |
| `ZPRIORITY`            | `priority`         | INTEGER   |
| `ZSCHEDULEDSTARTDATE`  | `scheduled_start`  | TIMESTAMP |
| `ZSCHEDULEDENDDATE`    | `scheduled_finish` | TIMESTAMP |
| `ZWODESCRIPTION`       | `description`      | VARCHAR   |

---

## AI Model

| Property       | Value                    |
|----------------|--------------------------|
| Provider       | OpenAI                   |
| Model          | `gpt-4o-mini`            |
| SDK            | `openai` (v2.30+)        |
| Task           | Summarise + translate    |
| Retries        | Up to 4× with backoff    |

The prompt instructs GPT-4o-mini to act as a **field operations assistant** briefing a technician — conversational, concise, no bullet points or markdown.

---

## Setup & Run

### Prerequisites

- Python 3.9+
- A OpenAI API key → [platform.openai.com/api-keys](https://platform.openai.com/api-keys)

### Install

```bash
pip install -r requirements.txt
```

### Configure

```bash
export OPENAI_API_KEY=sk-...
```

### Run

```bash
python3 app.py
```

Open [http://localhost:5050](http://localhost:5050)

---

## Dependencies

| Package           | Version   | Purpose                              |
|-------------------|-----------|--------------------------------------|
| `flask`            | 3.1.3     | Web framework                         |
| `openai`           | 2.30.0    | OpenAI API client                     |
| `httpx`            | 0.28.1    | HTTP client (openai dep)        |
| `httpcore`         | 1.0.9     | HTTP core (httpx dep)                 |
| `h11`              | 0.16.0    | HTTP/1.1 protocol (httpcore dep)      |
| `anyio`            | 4.12.1    | Async I/O (openai dep)          |
| `pydantic`         | 2.12.5    | Data validation (openai dep)    |
| `pydantic-core`    | 2.41.5    | Pydantic core                         |
| `werkzeug`         | 3.1.8     | WSGI utilities (Flask dep)            |
| `click`            | 8.1.8     | CLI (Flask dep)                       |
| `itsdangerous`     | 2.2.0     | Data signing (Flask dep)              |
| `markupsafe`       | 3.0.3     | HTML escaping (Flask dep)             |
| `certifi`          | 2026.2.25 | TLS certificates                      |
| `idna`             | 3.11      | Internationalized domain names        |
| `sniffio`          | 1.3.1     | Async library detection               |
| `typing-extensions`| 4.15.0    | Type hints backport                   |

---

## Mobile Considerations

The app runs in any mobile browser (iOS Safari, Android Chrome) without changes.

| Platform       | TTS Engine                  | Notes                                              |
|----------------|-----------------------------|----------------------------------------------------|
| iOS Safari     | Apple AVSpeechSynthesizer   | Voices pre-installed for EN, FR. HI/AR need download |
| Android Chrome | Google TTS                  | Most languages available via Google TTS app        |
| Desktop Chrome | OS / Google TTS             | Full voice list available                          |

For a future **native mobile app**, replace the Web Speech API calls with:
- **iOS**: `AVSpeechSynthesizer` (Swift/Objective-C)
- **Android**: `TextToSpeech` API (Kotlin/Java)
- **React Native**: `react-native-tts`
- **Flutter**: `flutter_tts`

The Flask backend and Claude API integration remain unchanged for native apps.
