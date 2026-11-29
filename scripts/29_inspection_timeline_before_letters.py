# =============================================================
# Script: 29_inspection_timeline_before_letters.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: For each of the 214 column 5 letters, the FDA inspection that led
#          to it, with the dates the firm learned of the problems: inspection
#          START and END (the Form FDA 483 is handed over at the end), the
#          Form 483 observations, the FMD-145 letter (FDA's post-inspection
#          letter that releases the EIR to the firm), then the warning letter
#          and its FDA posting date. For testing anticipation before day 0.
#          Adds the tab "Inspection before letter" to the warning letter
#          summary file and writes the inspection list used by script 30
#          (EIR requests).
# Inputs:  data/processed/warning_letters_summary_by_year_2026-09-27.xlsx
#              ("All letters with gvkey" = the 214; "Posting and close-out dates" from script 28)
#          data/processed/device_inspections_summary_by_year_2026-11-06.xlsx
#              ("All letters with inspection": FEIs per letter, the tie from script 26)
#          data/raw/fda_dashboard/ (script 25: inspections, citations, published 483s)
#          data/warning_letters/text/, data/warning_letters/text_added/ (script 28),
#          data/raw/fda_warning_letter_pdfs/ (script 20)
# Outputs: tab "Inspection before letter" in the warning letter summary file
#          data/processed/letter_inspection_timeline_<date>.csv
# Notes:   Start dates are not on the FDA Dashboard (it has end dates only);
#          they come from the letter text ("During an inspection of your firm
#          ... from X through Y"). The tie to a Dashboard inspection follows
#          script 26: A = Dashboard inspection at a site on the letter ending
#          within 14 days of the end date quoted in the letter; B = last OAI at
#          the site within 18 months; C = last inspection within 12 months.
#          Rule A is re-run here because script 28 added letter texts.
# =============================================================
import datetime as dt
import os
import re
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
WL = ROOT / "data" / "warning_letters"
DASH = ROOT / "data" / "raw" / "fda_dashboard"
SUMMARY = PROC / "warning_letters_summary_by_year_2026-09-27.xlsx"
INSP_FILE = PROC / "device_inspections_summary_by_year_2026-11-06.xlsx"
STAMP = dt.date.today().isoformat()
TAB = "Inspection before letter"


def cid(s):
    return s.astype(str).str.replace(r"\.0$", "", regex=True)


# -------------------------------------------------------------
# Letters, FEIs, the script 26 tie, script 28 posting dates
# -------------------------------------------------------------
A = pd.read_excel(SUMMARY, sheet_name="All letters with gvkey", dtype=str)
A = A[A["Counted in column 5?"] == "Yes"].copy()
A["case_id"] = cid(A["FDA case #"])
A["letter_date"] = pd.to_datetime(A["Letter date"])
T26 = pd.read_excel(INSP_FILE, sheet_name="All letters with inspection", dtype=str)
T26["case_id"] = cid(T26["FDA case #"])
T26 = T26[T26.case_id.isin(A.case_id)].set_index("case_id")
P28 = pd.read_excel(SUMMARY, sheet_name="Posting and close-out dates", dtype=str)
P28 = P28[P28["FDA case #"].str.fullmatch(r"\d+", na=False)]
P28["case_id"] = cid(P28["FDA case #"])
day0_col = next(c for c in P28.columns if c.startswith("Day 0"))
posted = P28.set_index("case_id")[day0_col]
posted = pd.to_datetime(posted, errors="coerce")

ins = pd.read_pickle(DASH / "inspections_2026-11-06.xlsx.devices.pkl")
ins = ins[ins["Product Type"].astype(str).str.contains("Devices", na=False)].copy()
ins["fei"] = cid(ins["FEI Number"])
ins["iid"] = cid(ins["Inspection ID"])
ins["end"] = pd.to_datetime(ins["Inspection End Date"], errors="coerce")
ins["outcome"] = ins.Classification.str.extract(r"\((\w+)\)")[0]
ins["fmd145"] = pd.to_datetime(ins["FMD-145 Date"], errors="coerce")
ins = ins.drop_duplicates("iid")
by_fei = {k: g.sort_values("end") for k, g in ins.groupby("fei")}

