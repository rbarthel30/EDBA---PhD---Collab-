# =============================================================
# Script: 30_prepare_eir_foia_requests.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: Prepare ONE Freedom of Information Act (FOIA) request to FDA for the
#          Establishment Inspection Report (EIR) of every inspection that led
#          to one of the 214 column 5 warning letters, together with the
#          Form FDA 483 issued to the firm, the firm's written response(s) to
#          the 483, and FDA's post-inspection (FMD-145) letter. These records
#          show what FDA documented and what the firm was told, and when,
#          before FDA decided to issue the warning letter.
#          The script DRAFTS the request and a tracking sheet. It does not
#          send anything: a FOIA request must be submitted by the requester
#          (you), under your name, through FDA's FOIA request channel.
# Inputs:  data/processed/letter_inspection_timeline_<latest>.csv (script 29)
#          data/raw/foia_requester.json (your name, contact and fee category;
#              created with placeholders on the first run: fill it in, re-run)
# Outputs: data/processed/foia_eir_requests/FOIA_request_letter.txt   the request
#          data/processed/foia_eir_requests/Attachment_A_inspections.xlsx   the records list
#          data/processed/eir_foia_request_tracker_<date>.xlsx   one row per inspection
#              (log the request number, what arrived, and when)
# Notes:   One request, with every inspection listed in Attachment A, each
#          identified by FEI, inspection ID and dates so FDA can locate it.
#          The letter asks FDA to release records on a rolling basis and to
#          agree priorities by phone, which is how large requests get answered
#          in parts instead of waiting for the whole set. All files sit in
#          gitignored folders because they carry your contact details.
# =============================================================
import datetime as dt
import glob
import json
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OUT = PROC / "foia_eir_requests"
REQ = ROOT / "data" / "raw" / "foia_requester.json"
STAMP = dt.date.today().isoformat()

if not REQ.exists():
    REQ.write_text(json.dumps({
        "name": "[YOUR NAME]",
        "affiliation": "[UNIVERSITY / PROGRAM]",
        "address": "[MAILING ADDRESS]",
        "email": "[EMAIL]",
        "phone": "[PHONE]",
        "fee_category": "[fee category, e.g. educational institution requester or all other requester]",
        "max_fee_usd": "[fee you agree to pay without being asked first, e.g. 250]",
        "purpose": "academic research for a doctoral dissertation on how publicly traded medical device firms "
                   "and investors respond to FDA inspections and warning letters; the records will not be used commercially",
    }, indent=2))
    print(f"Created {REQ}: fill in your details, then run again.")
me = json.loads(REQ.read_text())
placeholders = [k for k, v in me.items() if str(v).startswith("[")]

src = sorted(glob.glob(str(PROC / "letter_inspection_timeline_*.csv")))[-1]
T = pd.read_csv(src, dtype=str)
for c in ["iid", "fei", "gvkey"]:
    T[c] = T[c].str.replace(r"\.0$", "", regex=True)
for c in ["letter_date", "start", "end", "fmd145", "posted"]:
    T[c] = pd.to_datetime(T[c], errors="coerce")

# one row per inspection (several letters can share one inspection)
have = T[T.iid.notna() | T.end.notna()].copy()
have["key"] = have.iid.fillna("letter " + have.case_id)
I = (have.sort_values("letter_date")
     .groupby("key")
     .agg(iid=("iid", "first"), fei=("fei", lambda s: s.dropna().iloc[0] if s.notna().any() else None),
          feis_on_letter=("feis", "first"), site=("site", "first"), city=("city", "first"), state=("state", "first"), country=("country", "first"),
          start=("start", "first"), end=("end", "first"), outcome=("outcome", "first"), fmd145=("fmd145", "first"),
          pub483=("pub483", "first"), company=("company", "first"), gvkey=("gvkey", "first"),
          recipient=("recipient", "first"), letters=("case_id", lambda s: ", ".join(s)),
          letter_dates=("letter_date", lambda s: ", ".join(f"{d:%Y-%m-%d}" for d in s)),
          basis=("basis", "first"))
     .reset_index())
I["fei"] = I.fei.fillna(I.feis_on_letter.str.split(";").str[0].str.strip())
I["site"] = I.site.fillna(I.recipient)
I = I.sort_values(["company", "end"]).reset_index(drop=True)
I.insert(0, "item", range(1, len(I) + 1))
I["records"] = ["EIR with exhibits; firm's 483 response; FMD-145 / post-inspection letters"
                + ("" if isinstance(p, str) else "; Form FDA 483") for p in I.pub483]
n_no = T.case_id.nunique() - have.case_id.nunique()
print(f"{len(I)} inspections, {I.company.nunique()} companies; {n_no} of {T.case_id.nunique()} letters have no inspection to request")


def write_sheet(ws, cols, recs, widths):
    ws.append([h for h, _ in cols])
    for c in ws[1]:
        c.font = Font(bold=True)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for rec in recs:
        row = []
        for _, k in cols:
            v = rec.get(k)
            if isinstance(v, pd.Timestamp):
                v = v.date() if pd.notna(v) else None
            elif v is not None and not isinstance(v, str) and pd.isna(v):
                v = None
            row.append(v)
        ws.append(row)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if isinstance(c.value, dt.date):
                c.number_format = "yyyy-mm-dd"
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


