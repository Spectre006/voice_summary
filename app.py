import sqlite3
import datetime
import os
import time
import random
import openai
from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), "db_archive.sqlite")

# Apple Core Data timestamps are seconds since 2001-01-01
CORE_DATA_EPOCH = datetime.datetime(2001, 1, 1)


def convert_timestamp(ts):
    if ts is None:
        return "N/A"
    try:
        dt = CORE_DATA_EPOCH + datetime.timedelta(seconds=float(ts))
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(ts)


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Work Order Audio Summarizer</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f0f4f8;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 48px 16px;
      color: #1a202c;
    }

    h1 {
      font-size: 1.8rem;
      font-weight: 700;
      margin-bottom: 32px;
      color: #2d3748;
    }

    #fetch-btn {
      background: #4f46e5;
      color: #fff;
      border: none;
      padding: 14px 36px;
      font-size: 1rem;
      font-weight: 600;
      border-radius: 8px;
      cursor: pointer;
      transition: background 0.2s, transform 0.1s;
      box-shadow: 0 4px 14px rgba(79, 70, 229, 0.35);
    }

    #fetch-btn:hover  { background: #4338ca; }
    #fetch-btn:active { transform: scale(0.97); }
    #fetch-btn:disabled { background: #a5b4fc; cursor: not-allowed; }

    #result-section {
      margin-top: 40px;
      width: 100%;
      max-width: 900px;
    }

    #error-msg {
      color: #c53030;
      background: #fff5f5;
      border: 1px solid #feb2b2;
      padding: 12px 16px;
      border-radius: 6px;
      display: none;
    }

    .wo-table-wrapper {
      overflow-x: auto;
      border-radius: 10px;
      box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
    }

    table {
      width: 100%;
      border-collapse: collapse;
      background: #fff;
    }

    thead tr {
      background: #4f46e5;
      color: #fff;
    }

    thead th {
      padding: 14px 18px;
      text-align: left;
      font-size: 0.85rem;
      font-weight: 600;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      white-space: nowrap;
    }

    tbody td {
      padding: 14px 18px;
      font-size: 0.95rem;
      border-bottom: 1px solid #e2e8f0;
      vertical-align: top;
    }

    tbody tr:last-child td { border-bottom: none; }
    tbody tr:hover { background: #f7f8ff; }

    .badge {
      display: inline-block;
      padding: 3px 10px;
      border-radius: 12px;
      font-size: 0.8rem;
      font-weight: 600;
    }

    .priority-1, .priority-2 { background: #fed7d7; color: #9b2c2c; }
    .priority-3              { background: #fefcbf; color: #744210; }
    .priority-4, .priority-5 { background: #c6f6d5; color: #276749; }

    .btn-row {
      display: flex;
      gap: 12px;
      align-items: center;
    }

    /* ── Language selector ── */
    #lang-select {
      height: 50px;
      padding: 0 14px;
      font-size: 0.95rem;
      font-weight: 500;
      border: 2px solid #e2e8f0;
      border-radius: 8px;
      background: #fff;
      color: #2d3748;
      cursor: pointer;
      outline: none;
      transition: border-color 0.2s;
      box-shadow: 0 2px 6px rgba(0,0,0,0.06);
    }
    #lang-select:focus { border-color: #dc2626; }

    /* ── Red language voice button ── */
    #lang-voice-btn {
      background: #fff;
      color: #dc2626;
      border: 2px solid #dc2626;
      width: 50px;
      height: 50px;
      border-radius: 50%;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: background 0.2s, transform 0.1s;
      box-shadow: 0 4px 14px rgba(220, 38, 38, 0.15);
      flex-shrink: 0;
    }
    #lang-voice-btn:hover  { background: #fff5f5; }
    #lang-voice-btn:active { transform: scale(0.95); }
    #lang-voice-btn:disabled { opacity: 0.5; cursor: not-allowed; }

    #lang-voice-btn.listening {
      background: #dc2626;
      color: #fff;
      animation: pulse-red 1.2s infinite;
    }

    /* ── Stop button ── */
    #stop-btn {
      background: #fff;
      color: #6b7280;
      border: 2px solid #d1d5db;
      width: 50px;
      height: 50px;
      border-radius: 50%;
      cursor: pointer;
      display: none;
      align-items: center;
      justify-content: center;
      transition: background 0.2s, border-color 0.2s, transform 0.1s;
      box-shadow: 0 2px 8px rgba(0,0,0,0.08);
      flex-shrink: 0;
    }
    #stop-btn:hover  { background: #f9fafb; border-color: #9ca3af; }
    #stop-btn:active { transform: scale(0.95); }
    #stop-btn.visible { display: flex; }

    /* ── Voice warning banner ── */
    #voice-warning {
      display: none;
      margin-top: 12px;
      padding: 10px 16px;
      background: #fffbeb;
      border: 1px solid #f59e0b;
      border-radius: 6px;
      font-size: 0.88rem;
      color: #92400e;
      max-width: 900px;
      width: 100%;
      text-align: center;
    }

    @keyframes pulse-red {
      0%, 100% { box-shadow: 0 0 0 0 rgba(220, 38, 38, 0.45); }
      50%       { box-shadow: 0 0 0 10px rgba(220, 38, 38, 0); }
    }
  </style>
