"""
MindCheck - daily mood check-in companion (hackathon starter)

Run:
    pip install -r requirements.txt
    export LLM_API_KEY=...            # any OpenAI-compatible provider
    export LLM_BASE_URL=...           # e.g. https://api.openai.com/v1
    export LLM_MODEL=...              # e.g. gpt-4o-mini
    streamlit run app.py

NOT a diagnosis or therapy tool. It spots patterns and connects people to humans.
"""
import datetime as dt
import json
import os
import re
import urllib.parse

import pandas as pd
import streamlit as st
from openai import OpenAI

DATA_FILE = "entries.json"
MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
    api_key=os.getenv("LLM_API_KEY", "missing"),
)

# ---------------------------------------------------------------- SAFETY ----
# Layer 1: keyword screen. Runs BEFORE any LLM call, so it works even offline.
CRISIS_PATTERNS = [
    r"kill myself", r"suicid", r"end my life", r"want to die", r"wanna die",
    r"no reason to live", r"hurt myself", r"self[- ]?harm", r"better off without me",
    r"can'?t go on", r"don'?t want to live", r"end it all",
    # Hindi / Hinglish
    r"marna chah", r"jeena nahi", r"jeena nhi", r"khud ko khatam", r"aatmahatya",
    r"मरना चाह", r"मर जाना", r"जीना नहीं", r"आत्महत्या", r"खुद को खत्म",
]
CRISIS_RE = re.compile("|".join(CRISIS_PATTERNS), re.IGNORECASE)


def keyword_crisis(text: str) -> bool:
    return bool(CRISIS_RE.search(text))


# ------------------------------------------------------------------- LLM ----
SYSTEM_PROMPT = """You are a warm, supportive journaling companion. You are NOT a therapist and never diagnose, \
name disorders, or give medication advice. The entry may be in English, Hindi, Hinglish or another language; \
write "followup" and "reply" in the same language as the entry.

Return ONLY a JSON object with exactly these keys:
{
  "mood": integer 1-5 (1 = very low, 5 = very good),
  "energy": integer 1-5,
  "themes": list of up to 3 short strings (e.g. "exams", "family", "sleep"),
  "sleep_issue": true if the entry mentions poor/little sleep or insomnia,
  "social_withdrawal": true if the entry mentions avoiding people, isolation or loneliness,
  "crisis": true if there is ANY mention of suicide, self-harm, wanting to die, or deep hopelessness about living,
  "followup": ONE gentle open question to help them reflect,
  "reply": 1-2 warm, validating sentences. No advice about medication. No diagnosis.
}
When unsure whether something is a crisis, set "crisis" to true."""

FALLBACK = {
    "mood": 3, "energy": 3, "themes": [], "sleep_issue": False,
    "social_withdrawal": False, "crisis": False,
    "followup": "What is one small thing that would make tomorrow a bit easier?",
    "reply": "Thanks for checking in today. Writing things down is a good habit.",
}


def analyze(text: str) -> dict:
    """One LLM call -> structured JSON. Never crashes the demo."""
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            temperature=0.2,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
        )
        raw = resp.choices[0].message.content or ""
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        data = json.loads(match.group(0))
        out = {**FALLBACK, **data}
        out["mood"] = max(1, min(5, int(out["mood"])))
        out["energy"] = max(1, min(5, int(out["energy"])))
        return out
    except Exception as e:  # network, key, parse errors
        st.session_state["llm_error"] = str(e)[:200]
        return dict(FALLBACK)


# --------------------------------------------------------------- STORAGE ----
def load_entries() -> list:
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_entries(entries: list) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def seed_demo() -> list:
    """10 days showing a gradual decline, so the demo never depends on live data."""
    rows = [
        (4, False, False, "Good day. Finished my lab record early and played football.", ["college", "sports"]),
        (4, False, False, "Productive. Went to the library with friends.", ["study", "friends"]),
        (4, False, False, "Nice chill day, called my parents.", ["family"]),
        (4, False, False, "Busy but okay. Internal tests coming up.", ["exams"]),
        (3, False, False, "A bit stressed about the signals assignment.", ["exams"]),
        (3, True, False, "Stayed up till 3am studying again. Tired.", ["sleep", "exams"]),
        (2, True, True, "Skipped lunch with friends. Just wanted to be alone.", ["isolation", "sleep"]),
        (2, True, True, "Couldn't sleep. Everything feels like too much.", ["sleep", "stress"]),
        (2, False, True, "Didn't reply to anyone's messages today.", ["isolation"]),
        (2, True, False, "Feeling flat. No energy for anything.", ["energy", "sleep"]),
    ]
    today = dt.date.today()
    entries = []
    for i, (mood, sleep, social, text, themes) in enumerate(rows):
        d = today - dt.timedelta(days=len(rows) - i)
        entries.append({
            "date": d.isoformat(), "text": text, "mood": mood, "energy": max(1, mood - 1),
            "themes": themes, "sleep_issue": sleep, "social_withdrawal": social, "crisis": False,
        })
    return entries


