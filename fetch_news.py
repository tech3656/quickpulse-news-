import os
import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

API_KEY = os.environ["GEMINI_API_KEY"]

MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]

ist = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(ist)
date_label = now_ist.strftime("%d %b %Y")
date_iso = now_ist.strftime("%Y-%m-%d")

SECTIONS = {
    "india": f"""Fetch the top 20 India Tech news stories for TODAY ({date_label}) tailored for youth.
Distribute across these exact tag values:
"Mobiles", "SIM & Plans", "AI & Apps", "UPI & Cyber", "Gadgets", "Indian Startups",
"Gaming & Esports", "Creator Tech", "EV & Auto Tech", "ISRO & Space", "Loot & Tech Sales".
Rules: Exactly 20 items. "title" (max 11 words), "takeaway" (max 16 words), "tag" (exact category).
Return ONLY valid JSON: {{"items": [{{"title": "...", "takeaway": "...", "tag": "..."}}]}}.""",
    "world": f"""Fetch the top 20 Global Tech news stories for TODAY ({date_label}) (AI, chips, Big Tech, cyber, hardware).
Use short uppercase tags like "AI MODELS", "CHIPS", "BIG TECH", "CYBER", "HARDWARE".
Rules: Exactly 20 items. "title" (max 11 words), "takeaway" (max 16 words), "tag" (short uppercase).
Return ONLY valid JSON: {{"items": [{{"title": "...", "takeaway": "...", "tag": "..."}}]}}.""",
    "geo": f"""Fetch the top 20 World Geopolitics news stories for TODAY ({date_label}) (diplomacy, trade, tariffs, defense, energy).
Use short uppercase tags like "TRADE", "DIPLOMACY", "DEFENSE", "ENERGY", "GLOBAL".
Rules: Exactly 20 items. "title" (max 11 words), "takeaway" (max 16 words), "tag" (short uppercase).
Return ONLY valid JSON: {{"items": [{{"title": "...", "takeaway": "...", "tag": "..."}}]}}.""",
}

ITEM_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "items": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "takeaway": {"type": "STRING"},
                    "tag": {"type": "STRING"},
                },
                "required": ["title", "takeaway", "tag"],
            },
        }
    },
    "required": ["items"],
}


def post_gemini(model_name: str, prompt: str, use_search: bool) -> dict:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": ITEM_SCHEMA,
        },
    }
    if use_search:
        payload["tools"] = [{"google_search": {}}]

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_section(section_key: str, prompt: str) -> list | None:
    for model in MODELS:
        for use_search in (True, False):
            mode = "search" if use_search else "no-search"
            for attempt in range(2):
                try:
                    print(f"[{section_key}] Trying {model} ({mode}, attempt {attempt + 1})...")
                    data = post_gemini(model, prompt, use_search)
                    raw = data["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(raw)
                    items = parsed.get("items", [])
                    if items:
                        print(f"[{section_key}] Success via {model} ({mode}), got {len(items)} items.")
                        return items[:20]
                except urllib.error.HTTPError as e:
                    body = e.read().decode("utf-8", errors="ignore")
                    print(f"[{section_key}] HTTP {e.code} on {model} ({mode}): {body[:240]}")
                    if e.code == 429:
                        time.sleep(15 * (attempt + 1))
                        continue
                    break
                except Exception as e:
                    print(f"[{section_key}] Error on {model} ({mode}): {e}")
                    break
    return None


existing = {}
if os.path.exists("news.json"):
    try:
        with open("news.json", "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        existing = {}

results = {}
any_fetched = False

for key, prompt in SECTIONS.items():
    fetched = fetch_section(key, prompt)
    if fetched:
        results[key] = fetched
        any_fetched = True
    else:
        results[key] = existing.get(key, [])
        print(f"[{section_key if False else key}] Keeping previous items due to rate limit.")
    time.sleep(5)

if not any_fetched:
    raise RuntimeError("All sections hit 429/errors; check AI Studio quota & billing tier.")

output = {
    "dateISO": date_iso,
    "dateLabel": date_label,
    "updatedAt": now_ist.strftime("%I:%M %p IST"),
    "india": results["india"],
    "world": results["world"],
    "geo": results["geo"],
}

with open("news.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"Wrote news.json for {date_label}")