</head>
<body>
  <h1>Work Order Audio Summarizer</h1>

  <div class="btn-row">
    <button id="fetch-btn" onclick="fetchWorkOrder()">Fetch Work Order</button>

    <!-- Language selector -->
    <select id="lang-select" title="Select language">
      <option value="en">🇬🇧 English</option>
      <option value="fr">🇫🇷 French</option>
      <option value="hi">🇮🇳 Hindi</option>
      <option value="ar">🇸🇦 Arabic</option>
      <option value="zh">🇨🇳 Mandarin</option>
    </select>

    <!-- Red mic: selected-language summary -->
    <button id="lang-voice-btn" title="Read work order in selected language" onclick="speakInLanguage()">
      <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24"
           fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
        <path d="M19 10v2a7 7 0 0 1-14 0v-2"/>
        <line x1="12" y1="19" x2="12" y2="23"/>
        <line x1="8"  y1="23" x2="16" y2="23"/>
      </svg>
    </button>

    <!-- Stop button: hidden until speaking -->
    <button id="stop-btn" title="Stop speaking" onclick="stopSpeaking()">
      <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24"
           fill="currentColor">
        <rect x="4" y="4" width="16" height="16" rx="2"/>
      </svg>
    </button>
  </div>
  <div id="voice-warning"></div>

  <section id="result-section">
    <div id="error-msg"></div>
    <div id="table-container"></div>
  </section>

  <script>
    let currentIndex = 0;

    async function fetchWorkOrder() {
      const btn = document.getElementById("fetch-btn");
      const errEl = document.getElementById("error-msg");
      const tableEl = document.getElementById("table-container");

      btn.disabled = true;
      btn.textContent = "Loading…";
      errEl.style.display = "none";

      try {
        const res = await fetch(`/api/workorder?offset=${currentIndex}`);
        const data = await res.json();

        if (!res.ok || data.error) {
          errEl.textContent = data.error || "Unknown error";
          errEl.style.display = "block";
          tableEl.innerHTML = "";
          return;
        }

        currentIndex += 1;

        const fields = [
          ["WO Number",       data.wo_num],
          ["Site ID",         data.site_id],
          ["Asset",           data.asset],
          ["Location",        data.location],
          ["Priority",        data.priority, true],
          ["Scheduled Start", data.scheduled_start],
          ["Scheduled Finish",data.scheduled_finish],
          ["Description",     data.description],
        ];

        let rows = fields.map(([label, value, isBadge]) => {
          let cell = value ?? "—";
          if (isBadge && cell !== "—") {
            const cls = `priority-${cell}`;
            cell = `<span class="badge ${cls}">P${cell}</span>`;
          }
          return `<tr><td><strong>${label}</strong></td><td>${cell}</td></tr>`;
        }).join("");

        tableEl.innerHTML = `
          <div class="wo-table-wrapper">
            <table>
              <thead><tr><th>Field</th><th>Value</th></tr></thead>
              <tbody>${rows}</tbody>
            </table>
          </div>`;

        btn.textContent = "Fetch Next Work Order";
      } catch (err) {
        errEl.textContent = "Network error: " + err.message;
        errEl.style.display = "block";
      } finally {
        btn.disabled = false;
      }
    }

    let lastData = null;

    // Override fetchWorkOrder to capture last result for voice
    const _origFetch = fetchWorkOrder;
    fetchWorkOrder = async function() {
      const res = await fetch(`/api/workorder?offset=${currentIndex}`);
      const data = await res.json();
      if (res.ok && !data.error) lastData = data;
      await _origFetch.apply(this, arguments);
    };

    /* ── Language config ─────────────────────────────────────────── */
    const LANG_CONFIG = {
      en: {
        label: "English",
        ttsLang: "en-US",
        langPrefix: "en",
        voiceNames: ["Samantha", "Karen", "Tessa", "Google UK English Female", "Google US English"],
        installHint: null,
      },
      fr: {
        label: "French",
        ttsLang: "fr-FR",
        langPrefix: "fr",
        voiceNames: ["Amélie", "Thomas", "Google français", "Microsoft Julie", "Audrey"],
        installHint: "Please install a French TTS voice in your device settings.",
      },
      hi: {
        label: "Hindi",
        ttsLang: "hi-IN",
        langPrefix: "hi",
        voiceNames: ["Lekha", "Google हिन्दी", "Microsoft Swara", "Hemant"],
        installHint: "Install Google Hindi TTS (Android) or enable Hindi voice in iOS Settings → Accessibility → Spoken Content → Voices.",
      },
      ar: {
        label: "Arabic",
        ttsLang: "ar-SA",
        langPrefix: "ar",
        voiceNames: ["Maged", "Tamar", "Google العربية", "Microsoft Naayf", "Google Arabic"],
        installHint: "Install Google Arabic TTS (Android) or enable Arabic voice in iOS Settings → Accessibility → Spoken Content → Voices.",
      },
      zh: {
        label: "Mandarin",
        ttsLang: "zh-CN",
        langPrefix: "zh",
        voiceNames: ["Ting-Ting", "Mei-Jia", "Google 普通话（中国大陆）", "Google 中文（普通话）", "Microsoft Huihui"],
        installHint: "Install Google Mandarin TTS (Android) or enable Chinese voice in iOS Settings → Accessibility → Spoken Content → Voices.",
      },
    };

    /* ── Pick best voice for a language code ─────────────────────── */
    function pickVoiceForLang(langCode) {
      const voices = window.speechSynthesis.getVoices();
      const config = LANG_CONFIG[langCode];

      // 1. Exact name match from preference list
      for (const name of config.voiceNames) {
        const v = voices.find(v => v.name === name);
        if (v) return { voice: v, warning: null };
      }
      // 2. Any voice whose lang starts with this language's prefix
      const byLang = voices.find(v => v.lang.startsWith(config.langPrefix));
      if (byLang) return { voice: byLang, warning: null };

      // 3. No matching voice — return install hint
      return {
        voice: null,
        warning: config.installHint
          ? `⚠️ No ${config.label} voice found on this device. ${config.installHint}`
          : null,
      };
    }

    /* ── Show / hide voice warning banner ───────────────────────── */
    function setVoiceWarning(msg) {
      const el = document.getElementById("voice-warning");
      if (msg) { el.textContent = msg; el.style.display = "block"; }
      else      { el.textContent = "";  el.style.display = "none";  }
    }

    /* ── Red button: speak in selected language ──────────────────── */
    async function speakInLanguage() {
      if (!lastData) { alert("Fetch a work order first."); return; }
      if (!window.speechSynthesis) { alert("Speech synthesis not supported."); return; }

      const langCode = document.getElementById("lang-select").value;
      const config   = LANG_CONFIG[langCode];
      const btn      = document.getElementById("lang-voice-btn");

      btn.disabled = true;
      btn.classList.add("listening");
      window.speechSynthesis.cancel();
      setVoiceWarning(null);

      try {
        const res  = await fetch("/api/summarize", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...lastData, language: langCode, language_label: config.label }),
        });
        const data = await res.json();

        if (!res.ok || data.error) {
          // data.error is always a plain string from the backend
          const msg = typeof data.error === "string"
            ? data.error
            : "Something went wrong. Please try again.";
          setVoiceWarning("⚠️ " + msg);
          btn.classList.remove("listening");
          btn.disabled = false;
          return;
        }

        const utt  = new SpeechSynthesisUtterance(data.summary);
        utt.lang   = config.ttsLang;
        utt.rate   = 0.92;
        utt.pitch  = 1.1;
        utt.onend  = utt.onerror = () => {
          btn.classList.remove("listening");
          btn.disabled = false;
          setStopVisible(false);
        };

        const applyAndSpeak = () => {
          const { voice, warning } = pickVoiceForLang(langCode);
          if (warning) setVoiceWarning(warning);
          if (voice)   utt.voice = voice;
          setStopVisible(true);
          window.speechSynthesis.speak(utt);
        };

        if (window.speechSynthesis.getVoices().length > 0) {
          applyAndSpeak();
        } else {
          window.speechSynthesis.onvoiceschanged = () => {
            window.speechSynthesis.onvoiceschanged = null;
            applyAndSpeak();
          };
        }
      } catch (err) {
        alert("Network error: " + err.message);
        btn.classList.remove("listening");
        btn.disabled = false;
        setStopVisible(false);
      }
    }

    /* ── Stop button ─────────────────────────────────────────────── */
    function setStopVisible(visible) {
      const s = document.getElementById("stop-btn");
      if (visible) s.classList.add("visible");
      else         s.classList.remove("visible");
    }

    function stopSpeaking() {
      window.speechSynthesis.cancel();
      const btn = document.getElementById("lang-voice-btn");
      btn.classList.remove("listening");
      btn.disabled = false;
      setStopVisible(false);
    }

    // Hide warning when language is changed
    document.addEventListener("DOMContentLoaded", () => {
      document.getElementById("lang-select").addEventListener("change", () => setVoiceWarning(null));
    });
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/api/workorder")
def get_workorder():
    from flask import request

    offset = request.args.get("offset", 0, type=int)

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                ZWORKORDERNUM,
                ZSITEID,
                ZASSETNUMBER,
                ZLOCATIONDESCRIPTION,
                ZPRIORITY,
                ZSCHEDULEDSTARTDATE,
                ZSCHEDULEDENDDATE,
                ZWODESCRIPTION
            FROM ZWORKORDER
            LIMIT 1 OFFSET ?
            """,
            (offset,),
        )
        row = cur.fetchone()
        conn.close()

        if row is None:
            return jsonify({"error": "No more work orders available."}), 404

        return jsonify(
            {
                "wo_num": row["ZWORKORDERNUM"],
                "site_id": row["ZSITEID"],
                "asset": row["ZASSETNUMBER"],
                "location": row["ZLOCATIONDESCRIPTION"],
                "priority": row["ZPRIORITY"],
                "scheduled_start": convert_timestamp(row["ZSCHEDULEDSTARTDATE"]),
                "scheduled_finish": convert_timestamp(row["ZSCHEDULEDENDDATE"]),
                "description": row["ZWODESCRIPTION"],
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/summarize", methods=["POST"])
def summarize_workorder():
    from flask import request as flask_request

    data = flask_request.get_json(force=True)
    if not data:
        return jsonify({"error": "No data provided."}), 400

    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        return jsonify({"error": "OpenAI API key not set. Set the OPENAI_API_KEY environment variable."}), 500

    lang_label = data.get("language_label") or "English"
    lang_code  = data.get("language") or "en"

    lang_specifics = {
        "fr": "Use natural spoken French (not overly formal). Translate all descriptive content into French.",
        "hi": "Use clear, simple spoken Hindi (Devanagari script). Translate all descriptive content into Hindi.",
        "ar": "Use Modern Standard Arabic (اللغة العربية الفصحى) written in Arabic script. Translate all descriptive content into Arabic. Read naturally right-to-left.",
        "zh": "Use Simplified Chinese (简体中文) as spoken in Mainland China (Mandarin/Putonghua). Translate all descriptive content into Simplified Chinese characters.",
    }

    if lang_code == "en":
        lang_instruction = "Respond in English."
    else:
        base = lang_specifics.get(lang_code, f"Respond entirely in {lang_label}.")
        lang_instruction = (
            f"{base} "
            "Keep the work order number, site ID, and asset name in their original form — do not translate them. "
            "All other content must be fully translated and spoken naturally in the target language."
        )

    system_msg = (
        "You are a field operations assistant. When given work order details, "
        "you summarize them in a clear, natural, conversational spoken sentence or two — "
        "as if briefing a technician out loud. Be concise and friendly. "
        "Do not use bullet points or markdown."
    )

    user_msg = (
        f"{lang_instruction}\n\n"
        f"Work Order Details:\n"
        f"- Work Order Number: {data.get('wo_num') or 'not available'}\n"
        f"- Site ID: {data.get('site_id') or 'not specified'}\n"
        f"- Asset: {data.get('asset') or 'not specified'}\n"
        f"- Location: {data.get('location') or 'not specified'}\n"
        f"- Priority: {data.get('priority') or 'not specified'}\n"
        f"- Scheduled Start: {data.get('scheduled_start') or 'not set'}\n"
        f"- Scheduled Finish: {data.get('scheduled_finish') or 'not set'}\n"
        f"- Description: {data.get('description') or 'no description provided'}"
    )

    MAX_RETRIES = 4
    BASE_DELAY  = 1.5  # seconds
    last_error  = None

    ai_client = openai.OpenAI(api_key=api_key)

    for attempt in range(MAX_RETRIES):
        try:
            response = ai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user",   "content": user_msg},
                ],
                max_tokens=200,
                temperature=0.7,
            )
            text = response.choices[0].message.content or ""
            if not text:
                print(f"[summarize] OpenAI returned no text. response={response}")
                return jsonify({"error": "AI returned an empty response. Please try again."}), 500

            tokens_used = response.usage.total_tokens if response.usage else "unknown"
            print(f"[summarize] success — tokens used: {tokens_used}")
            return jsonify({"summary": text.strip()})

        except openai.AuthenticationError as e:
            print(f"[summarize] AuthenticationError: {e}")
            return jsonify({"error": "Invalid OpenAI API key. Check your OPENAI_API_KEY."}), 500

        except openai.PermissionDeniedError as e:
            print(f"[summarize] PermissionDeniedError: {e}")
            return jsonify({"error": "OpenAI API key does not have access to this model."}), 500

        except openai.BadRequestError as e:
            print(f"[summarize] BadRequestError: {e}")
            return jsonify({"error": f"Bad request: {e.message}"}), 400

        except openai.RateLimitError as e:
            last_error = e
            print(f"[summarize] attempt {attempt + 1}/{MAX_RETRIES} — RateLimitError: {e}")
            if attempt < MAX_RETRIES - 1:
                delay = BASE_DELAY * (2 ** attempt) + random.uniform(0, 0.5)
                print(f"[summarize] retrying in {delay:.1f}s …")
                time.sleep(delay)
                continue
            return jsonify({"error": "OpenAI rate limit reached. Please wait a moment and try again."}), 429

        except openai.APIStatusError as e:
            last_error = e
            print(f"[summarize] attempt {attempt + 1}/{MAX_RETRIES} — "
                  f"APIStatusError status={e.status_code} message={e.message}")
            if e.status_code >= 500 and attempt < MAX_RETRIES - 1:
                delay = BASE_DELAY * (2 ** attempt) + random.uniform(0, 0.5)
                print(f"[summarize] retrying in {delay:.1f}s …")
                time.sleep(delay)
                continue
            return jsonify({"error": f"OpenAI error ({e.status_code}): {e.message}"}), 503

        except openai.APIConnectionError as e:
            last_error = e
            print(f"[summarize] attempt {attempt + 1}/{MAX_RETRIES} — connection error: {e}")
            if attempt < MAX_RETRIES - 1:
                delay = BASE_DELAY * (2 ** attempt) + random.uniform(0, 0.5)
                time.sleep(delay)
                continue
            return jsonify({"error": "Could not reach OpenAI. Check your internet connection."}), 503

        except Exception as e:
            print(f"[summarize] unexpected {type(e).__name__}: {e}")
            return jsonify({"error": f"Unexpected error: {type(e).__name__} — {e}"}), 500

    print(f"[summarize] all {MAX_RETRIES} attempts failed. Last: {last_error}")
    return jsonify({"error": "OpenAI unavailable after several retries. Please try again shortly."}), 503


if __name__ == "__main__":
    app.run(debug=True, port=5050)