cit = pd.read_excel(DASH / "citations_2026-11-06.xlsx", dtype=str)
cit["iid"] = cid(cit["Inspection ID"])
cit_n = cit.groupby("iid").size()
cit_txt = cit.groupby("iid")["Short Description"].agg(lambda s: " | ".join(dict.fromkeys(s.dropna())))
pub = pd.read_excel(DASH / "published_483s_2026-11-06.xlsx", dtype=str)
pub["fei"] = cid(pub["FEI Number"])
pub["date"] = pd.to_datetime(pub["Record Date"], errors="coerce")


# -------------------------------------------------------------
# Inspection dates quoted in the letter
# -------------------------------------------------------------
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"], 1)}
MON_RE = "|".join(list(MONTHS) + [m[:3] + r"\.?" for m in MONTHS] + ["sept"])
TOK = re.compile(rf"\b({MON_RE})\b|\b(\d{{1,2}})/(\d{{1,2}})/(\d{{2,4}})\b|\b(\d{{4}})\b|\b(\d{{1,2}})(?:st|nd|rd|th)?\b", re.I)

texts = {}
for folder in [WL / "text", WL / "text_added"]:
    if folder.exists():
        for f in folder.iterdir():
            texts.setdefault(f.name.split("_")[0], f)
pdflog = pd.read_excel(PROC / "warning_letter_pdf_log_2026-09-26.xlsx", dtype=str)
pdflog["case_id"] = cid(pdflog.case_id)
pdfs = {c: ROOT / "data" / "raw" / "fda_warning_letter_pdfs" / f for c, f in zip(pdflog.case_id, pdflog.pdf_file) if isinstance(f, str)}


def text_of(c):
    if c in texts:
        return texts[c].read_text(errors="ignore"), "letter text"
    p = pdfs.get(c)
    if p and p.exists():
        return " ".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages[:3]), "letter PDF"
    return "", ""


def month_of(tok):
    t = tok.lower().rstrip(".")
    for m, i in MONTHS.items():
        if m.startswith(t[:3]):
            return i
    return None


def parse_dates(phrase):
    """All dates in an inspection phrase: 'June 26, 27, 30 and July 1, 3, 2008',
    'January 4 - 13, 2011', 'February 7 through February 17, 2017', '3/2/2015 - 3/6/2015'."""
    out, pending, month = [], [], None
    for m in TOK.finditer(phrase):
        mon, mm, dd, yy, year, day = m.groups()
        if mon:
            month = month_of(mon)
        elif mm:
            y = int(yy) + (2000 if len(yy) == 2 else 0)
            try:
                out.append(dt.date(y, int(mm), int(dd)))
            except ValueError:
                pass
        elif year and 1990 < int(year) < 2030:
            for (mo, d) in pending:
                try:
                    out.append(dt.date(int(year), mo, d))
                except ValueError:
                    pass
            pending = []
        elif day and month and 1 <= int(day) <= 31:
            pending.append((month, int(day)))
    return sorted(set(out))


REAL_INSPECTION = re.compile(r"(during|following|as a result of|in the course of|at the time of|since) (an|the|our|a recent|fda'?s?) "
                             r"(recent )?inspection|investigators? .{0,80}inspected|inspection of your|inspected your|"
                             r"Form FDA[- ]?483|FDA[- ]483", re.I)


def cites_inspection(c):
    """True / False from the letter's own wording (office names such as 'Field Inspections Support
    Branch' and page menus do not count); None when there is no text."""
    s, _ = text_of(c)
    if len(s) < 300:
        return None
    return bool(REAL_INSPECTION.search(re.sub(r"\s+", " ", s)))


