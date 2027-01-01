import streamlit as st
from agent import build_daily_brief, classify_remark, shorten_client

st.set_page_config(page_title="Fleet Ops Agent", layout="wide")
st.title("Fleet Ops Agent")

files = st.file_uploader("Upload Excel / CSV", type=["xlsx", "xls", "csv"], accept_multiple_files=True)
if files:
    st.success(f"{len(files)} file(s) uploaded.")
    st.text(build_daily_brief([{"branch": "Delhi", "delayed": True}]))
