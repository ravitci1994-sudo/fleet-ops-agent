import os
from typing import Dict, List
import requests

RULES = [
    ("Tyre", ("tyre", "tire", "puncture", "wheel", "flat")),
    ("Breakdown", ("breakdown", "engine", "clutch", "gear", "axle", "battery", "brake", "leak")),
    ("Traffic", ("traffic", "jam", "congestion", "toll", "no entry", "diversion", "checkpost")),
    ("Weather", ("rain", "fog", "storm", "flood", "waterlog")),
    ("NoResponse", ("no response", "switch off", "unreachable", "offline", "gps off")),
    ("Hold", ("hold", "halt", "halted", "parked", "waiting", "stand")),
]


def shorten_client(name: str) -> str:
    low = (name or "").lower()
    if "busybees" in low:
        return "Busybees"
    if "dhl" in low:
        return "DHL"
    if "trackon" in low:
        return "Trackon"
    return (name or "Unknown").strip()


def classify_remark(remark: str) -> str:
    txt = (remark or "").strip().lower()
    if not txt or txt in {"-", "na", "n/a", "none"}:
        return "Unspecified"
    for label, kws in RULES:
        if any(k in txt for k in kws):
            return label
    return "Other"


def build_daily_brief(rows: List[Dict]) -> str:
    if not rows:
        return "No closed trips found."
    total = len(rows)
    delayed = [r for r in rows if r.get("delayed")]
    branch_counts: Dict[str, int] = {}
    for r in delayed:
        b = r.get("branch", "Unknown")
        branch_counts[b] = branch_counts.get(b, 0) + 1
    top_branches = sorted(branch_counts.items(), key=lambda x: x[1], reverse=True)[:3]

    fallback = (
        f"Closed Trips: {total} | Delayed: {len(delayed)} ({len(delayed) * 100 / total:.1f}%)\n"
        "Top Delayed Branches: " + (", ".join(f"{k} ({v})" for k, v in top_branches) or "None")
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
            "Write a short WhatsApp ops summary in simple Hinglish/English with 3 action bullets "
            f"for this logistics snapshot:\n{fallback}"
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