def quoted_inspection(c, letter_date):
    s, src = text_of(c)
    if len(s) < 300:
        return None
    s = re.sub(r"\s+", " ", s)[:12000]
    # 'On April 7 through May 21, 2008, a ... investigator inspected your firm': dates come first
    for m in re.finditer(r"(?:^|[.:;] )((?:on|from|between) [^.:;]{4,140}?\d{4}),? (?:an?|the)? ?[^.:;]{0,80}?investigators? (?:from [^.:;]{0,80})?inspected", s, re.I):
        ds = [d for d in parse_dates(m.group(1)) if pd.Timestamp(d) < letter_date and pd.Timestamp(d) > letter_date - pd.Timedelta(days=1500)]
        if ds:
            ds = [d for d in ds if (ds[-1] - d).days <= 183]
            return dict(start=pd.Timestamp(ds[0]), end=pd.Timestamp(ds[-1]), src=src, phrase=m.group(0).strip()[:300])
    for m in re.finditer(r"(during|as a result of|following|in the course of)?[^.]{0,40}\binspect(ion|ed)\b", s, re.I):
        phrase = s[m.start(): m.start() + 450]
        # stop at the investigator clause or the device description
        phrase = re.split(r"investigator|determined|revealed|found that|, the (FDA|United States)", phrase, flags=re.I)[0]
        ds = [d for d in parse_dates(phrase) if pd.Timestamp(d) < letter_date and pd.Timestamp(d) > letter_date - pd.Timedelta(days=1500)]
        # an inspection lasts days to weeks: dates more than 6 months before the last one are
        # other events the sentence mentions (a specification date, an earlier inspection)
        if ds:
            ds = [d for d in ds if (ds[-1] - d).days <= 183]
            return dict(start=pd.Timestamp(ds[0]), end=pd.Timestamp(ds[-1]), src=src, phrase=phrase.strip()[:300])
    return None


# -------------------------------------------------------------
# One row per letter
# -------------------------------------------------------------
rows = []
for r in A.itertuples():
    c, d = r.case_id, r.letter_date
    t = T26.loc[c] if c in T26.index else None
    feis = [f.strip() for f in str(t["FEI number(s) on the letter"]).split(";")] if t is not None else []
    q = quoted_inspection(c, d)
    g = pd.concat([by_fei[f] for f in feis if f in by_fei]) if any(f in by_fei for f in feis) else ins.iloc[0:0]
    g = g.sort_values("end")
    tie, basis = None, ""
    if q is not None and len(g):
        near = g[(g.end - q["end"]).abs() <= pd.Timedelta(days=14)]
        if len(near):
            tie, basis = near.iloc[(near.end - q["end"]).abs().values.argmin()], "A. Date matches the letter"
    if tie is None and t is not None and isinstance(t["Tied inspection ID"], str):
        hit = ins[ins.iid == cid(pd.Series([t["Tied inspection ID"]]))[0]]
        if len(hit):
            tie, basis = hit.iloc[0], t["How the inspection was tied"]
    out = dict(case_id=c, letter_date=d, recipient=A.loc[r.Index, "Company that received the letter (FDA name)"],
               company=A.loc[r.Index, "Publicly traded company (the recipient itself or its parent)"],
               gvkey=A.loc[r.Index, "gvkey (Compustat)"], feis="; ".join(feis),
               q_start=q["start"] if q else pd.NaT, q_end=q["end"] if q else pd.NaT,
               q_src=q["src"] if q else "", q_phrase=q["phrase"] if q else "",
               iid="", fei="", site="", city="", state="", country="", end=pd.NaT, outcome="", fmd145=pd.NaT, basis=basis or "None",
               n483=None, obs="", pub483="", posted=posted.get(c, pd.NaT))
    if tie is not None:
        out.update(iid=tie.iid, fei=tie.fei, site=tie["Legal Name"], city=tie.City, state=tie.State, country=tie["Country/Area"],
                   end=tie.end, outcome=tie.outcome, fmd145=tie.fmd145,
                   n483=int(cit_n.get(tie.iid, 0)), obs=cit_txt.get(tie.iid, ""))
        p = pub[(pub.fei == tie.fei) & ((pub.date - tie.end).abs() <= pd.Timedelta(days=10))]
        out["pub483"] = p.Download.iloc[0] if len(p) else ""
    # start date: from the letter when its end date agrees with the Dashboard inspection
    out["start"] = out["q_start"] if q and (pd.isna(out["end"]) or abs((q["end"] - out["end"]).days) <= 14) else pd.NaT
    if pd.isna(out["end"]) and q:
        out["end_src"] = "letter text (no Dashboard inspection found)"
        out["end"] = q["end"]
    else:
        out["end_src"] = "FDA Dashboard" if pd.notna(out["end"]) else ""
    out["why"] = ""
    if not out["iid"]:
        ci = cites_inspection(c)
        if ci is False:
            out["why"] = "Letter is not based on an inspection: its text cites none (FDA reviewed promotion, a website, reports or a submission)"
        elif ci is None:
            out["why"] = "No letter text to check (FDA never posted the letter); no Dashboard inspection at the sites in the prior 12 months"
        elif pd.notna(out["end"]) and out["end"] < pd.Timestamp("2008-10-02"):
            out["why"] = "Inspection (dates from the letter) ended before the sample window, so it is not on this file's Dashboard pull"
        elif pd.notna(out["end"]):
            out["why"] = "Letter cites an inspection that is not on the FDA Dashboard for the sites on the letter; dates from the letter"
        else:
            out["why"] = "Letter cites an inspection but gives no date, and the Dashboard has none for the sites on the letter"
    cm = []
    if pd.notna(out["start"]):
        cm.append("Inspection start read from the warning letter's own text (FDA's Dashboard records only the end date)")
    elif out["end_src"] == "FDA Dashboard":
        cm.append("No start date: the letter does not state the inspection dates in a form that matches the Dashboard inspection")
    if out["end_src"].startswith("letter text"):
        cm.append("Inspection end from the warning letter's text: FDA's Dashboard has no matching inspection for the sites on the letter")
    if out["basis"].startswith("B") or out["basis"].startswith("C"):
        cm.append("Inspection inferred, not confirmed: the letter's text gives no inspection date to match, so the tie uses the "
                  + ("last OAI inspection at the site within 18 months" if out["basis"].startswith("B") else "last inspection at the site within 12 months"))
    if not out["iid"] and not pd.notna(out["end"]):
        cm.append("No inspection found: " + (out["why"] or "no Dashboard inspection and no inspection date in the letter"))
    out["comments"] = " | ".join(cm)
    rows.append(out)