OUT.mkdir(parents=True, exist_ok=True)

# Attachment A: what FDA needs to find each record, nothing internal to the project
I["state"] = I.state.where(I.state.fillna("-").ne("-"), "")
I["product"] = "Medical devices"
att = [("Item", "item"), ("Firm (parent company)", "company"), ("Inspected establishment", "site"), ("City", "city"),
       ("State", "state"), ("Country", "country"), ("Product type", "product"), ("FEI number", "fei"), ("FDA inspection ID (Data Dashboard)", "iid"),
       ("Inspection start", "start"), ("Inspection end", "end"),
       ("Related warning letter(s), MARCS-CMS number", "letters"), ("Warning letter date(s)", "letter_dates"),
       ("Records requested", "records")]
wb = Workbook()
write_sheet(wb.active, att, I.to_dict("records"), [6, 30, 34, 16, 14, 14, 14, 12, 14, 12, 12, 22, 22, 50])
wb.active.title = "Attachment A"
wb.save(OUT / "Attachment_A_inspections.xlsx")

# Attachment B: warning letters with no copy on fda.gov or in any archive of FDA's site
P = pd.read_csv(sorted(glob.glob(str(PROC / "letter_posting_closeout_dates_*.csv")))[-1], dtype=str)
B = P[P.text == "Still missing"].copy()
B["letter_date"] = pd.to_datetime(B.letter_date)
B = B.sort_values("letter_date").reset_index(drop=True)
B.insert(0, "item", range(1, len(B) + 1))
B["feis"] = B.case_id.map(T.set_index("case_id").feis)
attB = [("Item", "item"), ("Recipient (FDA Data Dashboard name)", "recipient"), ("Parent company", "company"),
        ("MARCS-CMS number", "case_id"), ("Warning letter date (Dashboard)", "letter_date"), ("FEI number(s)", "feis")]
wb = Workbook()
write_sheet(wb.active, attB, B.to_dict("records"), [6, 36, 34, 14, 14, 20])
wb.active.title = "Attachment B"
wb.save(OUT / "Attachment_B_warning_letters.xlsx")

first, last = I.end.min(), I.end.max()
letter = f"""To: U.S. Food and Drug Administration, Division of Freedom of Information
Freedom of Information Act request, 5 U.S.C. 552

Date: [DATE OF SUBMISSION]

Requester: {me['name']}, {me['affiliation']}
Address: {me['address']}
Email: {me['email']}    Phone: {me['phone']}

Records requested

For each of the {len(I)} FDA inspections of medical device establishments listed in
Attachment A (inspections ending {first:%B %Y} to {last:%B %Y}, each identified by FEI number,
FDA inspection ID, inspection dates, and the city and state, or country, of the facility;
product type: medical devices), I request copies of:

  (a) the Establishment Inspection Report (EIR), including its exhibits and attachments;
  (b) the Form FDA 483, Inspectional Observations, issued at the close of the inspection
      (not needed where Attachment A does not list it, because FDA has already published it);
  (c) the firm's written response(s) to the Form FDA 483 received by FDA; and
  (d) FDA's post-inspection correspondence to the firm about the inspection, including
      the FMD-145 letter.

I also request a copy of each of the {len(B)} warning letters listed in Attachment B (identified by
MARCS-CMS number, date and recipient), including any response and close-out letters, which
I could not find on fda.gov, and, where a letter followed an inspection, the records in
(a) to (d) for that inspection.

Each inspection was followed by the FDA warning letter named in Attachment A. All of
these warning letters have been issued, and most have been posted by FDA; many of the
cases have since been closed out by FDA.

Form of release
Electronic copies (PDF) are preferred. Please release all reasonably segregable portions
after any redactions you consider required.

Processing
Because this request covers many inspections, I ask FDA to release records on a rolling
basis as each inspection's records are processed, starting with the most recent
inspections. I am glad to discuss the scope or order by phone or email to help FDA
process this request efficiently.

Purpose and fee category
These records are sought for {me['purpose']}.
Fee category: {me['fee_category']}.
I agree to pay fees up to ${me['max_fee_usd']}; please contact me before incurring higher fees.

Attachment A: Attachment_A_inspections.xlsx ({len(I)} inspections, {I.company.nunique()} firms)
Attachment B: Attachment_B_warning_letters.xlsx ({len(B)} warning letters)

Sincerely,
{me['name']}
"""
(OUT / "FOIA_request_letter.txt").write_text(letter, encoding="utf-8")

subject = (f"Establishment Inspection Reports (EIRs) with exhibits, Forms FDA 483, the firms' 483 responses, and FMD-145 / "
           f"post-inspection letters for {len(I)} FDA inspections of medical device establishments ({first:%B %Y} to {last:%B %Y}) "
           f"that preceded FDA warning letters to publicly traded device companies; each inspection is identified by FEI number, "
           f"inspection ID, dates and facility location (city and state, or country) in Attachment A of the attached request letter. "
           f"Also copies of {len(B)} device warning letters not posted on fda.gov (Attachment B). Product type: medical devices. "
           f"Doctoral dissertation research; rolling release requested.")
