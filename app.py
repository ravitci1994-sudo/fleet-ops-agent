import os
from typing import Dict, List, Optional
import requests

RULES = [
    ("टायर समस्या", ("tyre", "tire", "puncture", "wheel", "flat")),
    ("ब्रेकडाउन", ("breakdown", "engine", "clutch", "gear", "axle", "battery", "brake", "leak")),
    ("ट्रैफ़िक जाम", ("traffic", "jam", "congestion", "toll", "no entry", "diversion", "checkpost")),
    ("मौसम", ("rain", "fog", "storm", "flood", "waterlog")),
    ("नो रिस्पॉन्स", ("no response", "switch off", "unreachable", "offline", "gps off")),
    ("होल्ड/इंतज़ार", ("hold", "halt", "halted", "parked", "waiting", "stand")),
]


def shorten_client(name: str) -> str:
    low = (name or "").lower()
    if "busybees" in low:
        return "Busybees"
    if "dhl" in low:
        return "DHL"
    if "trackon" in low:
        return "Trackon"
    return (name or "अज्ञात").strip()


def classify_remark(remark: str) -> str:
    txt = (remark or "").strip().lower()
    if not txt or txt in {"-", "na", "n/a", "none"}:
        return "अस्पष्ट"
    for label, kws in RULES:
        if any(k in txt for k in kws):
            return label
    return "अन्य"


def build_daily_brief(rows: List[Dict]) -> str:
    if not rows:
        return "अभी कोई क्लोज़्ड ट्रिप डेटा अपलोड नहीं किया गया है।"
    total = len(rows)
    delayed = [r for r in rows if r.get("delayed")]
    pct = (len(delayed) * 100 / total) if total else 0.0

    branch_counts: Dict[str, int] = {}
    for r in delayed:
        b = r.get("branch", "अज्ञात")
        branch_counts[b] = branch_counts.get(b, 0) + 1
    top_branches = sorted(branch_counts.items(), key=lambda x: x[1], reverse=True)[:3]
    branch_text = (
        ", ".join(f"{k} ({v} गाड़ियाँ)" for k, v in top_branches)
        if top_branches
        else "कोई नहीं"
    )

    fallback = (
        f"आज की फ़्लीट रिपोर्ट। "
        f"कुल क्लोज़्ड ट्रिप: {total}। "
        f"देर से पहुँची गाड़ियाँ: {len(delayed)}, यानी {pct:.1f} प्रतिशत। "
        f"सबसे ज़्यादा देरी वाली ब्रांच: {branch_text}।"
    )

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return fallback

    try:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={api_key}"
        )
        prompt = (
            "नीचे दिए गए लॉजिस्टिक्स डेटा के लिए सरल और साफ़ हिंदी (देवनागरी) में "
            "एक छोटा वॉयस-ओवर सारांश और 3 ज़रूरी एक्शन पॉइंट्स लिखें:\n"
            f"{fallback}"
        )
        resp = requests.post(
            url,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        return text or fallback
    except Exception:
        return fallback


def synthesize_elevenlabs_audio(
    text: str,
    api_key: Optional[str] = None,
    voice_id: Optional[str] = None,
) -> Optional[bytes]:
    key = (api_key or os.getenv("ELEVENLABS_API_KEY", "")).strip()
    vid = (voice_id or os.getenv("ELEVENLABS_VOICE_ID", "")).strip()
    clean_text = (text or "").strip()
    if not key or not vid or not clean_text:
        return None

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}"
    headers = {
        "xi-api-key": key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": clean_text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.8},
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=25)
        resp.raise_for_status()
        return resp.content
    except Exception:
        return None
