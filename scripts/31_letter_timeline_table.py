# =============================================================
# Script: 31_letter_timeline_table.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: One summary table of the timeline behind the 214 column 5 warning
#          letters: inspection start -> inspection end (Form 483 to the firm)
#          -> warning letter -> firm 8-K -> FDA posting (day 0) -> close-out.
#          Shows how long the firm knows about the problem before the public
#          does (the anticipation window), overall and by year. Descriptive
#          only: no stock returns needed. Adds the tab "Timeline summary" to
#          the warning letter summary file and a row to its "How the data was
#          pulled" tab.
# Inputs:  data/processed/letter_event_dates_column5_<latest>.csv (script 24,
#          rebuilt 2026-11-29 on scripts 28 and 29)
# Outputs: tab "Timeline summary" in data/processed/warning_letters_summary_by_year_2026-09-27.xlsx
#          data/processed/letter_timeline_summary_<date>.csv
# =============================================================
import datetime as dt
import glob
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
SUMMARY = PROC / "warning_letters_summary_by_year_2026-09-27.xlsx"
TAB = "Timeline summary"
STAMP = dt.date.today().isoformat()

src = sorted(glob.glob(str(PROC / "letter_event_dates_column5_*.csv")))[-1]
E = pd.read_csv(src, dtype=str)
for c in ["letter_date", "fda_issue_date", "k8_date", "post_date", "insp_start", "insp_end", "closeout_date"]:
    E[c] = pd.to_datetime(E[c], errors="coerce")
E["post_upper_bound"] = pd.to_numeric(E.post_upper_bound).fillna(0).astype(int)
# the letter's date: FDA's own issue date where the Dashboard date belongs to a later
# letter in the case (Ocular Therapeutix 564663), else the Dashboard date
E["letter"] = E[["letter_date", "fda_issue_date"]].min(axis=1)
E["year"] = E.letter_date.dt.year
E["closeout_na"] = E.closeout_status.fillna("").str.startswith("not applicable")

STEPS = [
    ("1. Inspection length: start to end", "insp_start", "insp_end",
     "Start read from the letter's text; end from the FDA Dashboard"),
    ("2. Inspection end (Form 483 handed to the firm) to warning letter", "insp_end", "letter",
     "The firm has FDA's observations in writing; FDA decides whether to escalate"),
    ("3. Warning letter to firm's 8-K", "letter", "k8_date",
     "Only letters with an 8-K that mentions the letter (8-Ks searched for 161 of 214 letters)"),
    ("4. Warning letter to FDA posting (day 0)", "letter", "post_date",
     "The firm has the letter; the public does not yet"),
    ("5. Inspection end to FDA posting (day 0): the anticipation window", "insp_end", "post_date",
     "How long the firm knows about the problems before the public can read the letter"),
    ("6. Inspection start to FDA posting (day 0)", "insp_start", "post_date",
     "From the first day FDA investigators are on site"),
    ("7. Warning letter to close-out letter", "letter", "closeout_date",
     "Letters closed out only (FDA issues close-outs for letters from September 1, 2009)"),
]


def stats(d):
    d = d.dropna()
    if d.empty:
        return dict(n=0, p25=None, median=None, p75=None, mean=None, min=None, max=None)
    return dict(n=int(len(d)), p25=round(d.quantile(.25)), median=round(d.median(), 1), p75=round(d.quantile(.75)),
                mean=round(d.mean()), min=int(d.min()), max=int(d.max()))


rows = []
for label, a, b, note in STEPS:
    days = (E[b] - E[a]).dt.days
    rows.append(dict(step=label, **stats(days), note=note))
A = pd.DataFrame(rows)

# by year
by = []
for y, g in E.groupby("year"):
    ie_l = (g.letter - g.insp_end).dt.days
    l_p = (g.post_date - g.letter).dt.days
    ie_p = (g.post_date - g.insp_end).dt.days
    l_c = (g.closeout_date - g.letter).dt.days
    elig = g[~g.closeout_na]
    by.append({"Year (letter, Dashboard date)": int(y), "Letters": len(g), "With day 0": int(g.post_date.notna().sum()),
               "With inspection end": int(g.insp_end.notna().sum()),
               "Median days, inspection end to letter": ie_l.median(), "Median days, letter to day 0": l_p.median(),
               "Median days, inspection end to day 0": ie_p.median(),
               "Letters eligible for a close-out": len(elig), "Closed out (found)": int(elig.closeout_date.notna().sum()),
               "Median days, letter to close-out": l_c.median()})
Y = pd.DataFrame(by)
tot = {"Year (letter, Dashboard date)": "All years", "Letters": len(E), "With day 0": int(E.post_date.notna().sum()),
       "With inspection end": int(E.insp_end.notna().sum()),
       "Median days, inspection end to letter": (E.letter - E.insp_end).dt.days.median(),
       "Median days, letter to day 0": (E.post_date - E.letter).dt.days.median(),
       "Median days, inspection end to day 0": (E.post_date - E.insp_end).dt.days.median(),
       "Letters eligible for a close-out": int((~E.closeout_na).sum()),
       "Closed out (found)": int(E[~E.closeout_na].closeout_date.notna().sum()),
       "Median days, letter to close-out": (E.closeout_date - E.letter).dt.days.median()}
