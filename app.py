import io

import pandas as pd
import streamlit as st

from llm_client import LLMError
from pipeline import run_pipeline

st.set_page_config(page_title="Impact Reporting Prototype", page_icon="📋", layout="centered")

st.title("📋 Impact Reporting Prototype")
st.caption(
    "AI Changemaker Cohort 2 — Option 1 · Turns scattered WhatsApp updates + spreadsheets "
    "into a 1-page programme report. All data below is synthetic / fictional."
)

with st.expander("What this does and why it's safe to trust", expanded=False):
    st.markdown(
        "- Two separate AI calls: one **extracts** facts, one **writes** the report from "
        "only those extracted facts — the writer never sees the raw noisy text.\n"
        "- Anything not backed by the data is explicitly flagged, not quietly dropped or guessed.\n"
        "- This demo uses made-up data for a fictional NGO. No real people's information is used."
    )

st.subheader("1. Provide input data")

use_sample = st.checkbox("Use the built-in synthetic sample data", value=True)

if use_sample:
    attendance_df = pd.read_csv("data/attendance.csv")
    reading_df = pd.read_csv("data/reading_levels.csv")
    with open("data/whatsapp_updates.txt") as f:
        raw_text = f.read()
    st.success(f"Loaded sample data: {len(attendance_df)} attendance rows, {len(reading_df)} child records, "
               f"{len(raw_text.splitlines())} field updates.")
else:
    attendance_file = st.file_uploader(
        "Attendance CSV (date, centre, sessions_held, children_present) — optional",
        type="csv",
    )
    reading_file = st.file_uploader(
        "Reading-level CSV (child_id, centre, baseline_score, latest_score) — optional",
        type="csv",
    )
    raw_text = st.text_area("Paste WhatsApp-style field updates", height=200)
    attendance_df = pd.read_csv(attendance_file) if attendance_file else None
    reading_df = pd.read_csv(reading_file) if reading_file else None
    if attendance_df is None and reading_df is None:
        st.info(
            "No CSVs uploaded — the report will be based only on the field-updates text, "
            "and the model will be told not to invent any numbers."
        )

st.subheader("2. Generate the report")

if st.button("Generate 1-page report", type="primary"):
    if not raw_text:
        st.error("Please paste the field updates text (or tick the sample-data box). CSVs are optional.")
    else:
        try:
            with st.spinner("Extracting facts, checking for gaps, writing the report..."):
                report_md, structured, csv_summary = run_pipeline(raw_text, attendance_df, reading_df)

            st.subheader("📄 Report")
            st.markdown(report_md)

            st.download_button(
                "Download report (.md)",
                data=report_md,
                file_name="programme_report.md",
                mime="text/markdown",
            )

            with st.expander("Debug: numeric summary fed to the model"):
                st.text(csv_summary)
            with st.expander("Debug: structured extraction (what the writer step actually saw)"):
                st.json(structured)

        except LLMError as e:
            st.error(f"LLM error: {e}")
            st.info("Check your .env file has a valid GROQ_API_KEY or GEMINI_API_KEY set, "
                    "matching LLM_PROVIDER.")

st.divider()
st.caption("Built for AI Changemaker Cohort 2, Option 1 — Impact reporting.")