R = pd.DataFrame(rows)
# location for letters without a tied Dashboard inspection: any Dashboard record of the site (FEI)
site_of = ins.sort_values("end").groupby("fei")[["Legal Name", "City", "State", "Country/Area"]].last()
for i, r in R.iterrows():
    if not r.site:
        f = next((x.strip() for x in str(r.feis).split(";") if x.strip() in site_of.index), None)
        if f:
            R.loc[i, ["fei", "site", "city", "state", "country"]] = [f] + list(site_of.loc[f])
# still no location: FDA's warning letter record (state, country) and the letter's own address
lst = pd.read_excel(PROC / "warning_letters_us_listing_status_2026-09-27.xlsx", sheet_name="Letters with listing status", dtype=str)
lst["case_id"] = cid(lst["Case/Injunction ID"])
lst = lst.drop_duplicates("case_id").set_index("case_id")
FDA_OFFICES = {"Silver Spring", "Rockville", "College Park"}
for i, r in R.iterrows():
    if r.city or r.case_id not in lst.index:
        continue
    x = lst.loc[r.case_id]
    R.loc[i, "site"] = r.site or x["Legal Name"]
    R.loc[i, "fei"] = r.fei or str(x["FEI Number"]).replace(".0", "")
    R.loc[i, "state"] = "" if x["State"] == "-" else x["State"]
    R.loc[i, "country"] = x["Country/Area"]
    txt = re.sub(r"\s+", " ", text_of(r.case_id)[0])
    city = ""
    m = re.search(r"located (?:in|at) ([^.]{3,120}?), on ", txt)     # the inspected site, as the letter names it
    if m:
        parts = [p.strip() for p in m.group(1).split(",")]
        city = parts[-3] if len(parts) >= 3 and x["Country/Area"] != "United States" else parts[0]
    if (not city or re.search(r"\d|website|http", city)) and x["Country/Area"] == "United States":
        city = ""
        for m in re.finditer(r"([A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,2}), ([A-Z]{2}) \d{5}", txt):
            if not any(o in m.group(1) for o in FDA_OFFICES):
                city = m.group(1).strip()
                break
    R.loc[i, "city"] = city
R["days_start_to_letter"] = (R.letter_date - R.start).dt.days
R["days_end_to_letter"] = (R.letter_date - R.end).dt.days
R["days_end_to_post"] = (R.posted - R.end).dt.days
R["days_fmd145_to_letter"] = (R.letter_date - R.fmd145).dt.days
R.to_csv(PROC / f"letter_inspection_timeline_{STAMP}.csv", index=False, date_format="%Y-%m-%d")

