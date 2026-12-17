"""
Generates synthetic data for a fictional NGO: "Pune After-School Reading Clubs".
Everything here is made up for demo purposes — no real people, no real NGO.

Run: python data/generate_data.py
Creates (in this data/ folder):
  - attendance.csv
  - reading_levels.csv
  - whatsapp_updates.txt
"""
import csv
import random
from datetime import date, timedelta

random.seed(7)  # reproducible fake data

CENTRES = [f"Centre {i}" for i in range(1, 9)]  # 8 centres
START = date(2026, 10, 1)
WEEKS = 8  # two months of weekly sessions

# ---------------------------------------------------------------------------
# 1) Attendance CSV: date, centre, sessions_held, children_present
# ---------------------------------------------------------------------------
attendance_rows = []
for week in range(WEEKS):
    session_date = START + timedelta(weeks=week)
    for centre in CENTRES:
        # Deliberate gap: Centre 4 has no data for week 5 (reported outage / missed upload)
        if centre == "Centre 4" and week == 4:
            continue
        sessions_held = 1
        base = random.randint(18, 26)
        children_present = max(5, base - random.randint(0, 6))
        attendance_rows.append(
            {
                "date": session_date.isoformat(),
                "centre": centre,
                "sessions_held": sessions_held,
                "children_present": children_present,
            }
        )

with open("data/attendance.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["date", "centre", "sessions_held", "children_present"])
    writer.writeheader()
    writer.writerows(attendance_rows)

# ---------------------------------------------------------------------------
# 2) Reading-level CSV: child_id, centre, baseline_score, latest_score
#    (fictional 0-100 reading assessment score, made up for this demo)
# ---------------------------------------------------------------------------
reading_rows = []
child_num = 1
for centre in CENTRES:
    n_children = random.randint(20, 28)
    for _ in range(n_children):
        baseline = random.randint(30, 55)
        # most children improve a little, a few a lot, a few not at all
        delta = random.choice([0, 2, 4, 6, 8, 10, 12, -2])
        latest = max(0, min(100, baseline + delta))
        reading_rows.append(
            {
                "child_id": f"C{child_num:04d}",
                "centre": centre,
                "baseline_score": baseline,
                "latest_score": latest,
            }
        )
        child_num += 1

with open("data/reading_levels.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["child_id", "centre", "baseline_score", "latest_score"])
    writer.writeheader()
    writer.writerows(reading_rows)

# ---------------------------------------------------------------------------
# 3) WhatsApp-style field updates: noisy, realistic, a mix of signal and chatter
# ---------------------------------------------------------------------------
updates = [
    "[05/10, 9:14 am] Priya (Centre 2): Good morning all, starting session a bit late today, auto drivers on strike",
    "[05/10, 11:02 am] Priya (Centre 2): session done, kids loved the new storybook set, attendance was great today",
    "[08/10, 4:30 pm] Ramesh (Centre 4): we ran out of level-2 books at centre 4, need restock before next week pls",
    "[12/10, 10:05 am] Anita (Centre 1): parent-teacher meet went well, 2 new enrolments confirmed",
    "[14/10, 2:00 pm] Ramesh (Centre 4): still waiting on book restock, using photocopies for now",
    "[19/10, 9:00 am] Priya (Centre 2): good session, one child moved up a full reading level this month!",
    "[21/10, 6:45 pm] Anita (Centre 1): team meeting tomorrow 10am, pls confirm attendance",
    "[26/10, 3:20 pm] Suresh (Centre 6): centre 6 roof leaking in the back room, shifted class to the hall",
    "[28/10, 9:30 am] Ramesh (Centre 4): sorry missed uploading attendance for this week, will share by eod",
    "[02/11, 11:10 am] Priya (Centre 2): lovely feedback from 3 parents this week, sharing in person at review",
    "[05/11, 4:00 pm] Suresh (Centre 6): roof fixed, back to normal schedule from monday",
    "[09/11, 10:45 am] Anita (Centre 1): noticing some kids struggling with level 3 passages, may need smaller groups",
    "[14/11, 1:15 pm] Ramesh (Centre 4): books finally arrived, big thank you to the team",
    "[18/11, 9:05 am] Priya (Centre 2): happy to report strong turnout again this week",
    "[21/11, 5:40 pm] Suresh (Centre 6): good evening everyone, hope the week went well for all centres",
]

with open("data/whatsapp_updates.txt", "w") as f:
    f.write("\n".join(updates))

print(f"Wrote {len(attendance_rows)} attendance rows, {len(reading_rows)} reading-level rows, "
      f"and {len(updates)} WhatsApp-style updates to data/")