(OUT / "Subject_field_text.txt").write_text(subject + "\n", encoding="utf-8")


def html_table(df, cols):
    th = "".join(f"<th>{h}</th>" for h, _ in cols)
    rows = []
    for rec in df.to_dict("records"):
        cells = []
        for _, k in cols:
            v = rec.get(k)
            v = "" if v is None or (not isinstance(v, str) and pd.isna(v)) else (f"{v:%Y-%m-%d}" if isinstance(v, pd.Timestamp) else v)
            cells.append(f"<td>{v}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


import html as _h
import subprocess
letter_pdf = letter.replace(f"Attachment A: Attachment_A_inspections.xlsx", "Attachment A (pages that follow; also as Attachment_A_inspections.xlsx)").replace(
    f"Attachment B: Attachment_B_warning_letters.xlsx", "Attachment B (last page; also as Attachment_B_warning_letters.xlsx)")
doc = f"""<html><head><meta charset="utf-8"><title>FOIA request - Armando Cuello - FDA inspection records</title><style>
@page {{ size: letter landscape; margin: 0.5in; }}
body {{ font-family: Arial, sans-serif; font-size: 10pt; }}
pre {{ font-family: Arial, sans-serif; font-size: 9.5pt; line-height: 1.25; white-space: pre-wrap; margin: 0; }}
h2 {{ page-break-before: always; font-size: 12pt; }}
table {{ border-collapse: collapse; width: 100%; font-size: 7.5pt; }}
th, td {{ border: 1px solid #999; padding: 2px 3px; vertical-align: top; }}
th {{ background: #eee; }} thead {{ display: table-header-group; }} tr {{ page-break-inside: avoid; }}
</style></head><body><pre>{_h.escape(letter_pdf)}</pre>
<h2>Attachment A: FDA inspections ({len(I)})</h2>{html_table(I, att)}
<h2>Attachment B: warning letters not found on fda.gov ({len(B)})</h2>{html_table(B, attB)}
</body></html>"""
(OUT / "_combined.html").write_text(doc, encoding="utf-8")
chrome = next(iter(glob.glob("/Applications/Google Chrome*.app/Contents/MacOS/Google Chrome")), None)
pdf = OUT / "FOIA_request_Cuello_with_attachments.pdf"
if chrome:
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", (OUT / "_combined.html").resolve().as_uri()], capture_output=True, timeout=180)
keep_html = OUT / "_combined_check.html"
(OUT / "_combined.html").replace(keep_html)
print("combined PDF:", pdf if pdf.exists() else "NOT MADE (Chrome not found)")

# tracker: same rows plus project columns and logging columns
trk = att[:-1] + [("Outcome (NAI/VAI/OAI)", "outcome"), ("FMD-145 date", "fmd145"),
                  ("Form 483 already published (link)", "pub483"), ("How the inspection was tied", "basis"),
                  ("gvkey", "gvkey")]
wb = Workbook()
ws = wb.active
ws.title = "Inspections requested"
write_sheet(ws, trk, I.to_dict("records"), [6, 30, 34, 16, 14, 14, 14, 12, 14, 12, 12, 22, 22, 10, 12, 30, 24, 8])
extra = ["EIR received (date)", "483 received (date)", "483 response received (date)", "FMD-145 received (date)", "Notes"]
for j, h in enumerate(extra, ws.max_column + 1):
    ws.cell(1, j, h).font = Font(bold=True)
    ws.column_dimensions[get_column_letter(j)].width = 14
ws2 = wb.create_sheet("Request log")
for line in [["FDA FOIA request number", ""], ["Date submitted", ""], ["Acknowledged (date)", ""],
             ["Track assigned (simple / complex)", ""], ["FDA contact", ""], ["Fee estimate", ""], ["Notes", ""], [],
             [f"Built {STAMP} from {Path(src).name}: {len(I)} inspections, {I.company.nunique()} firms, one request."]]:
    ws2.append(line)
ws2.column_dimensions["A"].width = 40
ws2.column_dimensions["B"].width = 60
# never overwrite a tracker that may already hold the submission log
trk_path = PROC / f"eir_foia_request_tracker_{STAMP}.xlsx"
if any(PROC.glob("eir_foia_request_tracker_*.xlsx")):
    trk_path = PROC / f"eir_foia_request_tracker_{STAMP}_NEW_rebuilt.xlsx"
    print(f"A tracker already exists (request submitted 2026-11-29, FDA26130416): wrote the rebuilt one as {trk_path.name}")
wb.save(trk_path)
print(f"wrote {OUT / 'FOIA_request_letter.txt'}, Attachment A, and the tracker")
if placeholders:
    print("STILL TO FILL IN data/raw/foia_requester.json:", ", ".join(placeholders))