# -------------------------------------------------------------
# Tab
# -------------------------------------------------------------
cols = [("FDA case #", "case_id"), ("Company that received the letter (FDA name)", "recipient"),
        ("Publicly traded company (the recipient itself or its parent)", "company"), ("gvkey (Compustat)", "gvkey"),
        ("Inspection start (1)", "start"), ("Inspection end = Form 483 handed to the firm (2)", "end"),
        ("Warning letter issue date (Dashboard)", "letter_date"), ("Day 0: FDA posting date", "posted"),
        ("Days, inspection start to letter", "days_start_to_letter"), ("Days, inspection end to letter", "days_end_to_letter"),
        ("Days, inspection end to day 0", "days_end_to_post"),
        ("Inspection outcome (NAI/VAI/OAI)", "outcome"), ("FMD-145 letter date (3)", "fmd145"),
        ("Form 483 observations on the Dashboard (4)", "n483"), ("Form 483 observations (short)", "obs"),
        ("Form 483 published by FDA (link)", "pub483"),
        ("FDA inspection ID", "iid"), ("FEI of the inspected site", "fei"), ("Inspected site (FDA name)", "site"),
        ("City", "city"), ("State", "state"), ("Country", "country"), ("How the inspection was tied (5)", "basis"),
        ("Inspection dates as the letter states them", "q_phrase"), ("Where the end date comes from", "end_src"),
        ("Why no inspection was found", "why"), ("Comments: where information came from when not from FDA's own record, and why", "comments")]
wb = load_workbook(SUMMARY)
if TAB in wb.sheetnames:
    del wb[TAB]
ws = wb.create_sheet(TAB)
ws.append([h for h, _ in cols])
for cell in ws[1]:
    cell.font = Font(bold=True)
    cell.alignment = Alignment(wrap_text=True, vertical="top")
for rec in R.sort_values(["letter_date", "case_id"]).to_dict("records"):
    vals = []
    for _, k in cols:
        v = rec[k]
        if isinstance(v, pd.Timestamp):
            v = v.date() if pd.notna(v) else None
        elif v is None or (isinstance(v, float) and pd.isna(v)) or v == "":
            v = None
        elif k in ("case_id", "gvkey", "iid", "fei") and str(v).isdigit():
            v = int(v)
        vals.append(v)
    ws.append(vals)
for row in ws.iter_rows(min_row=2):
    for cell in row:
        if isinstance(cell.value, dt.date):
            cell.number_format = "yyyy-mm-dd"
for i, w in enumerate([10, 32, 32, 9, 12, 14, 12, 12, 10, 10, 10, 10, 12, 10, 50, 30, 11, 12, 30, 14, 12, 12, 22, 60, 22, 40, 60], 1):
    ws.column_dimensions[get_column_letter(i)].width = w
ws.freeze_panes = "C2"
ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{ws.max_row}"
n_tied = (R.iid != "").sum()
foot = ["",
        f"Counts: {len(R)} letters (column 5). Dashboard inspection tied for {n_tied} "
        f"(A = {(R.basis.str.startswith('A')).sum()}, B = {(R.basis.str.startswith('B')).sum()}, C = {(R.basis.str.startswith('C')).sum()}); "
        f"inspection start date for {R.start.notna().sum()}; end date for {R.end.notna().sum()}. Built {STAMP} by scripts/29_inspection_timeline_before_letters.py.",
        "(1) Inspection start: the FDA Dashboard gives only the end date. The start date is read from the warning letter's own sentence "
        "('During an inspection of your firm ... from X through Y') and kept only when that sentence's last date agrees with the Dashboard end date (within 14 days).",
        "(2) Inspection end: FDA Dashboard. The Form FDA 483 (inspectional observations) is normally issued to the firm at the close-out meeting on the last day, "
        "so this is the first date the firm has the observations in writing.",
        "(3) FMD-145 letter: FDA's letter to the firm after the inspection is classified, which releases the EIR to the firm. From the Dashboard; blank where not recorded.",
        "(4) Form 483 observations: the Dashboard's citations list, which FDA fills only for inspections from about 2008 on and not for every inspection.",
        "(5) A = Dashboard inspection at a site on the letter ending within 14 days of the inspection end date quoted in the letter; "
        "B = no date match, last OAI inspection at the site within 18 months before the letter; C = last inspection at the site within 12 months, not OAI (least certain).",
        ]
for line in foot:
    ws.append([line])
