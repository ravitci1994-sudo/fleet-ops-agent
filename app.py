import csv
import io
import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from typing import Dict, List, Optional

import streamlit as st
import streamlit.components.v1 as components

from agent import (
    build_daily_brief,
    classify_remark,
    shorten_client,
    synthesize_elevenlabs_audio,
)

st.set_page_config(page_title="फ़्लीट वॉयस एजेंट", layout="wide", initial_sidebar_state="collapsed")

THEMES = {
    "अरोरा ग्लास": {
        "bg": (
            "radial-gradient(circle at 12% 14%, rgba(96,165,250,0.34), transparent 38%),"
            "radial-gradient(circle at 86% 18%, rgba(167,139,250,0.28), transparent 40%),"
            "radial-gradient(circle at 72% 88%, rgba(45,212,191,0.26), transparent 42%),"
            "linear-gradient(135deg, #e8f0fe 0%, #f1f5fb 48%, #e6eef9 100%)"
        ),
        "text": "#17233b",
        "card": "rgba(255,255,255,0.72)",
        "card_border": "rgba(255,255,255,0.88)",
        "muted": "#475569",
        "accent": "#2563eb",
        "sidebar": "linear-gradient(180deg, #1e293b 0%, #0f172a 100%)",
        "sidebar_text": "#f1f5f9",
        "dark": False,
    },
    "मिडनाइट ग्लास": {
        "bg": (
            "radial-gradient(circle at 15% 20%, rgba(56,189,248,0.24), transparent 40%),"
            "radial-gradient(circle at 85% 80%, rgba(139,92,246,0.24), transparent 42%),"
            "linear-gradient(135deg, #0b1120 0%, #111827 50%, #0f172a 100%)"
        ),
        "text": "#e2e8f0",
        "card": "rgba(30,41,59,0.62)",
        "card_border": "rgba(148,163,184,0.28)",
        "muted": "#94a3b8",
        "accent": "#38bdf8",
        "sidebar": "linear-gradient(180deg, #020617 0%, #0f172a 100%)",
        "sidebar_text": "#e2e8f0",
        "dark": True,
    },
    "एमरल्ड मिस्ट": {
        "bg": (
            "radial-gradient(circle at 12% 14%, rgba(52,211,153,0.30), transparent 40%),"
            "radial-gradient(circle at 86% 82%, rgba(56,189,248,0.25), transparent 42%),"
            "linear-gradient(135deg, #ecfdf5 0%, #f0f9ff 100%)"
        ),
        "text": "#064e3b",
        "card": "rgba(255,255,255,0.74)",
        "card_border": "rgba(255,255,255,0.9)",
        "muted": "#047857",
        "accent": "#059669",
        "sidebar": "linear-gradient(180deg, #064e3b 0%, #022c22 100%)",
        "sidebar_text": "#ecfdf5",
        "dark": False,
    },
    "सनसेट क्वार्ट्ज़": {
        "bg": (
            "radial-gradient(circle at 12% 14%, rgba(251,146,60,0.28), transparent 40%),"
            "radial-gradient(circle at 86% 18%, rgba(244,114,182,0.26), transparent 40%),"
            "linear-gradient(135deg, #fff7ed 0%, #fdf2f8 100%)"
        ),
        "text": "#431407",
        "card": "rgba(255,255,255,0.74)",
        "card_border": "rgba(255,255,255,0.9)",
        "muted": "#9a3412",
        "accent": "#ea580c",
        "sidebar": "linear-gradient(180deg, #431407 0%, #270a03 100%)",
        "sidebar_text": "#ffedd5",
        "dark": False,
    },
}

st.session_state.setdefault("dashboard_theme", "अरोरा ग्लास")
st.session_state.setdefault("fleet_rows", [])
st.session_state.setdefault("upload_errors", [])
st.session_state.setdefault("daily_brief", "")
st.session_state.setdefault("elevenlabs_audio", None)

active_theme = THEMES[st.session_state["dashboard_theme"]]
is_dark = active_theme["dark"]