Y = pd.concat([Y, pd.DataFrame([tot])], ignore_index=True)

# who makes the letter public first
k = E[E.k8_date.notna() & E.post_date.notna()]
first = {"Firm's 8-K before FDA posting": int((k.k8_date < k.post_date).sum()),
         "Same day": int((k.k8_date == k.post_date).sum()),
         "FDA posting before the 8-K": int((k.k8_date > k.post_date).sum())}
lead = (k.post_date - k.k8_date).dt.days

pd.concat([A.assign(section="steps"), Y.assign(section="by year")]).to_csv(PROC / f"letter_timeline_summary_{STAMP}.csv", index=False)

# ---- write the tab ----
wb = load_workbook(SUMMARY)
if TAB in wb.sheetnames:
    del wb[TAB]
ws = wb.create_sheet(TAB)
bold, head = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
wrap = Alignment(wrap_text=True, vertical="top")


def title(text):
    ws.append([text])
    ws.cell(ws.max_row, 1).font = Font(bold=True, size=12)


def header(cols):
    ws.append(cols)
    for c in ws[ws.max_row]:
        c.font, c.fill, c.alignment = bold, head, wrap


title("A. The timeline behind the 214 warning letters (days between events)")
header(["Step", "Letters", "25th pct", "Median", "75th pct", "Mean", "Min", "Max", "What it measures"])
for r in A.itertuples():
    ws.append([r.step, r.n, r.p25, r.median, r.p75, r.mean, r.min, r.max, r.note])
    if r.step.startswith("5."):
        for c in ws[ws.max_row]:
            c.fill = PatternFill("solid", fgColor="FFF2CC")
            c.font = bold
ws.append([])
title("B. By year of the warning letter")
header(list(Y.columns))
for rec in Y.to_dict("records"):
    ws.append([None if (isinstance(v, float) and pd.isna(v)) else v for v in rec.values()])
for c in ws[ws.max_row]:
    c.font = bold
ws.append([])
title("C. Who makes the letter public first: the firm (8-K) or FDA (posting)")
header(["", "Letters", "Note"])
for kk, v in first.items():
    ws.append([kk, v])
ws.append(["All letters with both an 8-K and a posting date", len(k),
           f"Median: the 8-K came {lead.median():.0f} days before FDA's posting. 8-Ks were searched for 161 of the 214 letters; "
           "the other 53 (conglomerates such as J&J, foreign filers that file 6-Ks) are still to be searched, so this is partial."])
ws.append([])
foot = [
    f"Built {STAMP} by scripts/31_letter_timeline_table.py from {Path(src).name} (script 24, rebuilt on the FDA posting dates of script 28 "
    "and the inspection timeline of script 29). Descriptive only: no stock returns are used.",
    "Letter date: the FDA Data Dashboard date, except Ocular Therapeutix (564663), where the Dashboard date is the close-out letter's and "
    "FDA's own issue date (2018-10-17) is used. Day 0 = the date FDA posted the letter on fda.gov; 4 letters from 2008 are dated by the first "
    "archived copy (posted on or before), and 6 letters were never posted online (see tab 'Posting and close-out dates').",
    "Inspection dates: end from the FDA Dashboard for the inspection tied to the letter (166 confirmed by the dates the letter quotes, 19 "
    "inferred from the site's recent inspections); start from the letter's own text. 14 letters were not based on an inspection. "
    "See tab 'Inspection before letter'.",
    "Close-out: FDA issues close-out letters only for warning letters issued from September 1, 2009; letters before that are left out of the "
    "close-out counts. A letter with no close-out found may still be open, or closed after the last archived copy of FDA's list.",
    "Row 5 (highlighted) is the anticipation window: the time in which the firm holds FDA's written observations but the market cannot yet "
    "read the letter. Testing whether prices move inside this window needs daily stock returns (CRSP).",
]
for line in foot:
    ws.append([line])
for i, w in enumerate([58, 9, 10, 10, 10, 9, 8, 8, 70, 12], 1):
    ws.column_dimensions[get_column_letter(i)].width = w

# document it in "How the data was pulled"
hw = wb["How the data was pulled"]
start = next((i for i in range(2, hw.max_row + 1) if str(hw.cell(i, 1).value or "").startswith("7. Timeline")), None)
if start:
    hw.delete_rows(start, hw.max_row - start + 1)
for row in [("7. Timeline summary (tab 'Timeline summary')", "What it shows",
             "Days between inspection start, inspection end (Form 483), warning letter, firm 8-K, FDA posting (day 0) and close-out, "
             "overall and by year, and whether the firm or FDA made each letter public first."),
            (None, "Built by", f"scripts/31_letter_timeline_table.py from {Path(src).name}; also data/processed/letter_timeline_summary_<date>.csv. Built {STAMP}.")]:
    hw.append(list(row))
    for c in hw[hw.max_row]:
        c.alignment = wrap
wb.save(SUMMARY)

print(A[["step", "n", "p25", "median", "p75"]].to_string(index=False))
print(Y.tail(1).T.to_string())
print(first, "median lead", lead.median())
