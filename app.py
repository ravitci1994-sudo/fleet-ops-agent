import io
import os
import requests
import pandas as pd
import streamlit as st

# --- Page Config ---
st.set_page_config(
    page_title="Fleet Ops Agent",
    page_icon="🚚",
    layout="wide",
)

# --- Helper Functions (Self-Contained: No ImportError) ---
def shorten_client(name: str) -> str:
    low = str(name or "").lower()
    if "busybees" in low:
        return "Busybees"
    if "dhl" in low:
        return "DHL"
    if "trackon" in low:
        return "Trackon"
    cleaned = str(name or "अज्ञात").strip()
    return cleaned if cleaned and cleaned.lower() != "nan" else "अज्ञात"


def classify_remark(remark: str) -> str:
    txt = str(remark or "").strip().lower()
    if not txt or txt == "nan":
        return "No Remark"
    if any(k in txt for k in ["breakdown", "bd", "puncture", "tyre", "tire", "accident", "mechanic"]):
        return "Breakdown / Mechanical"
    if any(k in txt for k in ["delay", "late", "jam", "traffic", "rain", "weather", "hold", "no entry"]):
        return "Transit Delay"
    if any(k in txt for k in ["loading", "unloading", "dock", "weight", "material", "dispatch"]):
        return "Loading / Unloading Delay"
    if any(k in txt for k in ["gps", "offline", "device", "network", "tracking"]):
        return "GPS / Tracking Issue"
    if any(k in txt for k in ["on time", "ontime", "ok", "reached", "delivered", "clear", "normal"]):
        return "On Time / Normal"
    return "Other Issue"


def build_daily_brief(df: pd.DataFrame, client_col: str, remark_col: str) -> str:
    total = len(df)
    issue_df = df[df["Issue_Category"] != "On Time / Normal"]
    issue_count = len(issue_df)
    on_time_count = total - issue_count
    on_time_pct = (on_time_count / total * 100) if total else 0.0

    top_issues = (
        issue_df["Issue_Category"].value_counts().head(3).to_dict()
        if not issue_df.empty
        else {}
    )
    top_clients = (
        issue_df["Client_Short"].value_counts().head(3).to_dict()
        if not issue_df.empty
        else {}
    )

    lines = [
        f"Namaste Team, aaj ka Fleet Operations Daily Brief:",
        f"Total movements: {total}. On-Time: {on_time_count} ({on_time_pct:.1f}%). Issues/Delays: {issue_count}.",
    ]
    if top_issues:
        issue_str = ", ".join([f"{k}: {v}" for k, v in top_issues.items()])
        lines.append(f"Main issue categories: {issue_str}.")
    if top_clients:
        client_str = ", ".join([f"{k}: {v}" for k, v in top_clients.items()])
        lines.append(f"Most impacted clients: {client_str}.")
    lines.append("Kripya pending aur breakdown vehicles par turant action lein.")
    return "\n".join(lines)


def synthesize_elevenlabs_audio(text: str, api_key: str, voice_id: str) -> bytes | None:
    if not api_key or not text.strip():
        return None
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": api_key.strip(),
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    response = requests.post(url, json=payload, headers=headers, timeout=30)
    response.raise_for_status()
    return response.content


# --- Sidebar Settings ---
st.sidebar.header("⚙️ Settings")
default_api_key = st.secrets.get("ELEVENLABS_API_KEY", "") if hasattr(st, "secrets") else ""
default_voice_id = st.secrets.get("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM") if hasattr(st, "secrets") else "21m00Tcm4TlvDq8ikWAM"

eleven_api_key = st.sidebar.text_input("ElevenLabs API Key", value=default_api_key, type="password")
eleven_voice_id = st.sidebar.text_input("ElevenLabs Voice ID", value=default_voice_id)

# --- Main UI ---
st.title("🚚 Fleet Ops Agent")
st.caption("Upload operational Excel/CSV report to audit remarks, summarize issues, and generate daily voice briefings.")