st.markdown(
    f"""
    <style>
      #MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stSidebar"] {{
        display: none !important;
      }}
      .stApp, [data-testid="stAppViewContainer"], section[data-testid="stMain"] {{
        background: {active_theme["bg"]} !important;
        color: {active_theme["text"]} !important;
        overflow-x: hidden !important;
        transition: background 0.9s cubic-bezier(0.22, 1, 0.36, 1) !important;
      }}
      .block-container, section[data-testid="stMain"] .block-container {{
        padding: 6px 12px 4px !important; margin: 0 !important; max-width: 100% !important; width: 100% !important;
      }}
      [data-testid="stPopover"] {{ width: fit-content !important; display: inline-block !important; }}
      [data-testid="stPopover"] > button {{
        width: 38px !important; min-width: 38px !important; height: 36px !important; padding: 0 !important;
        border-radius: 10px !important;
        background: {"rgba(30,41,59,0.72)" if is_dark else "rgba(255,255,255,0.82)"} !important;
        border: 1px solid rgba(37,99,235,0.42) !important;
        color: {active_theme["text"]} !important; font-size: 16px !important;
        backdrop-filter: blur(14px) !important;
      }}
      [data-testid="stPopover"] > button svg {{ display: none !important; }}
      [data-testid="stPopoverBody"] {{
        background: rgba(255,255,255,0.98) !important; color: #17233b !important;
        border-radius: 14px !important; border: 1px solid rgba(203,213,225,0.95) !important;
      }}
      [data-testid="stPopoverBody"] p, [data-testid="stPopoverBody"] label,
      [data-testid="stPopoverBody"] span, [data-testid="stPopoverBody"] small {{ color: #17233b !important; }}
      [data-testid="stFileUploaderFile"], [data-testid="stFileUploaderFile"] * {{
        background: #eef2ff !important; color: #0f172a !important;
      }}
      [data-testid="stSelectbox"] > div > div {{
        backdrop-filter: blur(18px) saturate(180%) !important;
        -webkit-backdrop-filter: blur(18px) saturate(180%) !important;
        background: {"rgba(30,41,59,0.58)" if is_dark else "rgba(255,255,255,0.55)"} !important;
        border: 1px solid {"rgba(148,163,184,0.36)" if is_dark else "rgba(255,255,255,0.88)"} !important;
        border-radius: 12px !important;
        color: {active_theme["text"]} !important;
      }}
      [data-testid="stSelectbox"] span, [data-testid="stSelectbox"] div {{ color: {active_theme["text"]} !important; }}
      iframe {{
        width: 100% !important; border: none !important; border-radius: 14px !important; display: block !important;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)

CTRL_BRANCH_ALIASES = [
    "controlling staff name", "controling staff name", "controlling staff",
    "controlling branch", "controlling",
]
FINAL_TOUCH_ALIASES = [
    "final touching reporting date and time", "final touching date", "final touching",
    "final touch", "closed date", "closing date", "delivery date", "actual arrival date",
]
LATE_HRS_ALIASES = ["late hrs", "late hours", "delay hrs", "delay hours", "late"]
ALIAS: Dict[str, List[str]] = {
    "client": ["client", "client name", "customer", "party", "party name", "account"],
    "branch": [*CTRL_BRANCH_ALIASES, "branch name", "branch", "hub", "location"],
    "route": ["route", "route name", "lane", "corridor"],
    "from": ["from", "origin", "source", "loading point"],
    "to": ["to", "destination", "dest", "unloading point"],
    "vehicle": ["vehicle number", "vehicle no", "vehicle", "lorry no", "truck no"],
    "reason": ["delay reason", "reason", "remarks", "tracking remark", "remark"],
    "late_hrs": LATE_HRS_ALIASES,
    "final_touch": FINAL_TOUCH_ALIASES,
}
BLANK_MARKERS = {"", "-", "--", "na", "n/a", "nan", "none", "null", "nil"}
NOT_REPORTED_MARKERS = BLANK_MARKERS | {"0", "0.0", "00:00", "pending", "not reported", "in transit", "running", "open"}
DATE_RE = re.compile(r"\b\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b")
TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:am|pm)?\b", re.I)


def norm(s: object) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_.\-:(),/#\[\]]+", " ", str(s or "").strip().lower())).strip()


def find_key(keys: List[str], aliases: List[str]) -> Optional[str]:
    norm_keys = [(k, norm(k)) for k in keys]
    for a in aliases:
        for orig, nk in norm_keys:
            if nk == a or a in nk:
                return orig
    return None


def get_val(row: Dict[str, str], key: str) -> str:
    norm_keys = [(k, norm(k)) for k in row.keys()]
    for a in ALIAS.get(key, []):
        for orig, nk in norm_keys:
            if nk == a or a in nk:
                v = str(row.get(orig, "") or "").strip()
                if v:
                    return v
    return ""


def parse_late_hours(raw: str) -> float:
    s = str(raw or "").strip().lower()
    if not s or s in BLANK_MARKERS or s.startswith("-"):
        return 0.0
    m = re.search(r"(\d+):(\d{2})(?::(\d{2}))?", s)
    if m:
        return round(int(m.group(1)) + int(m.group(2)) / 60.0 + int(m.group(3) or 0) / 3600.0, 2)
    nums = re.findall(r"\d+(?:\.\d+)?", s.replace(",", ""))
    return round(float(nums[0]), 2) if nums else 0.0


def get_band(h: float) -> str:
    if h <= 0:
        return "समय पर"
    if h < 1:
        return "0-1 घंटे"
    if h < 2:
        return "1-2 घंटे"
    if h < 5:
        return "2-5 घंटे"
    if h < 10:
        return "5-10 घंटे"
    return "10 घंटे से अधिक"


def is_reported(raw: str) -> bool:
    s = str(raw or "").strip().lower()
    if s in NOT_REPORTED_MARKERS:
        return False
    return bool(DATE_RE.search(s) or TIME_RE.search(s))


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _rows_to_dicts(grid: List[List[str]]) -> List[Dict[str, str]]:
    if not grid:
        return []
    header_idx = 0
    for i, r in enumerate(grid[:25]):
        if sum(1 for c in r if str(c).strip()) >= 2:
            header_idx = i
            break
    headers = [re.sub(r"\s+", " ", str(h).strip()) or f"col_{i+1}" for i, h in enumerate(grid[header_idx])]
    out = []
    for r in grid[header_idx + 1:]:
        if any(str(c).strip() for c in r):
            out.append({h: (str(r[i]).strip() if i < len(r) else "") for i, h in enumerate(headers)})
    return out


class _HTMLTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.grid: List[List[str]] = []
        self._row: Optional[List[str]] = None
        self._cell: Optional[List[str]] = None

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t == "tr":
            self._row = []
        elif t in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif t == "tr" and self._row is not None and any(c.strip() for c in self._row):
            self.grid.append(self._row)
            self._row = None


def parse_xlsx_stdlib(data: bytes) -> List[Dict[str, str]]:
    rows_out: List[Dict[str, str]] = []
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        names = {n.replace("\\", "/").lower(): n for n in zf.namelist()}
        shared: List[str] = []
        if "xl/sharedstrings.xml" in names:
            for si in ET.fromstring(zf.read(names["xl/sharedstrings.xml"])):
                if _local_tag(si.tag) == "si":
                    shared.append("".join(t.text or "" for t in si.iter() if _local_tag(t.tag) == "t"))
        sheets = sorted(n for k, n in names.items() if k.startswith("xl/worksheets/") and k.endswith(".xml") and "/_rels/" not in k)
        for sname in sheets:
            grid = []
            for elem in ET.fromstring(zf.read(sname)).iter():
                if _local_tag(elem.tag) != "row":
                    continue
                vals = []
                for c in elem:
                    if _local_tag(c.tag) != "c":
                        continue
                    ctype = c.attrib.get("t", "")
                    if ctype == "inlineStr":
                        vals.append("".join(t.text or "" for t in c.iter() if _local_tag(t.tag) == "t"))
                    else:
                        v = next((sub.text for sub in c if _local_tag(sub.tag) == "v" and sub.text is not None), "")
                        if ctype == "s" and v.isdigit() and int(v) < len(shared):
                            vals.append(shared[int(v)])
                        else:
                            vals.append(v)
                if any(vals):
                    grid.append(vals)
            rows_out.extend(_rows_to_dicts(grid))
    return rows_out


def parse_uploaded_file(name: str, data: bytes) -> List[Dict[str, str]]:
    if not data:
        return []
    head = data[:4096].lower()
    if b"<table" in head or b"<tr" in head or b"<html" in head:
        p = _HTMLTableParser()
        p.feed(data.decode("utf-8", errors="ignore"))
        rows = _rows_to_dicts(p.grid)
        if rows:
            return rows
    if name.lower().endswith((".csv", ".tsv", ".txt")):
        text = data.decode("utf-8-sig", errors="ignore")
        delim = "\t" if text.count("\t") > text.count(",") else ","
        return _rows_to_dicts([list(r) for r in csv.reader(io.StringIO(text), delimiter=delim) if any(r)])
    if data[:2] == b"PK":
        try:
            rows = parse_xlsx_stdlib(data)
            if rows:
                return rows
        except Exception:
            pass
    try:
        import pandas as pd
        out = []
        for df in pd.read_excel(io.BytesIO(data), sheet_name=None, header=None, dtype=str).values():
            out.extend(_rows_to_dicts(df.fillna("").values.tolist()))
        if out:
            return out
    except Exception:
        pass
    return []


def clean_rows(raw: List[Dict[str, str]]) -> List[Dict[str, object]]:
    if not raw:
        return []
    keys = list(raw[0].keys())
    ft_key = find_key(keys, FINAL_TOUCH_ALIASES)
    branch_key = find_key(keys, CTRL_BRANCH_ALIASES)
    late_key = find_key(keys, LATE_HRS_ALIASES)
    cleaned = []
    for r in raw:
        ft_val = str(r.get(ft_key, "") if ft_key else "").strip()
        if ft_key and not is_reported(ft_val):
            continue
        frm, to = get_val(r, "from"), get_val(r, "to")
        route = get_val(r, "route") or (f"{frm} → {to}" if (frm or to) else "अज्ञात")
        reason = get_val(r, "reason")
        late_hrs = parse_late_hours(str(r.get(late_key, "") if late_key else "") or get_val(r, "late_hrs"))
        cleaned.append({
            "client": shorten_client(get_val(r, "client")),
            "branch": (str(r.get(branch_key, "") if branch_key else "").strip() or get_val(r, "branch") or "अज्ञात"),
            "route": route,
            "vehicle": get_val(r, "vehicle") or "-",
            "ft_date": ft_val or "-",
            "late_hrs": late_hrs,
            "band": get_band(late_hrs),
            "delayed": late_hrs > 0,
            "reason": reason or "-",
            "category": classify_remark(reason) if late_hrs > 0 else "समय पर",
        })
    return cleaned


col_l, _, col_r = st.columns([1, 7, 2])
with col_l:
    with st.popover("📂"):
        st.caption("केवल क्लोज़्ड ट्रिप। ब्रांच = कंट्रोलिंग स्टाफ़ का नाम।")
        files = st.file_uploader("Excel / CSV अपलोड करें", type=["xlsx", "xls", "csv", "tsv"], accept_multiple_files=True)
        if files:
            rows, errs = [], []
            for f in files:
                raw = parse_uploaded_file(f.name, f.getvalue())
                if not raw:
                    errs.append(f"{f.name}: पढ़ने योग्य डेटा नहीं मिला।")
                else:
                    rows.extend(clean_rows(raw))
            st.session_state["fleet_rows"] = rows
            st.session_state["upload_errors"] = errs
            st.session_state["daily_brief"] = build_daily_brief(rows)
            st.session_state["elevenlabs_audio"] = None
        if st.session_state["upload_errors"]:
            st.error(" | ".join(st.session_state["upload_errors"]))
        if st.button("🗑 फ़ाइल हटाएँ"):
            st.session_state["fleet_rows"] = []
            st.session_state["upload_errors"] = []
            st.session_state["daily_brief"] = ""
            st.session_state["elevenlabs_audio"] = None
            st.rerun()

with col_r:
    chosen = st.selectbox("थीम", list(THEMES.keys()), index=list(THEMES.keys()).index(st.session_state["dashboard_theme"]), label_visibility="collapsed")
    if chosen != st.session_state["dashboard_theme"]:
        st.session_state["dashboard_theme"] = chosen
        st.rerun()

brief_text = st.session_state["daily_brief"] or build_daily_brief(st.session_state["fleet_rows"])

with st.expander("🎙️ ElevenLabs आवाज़ (कस्टम Voice ID)", expanded=False):
    default_vid = os.getenv("ELEVENLABS_VOICE_ID", "")
    voice_id_input = st.text_input("ElevenLabs Voice ID", value=default_vid, placeholder="यहाँ Voice ID पेस्ट करें")
    c_gen, c_play = st.columns([1, 3])
    with c_gen:
        if st.button("🔊 ऑडियो बनाएँ"):
            audio_bytes = synthesize_elevenlabs_audio(brief_text, voice_id=voice_id_input)
            if audio_bytes:
                st.session_state["elevenlabs_audio"] = audio_bytes
                st.success("ऑडियो तैयार है।")
            else:
                st.warning("ElevenLabs की/Voice ID नहीं मिली या कोटा समाप्त है; नीचे ब्राउज़र वॉइस काम करेगी।")
    with c_play:
        if st.session_state.get("elevenlabs_audio"):
            st.audio(st.session_state["elevenlabs_audio"], format="audio/mpeg")

rows_json = json.dumps(st.session_state["fleet_rows"], ensure_ascii=False)
brief_json = json.dumps(brief_text, ensure_ascii=False)

html = f"""
<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8" />
<style>
  :root {{
    --text: {active_theme["text"]}; --card: {active_theme["card"]}; --border: {active_theme["card_border"]};
    --muted: {active_theme["muted"]}; --accent: {active_theme["accent"]}; --sidebar: {active_theme["sidebar"]};
    --sidebar-text: {active_theme["sidebar_text"]};
  }}
  * {{ box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }}
  body {{ margin: 0; background: transparent; color: var(--text); display: flex; min-height: 780px; }}
  .sidebar {{ width: 220px; background: var(--sidebar); color: var(--sidebar-text); padding: 18px 12px; border-radius: 14px 0 0 14px; display: flex; flex-direction: column; gap: 8px; }}
  .nav-btn {{ padding: 11px 12px; border-radius: 10px; border: none; background: transparent; color: var(--sidebar-text); cursor: pointer; text-align: left; font-weight: 600; transition: transform 0.65s cubic-bezier(0.16, 1, 0.3, 1), background 0.65s cubic-bezier(0.16, 1, 0.3, 1); }}
  .nav-btn:hover {{ background: rgba(255,255,255,0.12); transform: translateX(6px); }}
  .nav-btn.active {{ background: linear-gradient(135deg, var(--accent), #0284c7); color: #fff; }}
  .main {{ flex: 1; padding: 18px 22px; overflow-x: auto; }}
  .card {{ background: var(--card); border: 1px solid var(--border); backdrop-filter: blur(18px); border-radius: 14px; padding: 16px; margin-bottom: 14px; }}
  .section {{ display: none; }}
  .section.active {{ display: block; }}
  @keyframes slowMotionEnter {{
    0% {{ opacity: 0; transform: translateY(24px) scale(0.985); filter: blur(5px); }}
    100% {{ opacity: 1; transform: translateY(0) scale(1); filter: blur(0); }}
  }}
  .page-enter {{ animation: slowMotionEnter 0.85s cubic-bezier(0.16, 1, 0.3, 1) forwards; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid rgba(148,163,184,0.22); text-align: left; }}
  pre {{ white-space: pre-wrap; margin: 0; font-size: 13px; line-height: 1.6; }}
  .voice-bar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }}
  .v-btn {{ padding: 8px 14px; border-radius: 9px; border: none; background: var(--accent); color: #fff; cursor: pointer; font-weight: 700; font-size: 12.5px; }}
  .v-btn.mic {{ background: #dc2626; }}
  .v-btn.sec {{ background: rgba(255,255,255,0.82); color: #0f172a; border: 1px solid rgba(148,163,184,0.5); }}
  select.v-lang {{ padding: 7px 10px; border-radius: 9px; border: 1px solid rgba(148,163,184,0.5); background: rgba(255,255,255,0.9); color: #0f172a; font-weight: 600; }}
  .chat-box {{ margin-top: 12px; padding: 12px; border-radius: 10px; background: rgba(255,255,255,0.55); border: 1px solid rgba(148,163,184,0.35); }}
</style>
</head>
<body>
  <div class="sidebar">
    <div style="font-weight:800;font-size:17px;padding:6px 10px 14px;">🚛 फ़्लीट एजेंट</div>
    <button class="nav-btn active" onclick="openTab('overview', this)">📊 अवलोकन</button>
    <button class="nav-btn" onclick="openTab('branch', this)">🏢 ब्रांच अनुसार</button>
    <button class="nav-btn" onclick="openTab('client', this)">🤝 क्लाइंट अनुसार</button>
    <button class="nav-btn" onclick="openTab('brief', this)">✨ दैनिक ब्रीफ़</button>
  </div>
  <div class="main">
    <div class="card">
      <div class="voice-bar">
        <strong style="margin-right:auto;">🎤 लाइव वॉयस एजेंट (आपकी बात सुनकर जवाब देगा)</strong>
        <select id="voiceLang" class="v-lang">
          <option value="hi-IN" selected>हिंदी (भारत)</option>
          <option value="en-IN">अंग्रेज़ी (भारत)</option>
        </select>
        <button class="v-btn mic" onclick="startListening()">🎙️ बोलें (सुनें)</button>
        <button class="v-btn sec" onclick="stopSpeak()">⏹ रोकें</button>
      </div>
      <div style="display:flex;gap:8px;">
        <input id="cmdInput" type="text" placeholder="जैसे: 'ब्रांच रिपोर्ट', 'DHL', 'ब्रीफ़ सुनाओ', या किसी नाम/गाड़ी का नंबर..." style="flex:1;padding:9px 12px;border-radius:9px;border:1px solid rgba(148,163,184,0.5);background:rgba(255,255,255,0.92);color:#0f172a;" />
        <button class="v-btn" onclick="handleQuery(document.getElementById('cmdInput').value)">पूछें</button>
      </div>
      <div class="chat-box">
        <div id="heard_box" style="font-size:12.5px;color:var(--muted);margin-bottom:4px;">आपने कहा: —</div>
        <div id="reply_box" style="font-size:13.5px;font-weight:600;">तैयार हूँ। माइक दबाएँ या कोई सवाल पूछें।</div>
      </div>
    </div>

    <div id="overview" class="section active page-enter">
      <div class="card"><h3>कुल प्रदर्शन</h3><div id="t_all"></div></div>
    </div>
    <div id="branch" class="section">
      <div class="card"><h3>ब्रांच अनुसार रिपोर्ट</h3><div id="t_branch"></div></div>
    </div>
    <div id="client" class="section">
      <div class="card"><h3>क्लाइंट अनुसार रिपोर्ट</h3><div id="t_client"></div></div>
    </div>
    <div id="brief" class="section">
      <div class="card">
        <div class="voice-bar">
          <h3 style="margin:0;margin-right:auto;">दैनिक ऑपरेशन ब्रीफ़</h3>
          <button class="v-btn" onclick="speakText(BRIEF)">🔊 ब्रीफ़ सुनें</button>
        </div>
        <pre id="brief_box"></pre>
      </div>
    </div>
  </div>
<script>
  const ROWS = {rows_json};
  const BRIEF = {brief_json};
  let recognition = null;

  function speakText(txt) {{
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const clean = String(txt || '').replace(/\\s+/g, ' ').trim();
    if (!clean) return;
    const utter = new SpeechSynthesisUtterance(clean);
    const lang = document.getElementById('voiceLang')?.value || 'hi-IN';
    utter.lang = lang;
    const voices = window.speechSynthesis.getVoices();
    const matched = voices.find(v => v.lang && v.lang.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
    if (matched) utter.voice = matched;
    utter.rate = 0.98;
    window.speechSynthesis.speak(utter);
  }}

  function stopSpeak() {{
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    if (recognition) {{ try {{ recognition.stop(); }} catch(e) {{}} }}
  }}

  function startListening() {{
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    const replyEl = document.getElementById('reply_box');
    if (!SR) {{
      replyEl.textContent = 'इस ब्राउज़र में माइक स्पीच रिकग्निशन उपलब्ध नहीं है (Chrome/Edge इस्तेमाल करें)।';
      return;
    }}
    stopSpeak();
    recognition = new SR();
    recognition.lang = document.getElementById('voiceLang')?.value || 'hi-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    replyEl.textContent = 'सुन रहा हूँ... बोलिए।';
    recognition.onresult = (event) => {{
      const spoken = event.results[0][0].transcript || '';
      document.getElementById('heard_box').textContent = 'आपने कहा: ' + spoken;
      document.getElementById('cmdInput').value = spoken;
      handleQuery(spoken);
    }};
    recognition.onerror = (e) => {{
      replyEl.textContent = 'माइक एरर: ' + (e.error || 'अनुमति जाँचें');
    }};
    recognition.start();
  }}

  function handleQuery(qRaw) {{
    const q = String(qRaw || '').trim();
    const low = q.toLowerCase();
    const replyEl = document.getElementById('reply_box');
    if (!q) return;
    document.getElementById('heard_box').textContent = 'आपने कहा: ' + q;

    if (low.includes('brief') || low.includes('ब्रीफ') || low.includes('ब्रीफ़') || low.includes('summary') || low.includes('रिपोर्ट')) {{
      const btn = document.querySelectorAll('.nav-btn')[3];
      if (btn) openTab('brief', btn);
      replyEl.textContent = BRIEF;
      speakText(BRIEF);
      return;
    }}
    if (low.includes('branch') || low.includes('ब्रांच')) {{
      const btn = document.querySelectorAll('.nav-btn')[1];
      if (btn) openTab('branch', btn);
    }} else if (low.includes('client') || low.includes('क्लाइंट')) {{
      const btn = document.querySelectorAll('.nav-btn')[2];
      if (btn) openTab('client', btn);
    }}

    if (!ROWS.length) {{
      const msg = 'अभी कोई फ़ाइल अपलोड नहीं है। पहले ऊपर बाएँ 📂 से डेटा अपलोड करें।';
      replyEl.textContent = msg;
      speakText(msg);
      return;
    }}

    const matches = ROWS.filter(r =>
      String(r.branch || '').toLowerCase().includes(low) ||
      String(r.client || '').toLowerCase().includes(low) ||
      String(r.vehicle || '').toLowerCase().includes(low) ||
      String(r.route || '').toLowerCase().includes(low)
    );

    let answer = '';
    if (matches.length) {{
      const delayedCount = matches.filter(r => r.delayed).length;
      const sample = matches[0];
      answer = `${{q}} के लिए ${{matches.length}} ट्रिप मिलीं, जिनमें ${{delayedCount}} देर से हैं। उदाहरण: गाड़ी ${{sample.vehicle}}, ब्रांच ${{sample.branch}}, क्लाइंट ${{sample.client}}, देरी ${{sample.late_hrs}} घंटे।`;
    }} else {{
      answer = BRIEF;
    }}
    replyEl.textContent = answer;
    speakText(answer);
  }}

  function openTab(id, btn) {{
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.querySelectorAll('.section').forEach(s => s.classList.remove('active', 'page-enter'));
    const el = document.getElementById(id);
    el.classList.add('active'); void el.offsetWidth; el.classList.add('page-enter');
  }}

  function renderRows() {{
    const el = document.getElementById('t_all');
    if (!ROWS.length) return el.innerHTML = 'कोई डेटा अपलोड नहीं किया गया';
    el.innerHTML = '<table><thead><tr><th>गाड़ी</th><th>क्लाइंट</th><th>ब्रांच</th><th>रूट</th><th>देरी (घंटे)</th><th>श्रेणी</th></tr></thead><tbody>' +
      ROWS.slice(0,200).map(r => `<tr><td>${{r.vehicle}}</td><td>${{r.client}}</td><td>${{r.branch}}</td><td>${{r.route}}</td><td>${{r.late_hrs}}</td><td>${{r.category}}</td></tr>`).join('') + '</tbody></table>';
  }}

  function renderGroup(id, key) {{
    const el = document.getElementById(id);
    if (!ROWS.length) return el.innerHTML = 'कोई डेटा अपलोड नहीं किया गया';
    const m = {{}};
    ROWS.forEach(r => {{ const k = r[key] || 'अज्ञात'; m[k] = m[k] || {{t:0,d:0}}; m[k].t++; if (r.delayed) m[k].d++; }});
    el.innerHTML = '<table><thead><tr><th>नाम</th><th>कुल ट्रिप</th><th>देरी वाली</th></tr></thead><tbody>' +
      Object.entries(m).map(([k,v]) => `<tr><td>${{k}}</td><td>${{v.t}}</td><td>${{v.d}}</td></tr>`).join('') + '</tbody></table>';
  }}

  document.getElementById('brief_box').textContent = BRIEF;
  renderRows(); renderGroup('t_branch', 'branch'); renderGroup('t_client', 'client');
</script>
</body>
</html>
"""

components.html(html, height=820, scrolling=True)
