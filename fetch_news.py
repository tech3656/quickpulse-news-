import os
import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

API_KEY = os.environ["GEMINI_API_KEY"]

# Try lighter/faster models first to avoid 429 rate limits
MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
]

# Current date in IST (UTC+5:30)
ist = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(ist)
date_label = now_ist.strftime("%d %b %Y")
date_iso = now_ist.strftime("%Y-%m-%d")

prompt = f"""Fetch the top 20 most important news stories for TODAY ({date_label}) in each of these 3 categories:
1. "india": India Tech news tailored for youth. You MUST distribute the 20 items across these exact 11 category values:
   - "Mobiles" (Viral & budget smartphone launches in India with INR price/specs)
   - "SIM & Plans" (Jio, Airtel, Vi, BSNL tariffs, 5G plans & telecom updates)
   - "AI & Apps" (Free AI tools, WhatsApp/Instagram features, India AI rollouts)
   - "UPI & Cyber" (UPI/GPay/PhonePe payment rules, scam alerts, DigiLocker)
   - "Gadgets" (Earbuds, smartwatches, student laptops, power banks)
   - "Indian Startups" (Unicorn funding rounds, viral Indian apps like Zepto/Blinkit/Zomato, founder moves)
   - "Gaming & Esports" (BGMI/Valorant tournaments, GTA/console updates, gaming phones)
   - "Creator Tech" (Instagram algorithm updates, YouTube monetization, editing tools)
   - "EV & Auto Tech" (Electric scooters like Ola/Ather/Bajaj, budget EV cars, car tech)
   - "ISRO & Space" (Chandrayaan/Gaganyaan milestones, satellite launches, Skyroot/Agnikul)
   - "Loot & Tech Sales" (Amazon/Flipkart flash deals, student discounts, free software giveaways)
2. "world": Global Tech news (AI models, semiconductors, Apple/Google/Nvidia/OpenAI, consumer tech). Use short uppercase tags like "AI MODELS", "CHIPS", "BIG TECH", "CYBER", "HARDWARE".
3. "geo": World Geopolitics news (major diplomatic shifts, trade/tariffs, global security, India foreign policy). Use short uppercase tags like "TRADE", "DIPLOMACY", "DEFENSE", "ENERGY", "GLOBAL".

Strict rules:
- Exactly 20 items in "india", 20 in "world", and 20 in "geo" (60 total).
- Each item must have: "title" (max 11 words, crisp headline), "takeaway" (max 16 words, punchy key detail), and "tag" (exact category name).
- Return ONLY valid JSON matching the schema."""

payload = {
    "contents": [{"parts": [{"text": prompt}]}],
    "tools": [{"google_search": {}}],
    "generationConfig": {
        "responseMimeType": "application/json",
        "responseSchema": {
            "type": "OBJECT",
            "properties": {
                "india": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "title": {"type": "STRING"},
                            "takeaway": {"type": "STRING"},
                            "tag": {"type": "STRING"}
                        },
                        "required": ["title", "takeaway", "tag"]
                    }
                },
                "world": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "title": {"type": "STRING"},
                            "takeaway": {"type": "STRING"},
                            "tag": {"type": "STRING"}
                        },
                        "required": ["title", "takeaway", "tag"]
                    }
                },
                "geo": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "title": {"type": "STRING"},
                            "takeaway": {"type": "STRING"},
                            "tag": {"type": "STRING"}
                        },
                        "required": ["title", "takeaway", "tag"]
                    }
                }
            },
            "required": ["india", "world", "geo"]
        }
    }
}

def call_gemini(model_name, body_bytes):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
    req = urllib.request.Request(
        url,
        data=body_bytes,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))

body_bytes = json.dumps(payload).encode("utf-8")
result = None

for model in MODELS:
    for attempt in range(2):
        try:
            print(f"Trying {model} (attempt {attempt + 1})...")
            result = call_gemini(model, body_bytes)
            print(f"Success with {model}")
            break
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            print(f"{model} failed with HTTP {e.code}: {err_body[:300]}")
            if e.code == 429 and attempt == 0:
                time.sleep(10)
                continue
            break
        except Exception as e:
            print(f"{model} error: {e}")
            break
    if result is not None:
        break

if result is None:
    raise RuntimeError("All Gemini models failed (rate limited or unavailable). Try again in a minute.")

raw_text = result["candidates"][0]["content"]["parts"][0]["text"]
parsed = json.loads(raw_text)

output = {
    "dateISO": date_iso,
    "dateLabel": date_label,
    "updatedAt": now_ist.strftime("%I:%M %p IST"),
    "india": parsed["india"][:20],
    "world": parsed["world"][:20],
    "geo": parsed["geo"][:20]
}

with open("news.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"Successfully generated news.json for {date_label}")