from openpyxl.styles import PatternFill
for row in ws.iter_rows(min_row=1, max_row=len(R) + 1, min_col=8, max_col=8):   # day 0 (column H)
    for cell in row:
        cell.fill = PatternFill("solid", fgColor="FFF2CC")
        cell.font = Font(bold=True)

# document the two tabs in "How the data was pulled" (replacing rows from an earlier run)
P = pd.read_csv(sorted(PROC.glob("letter_posting_closeout_dates_*.csv"))[-1], dtype=str)
hw = wb["How the data was pulled"]
start = next((i for i in range(2, hw.max_row + 1) if str(hw.cell(i, 1).value or "").startswith("5. Day 0")), None)
if start:
    hw.delete_rows(start, hw.max_row - start + 1)
src_n = P.posted_src.fillna("").str.replace(r" \(archived \d+\)", " (archived)", regex=True).value_counts()
howto = [
    ("5. Day 0: FDA posting date (tab 'Posting and close-out dates')", "What it shows",
     "One row per column 5 letter (214), sorted by company: the issue date (FDA Data Dashboard), the date FDA posted the letter on fda.gov "
     "(day 0, highlighted), the issue date as FDA's own page or list gives it, the close-out letter date, the letter text, and a Comments "
     "column wherever a value did not come straight from an FDA record."),
    (None, "Sources, in order",
     "1) fda.gov Warning Letters table, live (letters issued 2021 on); 2) the same table as archived by the Internet Archive, 2021-2026 "
     "(letters posted from March 2017); 3) the letter's own FDA page: old pages (to 2017) carry FDA's 'posted' tag, newer pages a publish "
     "timestamp; 4) only if FDA has no posting record: the first archived copy of the FDA page (an upper bound, flagged in Comments). "
     "Close-out: FDA's old yearly lists (Close Out Date column, archived 2013-2019), close-out letter pages under the same MARCS-CMS number, "
     "and FDA's table. Close-out letters exist only for warning letters issued from September 1, 2009."),
    (None, "Result",
     f"Posting date for {P.posted.notna().sum()} of 214 letters ({', '.join(f'{v} {k}' for k, v in src_n.items() if k)}). "
     f"The {P.posted.isna().sum()} without one were never found on fda.gov or in any archive of FDA's site (Internet Archive, UNT End of Term "
     "archive, Common Crawl); copies are requested from FDA by FOIA (Attachment B). Letter text: "
     f"{(P.text != 'Still missing').sum()} of 214."),
    (None, "Hand matches", "3 letters whose Dashboard name is a later owner's were matched to FDA's page by hand; evidence in "
     "data/external/warning_letter_page_matches.csv and in the Comments column."),
    (None, "Built by", "scripts/28_letter_posting_and_closeout_dates.py (also data/processed/letter_posting_closeout_dates_<date>.csv for Stata)"),
    ("6. Inspection before the letter (tab 'Inspection before letter')", "What it shows",
     "For each letter, the FDA inspection that led to it: start (from the letter's text), end (FDA Dashboard; the Form 483 is handed to the firm "
     "that day), outcome, Form 483 observations, FMD-145 letter, then issue date and day 0, with the days between, for testing anticipation."),
    (None, "Result", f"Inspection tied for {(R.iid != '').sum()} letters ({(R.basis.str.startswith('A')).sum()} confirmed by the date in the letter); "
     f"start date for {R.start.notna().sum()}, end date for {R.end.notna().sum()}."),
    (None, "Built by", "scripts/29_inspection_timeline_before_letters.py (also data/processed/letter_inspection_timeline_<date>.csv). "
     "The EIR FOIA request for these inspections is prepared by scripts/30_prepare_eir_foia_requests.py."),
    (None, "Built", STAMP),
]
for row in howto:
    hw.append(list(row))
    for cell in hw[hw.max_row]:
        cell.alignment = Alignment(wrap_text=True, vertical="top")
wb.save(SUMMARY)
print(R.basis.value_counts().to_string())
print("start dates:", R.start.notna().sum(), " end dates:", R.end.notna().sum(), " FMD-145:", R.fmd145.notna().sum(),
      " 483 obs:", (R.n483.fillna(0) > 0).sum(), " published 483:", (R.pub483 != "").sum())
print(R[["days_start_to_letter", "days_end_to_letter", "days_end_to_post"]].describe().round(0).to_string())
