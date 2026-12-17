"""
The guardrailed core: raw messy input -> structured extraction -> gap
validation -> 1-page report. Two separate LLM calls on purpose (see the
roadmap doc): the synthesis step only ever sees the validated JSON, never
the raw noisy text, so it can't quietly invent a number.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd

from llm_client import call_llm, call_llm_json

EXTRACTION_SYSTEM_PROMPT = """You are an information-extraction assistant for an NGO programme report.
You will be given raw, informal field updates (WhatsApp-style messages) and a short summary of
numeric data already computed from spreadsheets.

Extract ONLY what is actually stated or supported by the numeric summary. Do not infer, estimate,
or invent anything. Return valid JSON with exactly this shape:

{
  "activities": [ "short factual statement about something that happened or was done", ... ],
  "reach": { "narrative": "1-2 sentence summary of who/how many were reached, using ONLY the numeric summary provided" },
  "outcomes": [ "short factual statement about a change or result, only if directly supported by a number" ],
  "issues_or_gaps": [ "operational issue or missing-data gap mentioned in the updates" ],
  "unsupported_claims": [ "a statement that a result/outcome/impact happened or improved, with no number behind it" ]
}

Important distinction between "activities" and "unsupported_claims":
- "activities" = concrete events or actions that occurred (a session was held, a child enrolled,
  a meeting happened, a parent asked a question, a book arrived). These belong in "activities"
  EVEN WITH NO NUMBER ATTACHED — doing a thing is not a claim about its impact, so it needs no
  numeric backing to be a legitimate activity.
- "unsupported_claims" = ONLY statements that assert a result, change, improvement, or impact
  (e.g. "levels improved a lot", "she finally read on her own", "huge progress this month") where
  that specific assertion has no number in the numeric summary to back it up.
A routine event is never an unsupported claim just because it lacks a number. Only impact/outcome
language without numeric backing goes in "unsupported_claims".

If a category has nothing to put in it, return an empty list. Never pad a list with a generic
sentence just to fill it."""

SYNTHESIS_SYSTEM_PROMPT = """You write a 1-page programme update for a busy, non-technical NGO
programme manager, based ONLY on the structured JSON you are given below. You must NOT use any
outside knowledge or invent any number, name, or result that is not present in that JSON.

Rules:
- If a section has no data, write "Not available in the data provided for this period." instead
  of guessing or skipping it silently.
- Keep it to roughly 300-400 words, in plain language, no jargon.
- Use these headings exactly, in this order: Summary, Activities, Reach, Outcomes, Issues & Gaps,
  Flagged (unsupported) claims.
- The Flagged section must list anything in `unsupported_claims` plainly, so a reader knows it
  was mentioned but is not backed by data.

Output plain Markdown, nothing else."""


def summarize_csvs(
    attendance_df: Optional[pd.DataFrame], reading_df: Optional[pd.DataFrame]
) -> str:
    """Turns the raw CSVs into a short numeric summary the LLM can cite from directly.
    Either or both CSVs are optional — a missing one just means less numeric grounding,
    not a blocked run (the extraction/synthesis prompts already know to say "not available"
    for anything they have no numbers for)."""
    if attendance_df is None and reading_df is None:
        return "No numeric data (CSVs) provided for this run — base everything only on the field updates text, and do not invent any numbers."

    lines = []

    if attendance_df is None:
        lines.append("No attendance CSV provided.")
    else:
        lines.extend(_summarize_attendance(attendance_df))

    if reading_df is None:
        lines.append("No reading-level CSV provided.")
    else:
        lines.extend(_summarize_reading(reading_df))

    return "\n".join(lines)


def _summarize_attendance(attendance_df: pd.DataFrame) -> list[str]:
    total_sessions = int(attendance_df["sessions_held"].sum())
    total_children_present = int(attendance_df["children_present"].sum())
    centres = sorted(attendance_df["centre"].unique())
    weeks_covered = attendance_df["date"].nunique()

    missing_combos = []
    all_centres = set(centres)
    for wk, group in attendance_df.groupby("date"):
        missing = all_centres - set(group["centre"])
        for c in missing:
            missing_combos.append(f"{c} on {wk}")

    lines = [
        f"Centres active: {len(centres)} ({', '.join(centres)})",
        f"Session dates covered: {weeks_covered}",
        f"Total sessions held: {total_sessions}",
        f"Total attendance (sum across sessions): {total_children_present}",
    ]
    if missing_combos:
        lines.append(f"Missing attendance records: {', '.join(missing_combos)}")
    return lines


def _summarize_reading(reading_df: pd.DataFrame) -> list[str]:
    reading_summary = (
        reading_df.assign(delta=reading_df["latest_score"] - reading_df["baseline_score"])
        .groupby("centre")["delta"]
        .mean()
        .round(1)
        .to_dict()
    )
    return [f"Average reading-score change by centre: {reading_summary}"]


def extract_structured(raw_text: str, csv_summary: str) -> dict:
    user_prompt = (
        f"NUMERIC SUMMARY (from spreadsheets):\n{csv_summary}\n\n"
        f"RAW FIELD UPDATES:\n{raw_text}\n\n"
        "Extract the JSON now."
    )
    return call_llm_json(EXTRACTION_SYSTEM_PROMPT, user_prompt)


def validate_and_flag_gaps(structured: dict, csv_summary: str) -> dict:
    """Plain-Python safety net on top of the LLM's own extraction: makes sure
    missing data is explicitly flagged even if the model didn't catch it."""
    structured = dict(structured)  # don't mutate caller's object
    issues = list(structured.get("issues_or_gaps", []))

    if "Missing attendance records" in csv_summary:
        gap_line = next(
            (line for line in csv_summary.splitlines() if line.startswith("Missing attendance")),
            None,
        )
        if gap_line and not any("missing" in i.lower() for i in issues):
            issues.append(gap_line)

    for key in ("activities", "reach", "outcomes", "issues_or_gaps", "unsupported_claims"):
        structured.setdefault(key, [] if key != "reach" else {"narrative": ""})

    structured["issues_or_gaps"] = issues
    return structured


def synthesize_report(structured: dict) -> str:
    import json as _json

    user_prompt = f"STRUCTURED DATA:\n{_json.dumps(structured, indent=2)}\n\nWrite the 1-page report now."
    return call_llm(SYNTHESIS_SYSTEM_PROMPT, user_prompt, json_mode=False)


def run_pipeline(
    raw_text: str,
    attendance_df: Optional[pd.DataFrame],
    reading_df: Optional[pd.DataFrame],
) -> tuple[str, dict, str]:
    """Returns (report_markdown, structured_json, csv_summary) for display/debugging.
    Both CSVs are optional — only raw_text (the field updates) is required."""
    csv_summary = summarize_csvs(attendance_df, reading_df)
    structured = extract_structured(raw_text, csv_summary)
    structured = validate_and_flag_gaps(structured, csv_summary)
    report_md = synthesize_report(structured)
    return report_md, structured, csv_summary