uploaded_file = st.file_uploader("Upload Fleet Report (.xlsx, .xls, .csv)", type=["xlsx", "xls", "csv"])

if uploaded_file is None:
    st.info("Start karne ke liye upar apni Excel ya CSV report upload karein.")
    st.stop()

# --- Read File ---
try:
    if uploaded_file.name.lower().endswith(".csv"):
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_excel(uploaded_file)
except Exception as e:
    st.error(f"File read karne mein error aaya: {e}")
    st.stop()

if df.empty:
    st.warning("Uploaded file khali hai.")
    st.stop()

cols = list(df.columns)

# Auto-detect Client & Remark columns
def guess_col(columns, keywords):
    for c in columns:
        low = str(c).lower()
        if any(k in low for k in keywords):
            return c
    return columns[0]

c1, c2 = st.columns(2)
with c1:
    client_col = st.selectbox(
        "Client Column select karein",
        cols,
        index=cols.index(guess_col(cols, ["client", "customer", "party", "account"])),
    )
with c2:
    remark_col = st.selectbox(
        "Remark / Status Column select karein",
        cols,
        index=cols.index(guess_col(cols, ["remark", "status", "reason", "comment", "delay"])),
    )

# --- Process Data ---
work_df = df.copy()
work_df["Client_Short"] = work_df[client_col].apply(shorten_client)
work_df["Issue_Category"] = work_df[remark_col].apply(classify_remark)

# --- Summary Table (Grand Total on Top) ---
st.subheader("📊 Client vs Issue Summary")
pivot = pd.pivot_table(
    work_df,
    index="Client_Short",
    columns="Issue_Category",
    aggfunc="size",
    fill_value=0,
)
pivot["Total"] = pivot.sum(axis=1)
pivot = pivot.sort_values("Total", ascending=False)

grand_total = pd.DataFrame([pivot.sum(axis=0)], index=["Grand Total"])
summary_table = pd.concat([grand_total, pivot])
st.dataframe(summary_table, use_container_width=True)

# --- Daily Brief & Audio ---
st.subheader("📝 Daily Ops Brief")
brief_text = build_daily_brief(work_df, client_col, remark_col)
edited_brief = st.text_area("WhatsApp / Voice Brief (Edit kar sakte hain)", value=brief_text, height=160)

col_btn1, col_btn2 = st.columns([1, 3])
with col_btn1:
    if st.button("🔊 Generate Voice Brief", type="primary"):
        if not eleven_api_key:
            st.warning("Sidebar mein ElevenLabs API Key daalein.")
        else:
            with st.spinner("Audio generate ho raha hai..."):
                try:
                    audio_bytes = synthesize_elevenlabs_audio(edited_brief, eleven_api_key, eleven_voice_id)
                    if audio_bytes:
                        st.audio(audio_bytes, format="audio/mp3")
                        st.download_button(
                            "⬇️ Download MP3",
                            data=audio_bytes,
                            file_name="fleet_daily_brief.mp3",
                            mime="audio/mpeg",
                        )
                except Exception as e:
                    st.error(f"ElevenLabs Error: {e}")

# --- Raw Data Drill-Down ---
st.subheader("🔍 Raw Data Drill-Down")
f1, f2 = st.columns(2)
with f1:
    selected_clients = st.multiselect("Filter by Client", sorted(work_df["Client_Short"].unique()))
with f2:
    selected_issues = st.multiselect("Filter by Issue Category", sorted(work_df["Issue_Category"].unique()))

filtered_df = work_df.copy()
if selected_clients:
    filtered_df = filtered_df[filtered_df["Client_Short"].isin(selected_clients)]
if selected_issues:
    filtered_df = filtered_df[filtered_df["Issue_Category"].isin(selected_issues)]

st.dataframe(filtered_df, use_container_width=True)
