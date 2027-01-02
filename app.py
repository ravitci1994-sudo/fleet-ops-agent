try:
    from agent import (
        build_daily_brief,
        classify_remark,
        shorten_client,
        synthesize_elevenlabs_audio,
    )
except ImportError:
    import requests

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
        rules = [
            ("टायर समस्या", ("tyre", "tire", "puncture", "wheel", "flat")),
            ("ब्रेकडाउन", ("breakdown", "engine", "clutch", "gear", "axle", "battery", "brake", "leak")),
            ("ट्रैफ़िक जाम", ("traffic", "jam", "congestion", "toll", "no entry", "diversion", "checkpost")),
            ("मौसम", ("rain", "fog", "storm", "flood", "waterlog")),
            ("नो रिस्पॉन्स", ("no response", "switch off", "unreachable", "offline", "gps off")),
            ("होल्ड/इंतज़ार", ("hold", "halt", "halted", "parked", "waiting", "stand")),
        ]
        for label, kws in rules:
            if any(k in txt for k in kws):
                return label
        return "अन्य"

    def build_daily_brief(rows: List[Dict]) -> str:
        if not rows:
            return "अभी कोई क्लोज़्ड ट्रिप डेटा अपलोड नहीं किया गया है।"
        total = len(rows)
        delayed = [r for r in rows if r.get("delayed")]
        pct = (len(delayed) * 100 / total) if total else 0.0
        return f"आज की फ़्लीट रिपोर्ट। कुल क्लोज़्ड ट्रिप: {total}। देर से पहुँची गाड़ियाँ: {len(delayed)} ({pct:.1f}%)।"

    def synthesize_elevenlabs_audio(
        text: str,
        api_key: Optional[str] = None,
        voice_id: Optional[str] = None,
    ) -> Optional[bytes]:
        key = (api_key or os.getenv("ELEVENLABS_API_KEY", "")).strip()
        vid = (voice_id or os.getenv("ELEVENLABS_VOICE_ID", "")).strip()
        if not key or not vid or not (text or "").strip():
            return None
        try:
            resp = requests.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                json={"text": text.strip(), "model_id": "eleven_multilingual_v2"},
                timeout=25,
            )
            resp.raise_for_status()
            return resp.content
        except Exception:
            return None
