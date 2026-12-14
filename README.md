# 🧠 MindCheck

**A daily mood check-in that notices patterns early and connects you to people.**

MindCheck is a lightweight journaling companion built for a hackathon. You write a few lines about your day (in English, Hindi, Hinglish or another language). An LLM turns that into structured signals (mood, energy, sleep, social withdrawal), a transparent rule watches the trend, and when things look like they are sliding the app nudges you to reach out to a real person.

> ⚠️ **MindCheck is not a diagnosis or therapy tool.** It never names disorders or gives medication advice. If you or someone you know is in danger, call your local emergency number (112 in India).

---

## Why

Low mood usually builds quietly: sleep slips, plans get skipped, messages go unanswered. Each day looks fine on its own, and reaching out feels like a big step. MindCheck makes the pattern visible and points toward people, not toward more screen time with a bot.

## Features

- **Daily check-in** in free text, any language. The reply and follow-up question come back in the same language.
- **Structured analysis** from one LLM call per entry: mood (1-5), energy (1-5), themes, sleep issue, social withdrawal, crisis flag.
- **Two-layer safety net**
  1. A keyword screen (English, Hindi, Hinglish) runs *before* any LLM call, so it works even offline.
  2. The LLM also flags crisis language and is instructed to flag when unsure.
  
  Either one opens a crisis screen with **Tele-MANAS (14416)**, **KIRAN (1800-599-0019)**, **112**, and a one-tap WhatsApp message to a trusted contact.
- **Transparent trend alert.** A plain rule over the last 7 check-ins, no black box (see below).
- **Draft message to a friend** with a copy button and WhatsApp deep link.
- **Demo mode.** One click loads 10 days of data showing a gradual decline, so the demo never depends on live input.
- **Graceful fallback.** If the LLM call fails, the app uses a neutral result and keeps working.
- **Local storage.** Entries live in `entries.json` on your machine and are git-ignored.

## How the trend rule works

Looks at the last 7 non-crisis entries (needs at least 5):

| Signal | Condition |
|---|---|
| Mood drop | Average of last 3 is at least 0.8 below the average of the earlier entries |
| Persistently low | Average of last 3 is 2.0 or lower |
| Sleep trouble | Mentioned in 2 or more of the last 5 entries |
| Pulling away | Social withdrawal in 2 or more of the last 5 entries |

An alert fires only when there is a mood signal (drop or persistently low) **and** at least two signals in total.

## Quick start

```bash
git clone https://github.com/<breadablebreb-cell>/mindcheck.git
cd mindcheck

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export LLM_API_KEY=your-key-here
export LLM_BASE_URL=https://api.openai.com/v1
export LLM_MODEL=gpt-4o-mini

streamlit run app.py
```

Then open the URL Streamlit prints (usually http://localhost:8501) and click **Load 10 days of demo data** in the sidebar to see the trend alert straight away.

### Configuration

| Variable | Default | Purpose |
|---|---|---|
| `LLM_API_KEY` | `missing` | API key for your provider |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | Any OpenAI-compatible endpoint (Groq, Together, OpenRouter, Ollama, ...) |
| `LLM_MODEL` | `gpt-4o-mini` | Model name for the provider |

No key? The app still runs: the keyword safety screen, storage, charts and trend rule all work, and analysis falls back to a neutral result.

## Project structure

```
mindcheck/
├── app.py                 # Streamlit app: safety screen, LLM analysis, storage, trend rule, UI
├── requirements.txt
├── .env.example           # Environment variables you need to set
├── .streamlit/config.toml # Theme and privacy-friendly defaults
├── .gitignore             # Keeps entries.json and secrets out of git
├── LICENSE                # MIT
└── README.md
```

## Limitations

- The keyword screen is a first line of defence, not a complete one. It will miss some phrasings.
- LLM output can be wrong. Mood scores are rough signals, not measurements.
- `entries.json` is plain text on disk and single-user. There is no login or encryption yet.
- Helpline numbers are for India. Replace them in `show_crisis_screen` if you deploy elsewhere.
- Not clinically validated.

## Roadmap

- Encrypted storage and per-user accounts
- Opt-in alerts to a trusted contact, with consent
- Voice input and more regional languages
- Validation with counsellors and a campus pilot

## License

MIT, see [LICENSE](LICENSE).