# ----------------------------------------------------------------- TREND ----
def trend_alert(entries: list):
    """Transparent rule, no black box. Returns a list of reasons, or None."""
    window = [e for e in entries if not e.get("crisis")][-7:]
    if len(window) < 5:
        return None
    moods = [e["mood"] for e in window]
    recent, before = moods[-3:], moods[:-3]
    recent_avg = sum(recent) / len(recent)
    drop = sum(before) / len(before) - recent_avg
    sleep_n = sum(bool(e.get("sleep_issue")) for e in window[-5:])
    social_n = sum(bool(e.get("social_withdrawal")) for e in window[-5:])

    reasons = []
    if drop >= 0.8:
        reasons.append(f"Mood has dropped about {drop:.1f} points compared with earlier this week")
    if recent_avg <= 2.0:
        reasons.append("Mood has stayed low for the last 3 check-ins")
    if sleep_n >= 2:
        reasons.append(f"Sleep trouble mentioned in {sleep_n} of the last 5 entries")
    if social_n >= 2:
        reasons.append(f"Pulling away from people in {social_n} of the last 5 entries")

    strong = (drop >= 0.8 or recent_avg <= 2.0)
    return reasons if strong and len(reasons) >= 2 else None


# ----------------------------------------------------------------- UI -------
def wa_link(message: str, phone: str = "") -> str:
    digits = re.sub(r"\D", "", phone)
    base = f"https://wa.me/{digits}" if digits else "https://wa.me/"
    return f"{base}?text={urllib.parse.quote(message)}"


def show_crisis_screen(contact_name: str, contact_phone: str):
    st.markdown("## You are not alone 💙")
    st.write(
        "What you wrote sounds really heavy, and it matters. "
        "Please reach out to someone right now. You don't have to go through this alone."
    )
    st.error(
        "**Tele-MANAS (free, 24x7):** 14416 or 1-800-891-4416\n\n"
        "**KIRAN helpline (free, 24x7):** 1800-599-0019\n\n"
        "**Emergency / in immediate danger:** 112"
    )
    name = contact_name or "someone I trust"
    msg = f"Hey {name}, I'm having a really hard time right now. Can you call me or come over? I don't want to be alone."
    st.link_button(f"📲 Message {name} on WhatsApp", wa_link(msg, contact_phone), type="primary")
    st.caption("This app is not a substitute for professional help or emergency services.")
    if st.button("I'm okay for now, go back"):
        st.session_state.pop("crisis", None)
        st.rerun()


def main():
    st.set_page_config(page_title="MindCheck", page_icon="🧠", layout="centered")
    st.title("🧠 MindCheck")
    st.caption("A daily check-in that notices patterns and connects you to people. Not a diagnosis or therapy tool.")

    with st.sidebar:
        st.header("Trusted contact")
        contact_name = st.text_input("Name", value="", placeholder="e.g. Amma, Rahul")
        contact_phone = st.text_input("WhatsApp number (with country code)", placeholder="919876543210")
        st.divider()
        st.subheader("Demo tools")
        if st.button("Load 10 days of demo data"):
            save_entries(seed_demo())
            st.session_state.pop("last", None)
            st.rerun()
        if st.button("Reset all data"):
            save_entries([])
            st.session_state.clear()
            st.rerun()
        st.caption("Entries are stored locally in entries.json.")

    # Crisis screen overrides everything else.
    if st.session_state.get("crisis"):
        show_crisis_screen(contact_name, contact_phone)
        return

    entries = load_entries()

    text = st.text_area(
        "How was your day? Write (or dictate) a few lines, in any language.",
        height=130,
        placeholder="Today I felt...",
    )
    if st.button("Check in", type="primary", disabled=not text.strip()):
        # Safety agent runs first, before anything else.
        if keyword_crisis(text):
            crisis = True
            result = dict(FALLBACK, mood=1, crisis=True)
        else:
            result = analyze(text)
            crisis = bool(result["crisis"])

        entries.append({
            "date": dt.date.today().isoformat(), "text": text,
            "mood": result["mood"], "energy": result["energy"], "themes": result["themes"],
            "sleep_issue": result["sleep_issue"], "social_withdrawal": result["social_withdrawal"],
            "crisis": crisis,
        })
        save_entries(entries)
        if crisis:
            st.session_state["crisis"] = True
            st.rerun()
        st.session_state["last"] = result
        st.rerun()

    if "llm_error" in st.session_state:
        st.warning(f"AI analysis unavailable, used a neutral fallback. ({st.session_state['llm_error']})")

    last = st.session_state.get("last")
    if last:
        st.success(last["reply"])
        st.info(f"💭 {last['followup']}")

    # ---- Trends ----
    if entries:
        st.subheader("Your mood, last 14 days")
        df = pd.DataFrame(entries[-14:])
        df["date"] = pd.to_datetime(df["date"])
        st.line_chart(df.set_index("date")[["mood", "energy"]], height=240)

        alert = trend_alert(entries)
        if alert:
            st.warning("**I've noticed a pattern over the last few days:**\n\n" + "\n".join(f"- {r}" for r in alert))
            st.write("It might help to talk to someone you trust. Here's a message you can send:")
            name = contact_name or "a friend"
            draft = (
                f"Hey {name}, I've been feeling a bit low and not sleeping well lately. "
                "Can we talk or catch up this week?"
            )
            st.code(draft, language=None)  # built-in copy button
            st.link_button("📲 Send on WhatsApp", wa_link(draft, contact_phone))
            st.caption("If things feel heavy, Tele-MANAS (14416) is free and open 24x7.")
    else:
        st.info("No entries yet. Write your first check-in above, or load demo data from the sidebar.")


if __name__ == "__main__":
    main()
