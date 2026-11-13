# =============================================================
# Script: 27_reconcile_letter_samples.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: Reconcile the two lists of warning letters to public companies:
#          the warning letter file's column 5 (214 letters, US exchange test on
#          the letter date, ownership reviewed by hand) and the event-study list
#          (206 gvkey-linked letters, 172 flagged public by Compustat).
# Inputs:  data/processed/warning_letters_summary_by_year_2026-09-27.xlsx
#          data/processed/warning_letters_us_listing_status_2026-09-27.xlsx
#          data/warning_letters/warning_letter_texts_manifest_2026-10-19.csv
#          data/processed/letter_event_dates_2026-11-06.csv
#          data/processed/device_universe_gvkeys_2026-11-06.csv
#          data/processed/compliance_actions_gvkey_crosswalk_full_2026-09-28.csv
# Outputs: data/processed/warning_letter_sample_reconciliation_<date>.xlsx
# =============================================================
import datetime as dt
import os

import pandas as pd
from openpyxl.styles import Alignment, Font

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(ROOT, "data", "processed")
stamp = dt.date.today().isoformat()


def cid(s):
    return s.astype(str).str.replace(r"\.0$", "", regex=True)


A = pd.read_excel(os.path.join(PROC, "warning_letters_summary_by_year_2026-09-27.xlsx"), sheet_name="All letters with gvkey", dtype=str)
A["case"] = cid(A["FDA case #"])
A["name"] = A["Company that received the letter (FDA name)"]
A["parent"] = A["Publicly traded company (the recipient itself or its parent)"]
A["c5"] = A["Counted in column 5?"] == "Yes"
A["gv"] = pd.to_numeric(A["gvkey (Compustat)"], errors="coerce")
A["date"] = pd.to_datetime(A["Letter date"])
man = pd.read_csv(os.path.join(ROOT, "data", "warning_letters", "warning_letter_texts_manifest_2026-10-19.csv"), dtype=str)
man["case"] = cid(man.case_id)
S = man[pd.to_numeric(man.in_project_sample) == 1].copy()
S["gv"] = pd.to_numeric(S.gvkey)
S["flag"] = S.publicly_traded_in_letter_year.astype(float).astype(int)
ev = pd.read_csv(os.path.join(PROC, "letter_event_dates_2026-11-06.csv"))
ev["case"] = cid(ev.case_id)
uni = pd.read_csv(os.path.join(PROC, "device_universe_gvkeys_2026-11-06.csv"))
cw = pd.read_csv(os.path.join(PROC, "compliance_actions_gvkey_crosswalk_full_2026-09-28.csv"), dtype=str, encoding="utf-8-sig")
L = pd.read_excel(os.path.join(PROC, "warning_letters_us_listing_status_2026-09-27.xlsx"), sheet_name="Letters with listing status", dtype=str)
L["case"] = cid(L["Case/Injunction ID"])
names = L.groupby("case")["Legal Name"].agg(list).to_dict()

C5 = set(A.case[A.c5])
S206 = set(S.case)
S172 = set(S.case[S.flag == 1])
assert len(C5) == 214 and len(S206) == 206 and len(S172) == 172

OTC = {"423378": "Zynex: not exchange-listed in 2014 (SEC Form 8-A12B filed 2019-02-07). The letter is addressed to Zynex Medical, Inc.; the warning letter file shows FDA's current name, Altivera",
       "449134": "Nephros: OTC 2009-2019", "546987": "Fujifilm: Tokyo listing, US ADR OTC only"}
WRONG_FIRM = {"45398": "Best Vascular linked to BEST INC", "114668": "Pioneer Surgical linked to PIONEER CORP",
              "193052": "Applied Medical Technology linked to APPLIED MEDICAL CORP", "99425": "Encompass Group linked to ENCOMPASS HOLDINGS"}
R_LASIK = "LASIK clinic chain: a device user, not a maker or seller"
R_SMITHS = "Letter went to Smiths Medical, before ICU Medical owned it"
R_OTC = "Compustat shows a market value, but the stock was not on a US exchange"
R_PRIV = "Not publicly traded on a US exchange on the letter date (both sources agree)"
R_NAME = "Name absent from the project crosswalk (subsidiary or acquired unit)"
R_UNLISTED = "Crosswalk has the name but marks the parent as not listed"
R_WINDOW = "Crosswalk ownership years miss this letter's date"
R_MULTI = "Letter names several facilities; the crosswalk used a different name"


def why_out(r):
    if r.case == "617147":
        return R_SMITHS
    if r.case in OTC:
        return R_OTC
    if r.gv == 61900:
        return R_LASIK
    return R_PRIV


def why_in(r):
    hit = cw[cw.company_name_fda.isin(names.get(r.case, []))]
    if hit.empty:
        return R_NAME
    if hit.match_status.fillna("").str.contains("resolved_unlisted").all():
        return R_UNLISTED
    if r.case == "484629":
        return R_MULTI
    return R_WINDOW


out206 = S[~S.case.isin(C5)].copy()
out206["why"] = out206.apply(why_out, axis=1)
in214 = A[A.c5 & ~A.case.isin(S206)].copy()
in214["why"] = in214.apply(why_in, axis=1)
both = A[A.c5 & A.case.isin(S206)].merge(S[["case", "gv", "company_name_compustat", "flag"]], on="case", suffixes=("", "_s"))
gv_diff = both[both.gv != both.gv_s]
flag0 = both[both.flag == 0]
print(out206.why.value_counts(), in214.why.value_counts())

c5 = A[A.c5]
U = set(uni.gvkey)
LF = set(uni.gvkey[uni.letter_firm == 1])
n5u, f5u = int(c5.gv.isin(U).sum()), c5.gv[c5.gv.isin(U)].nunique()
pub = S[S.flag == 1]
n2u, f2u = int(S.gv.isin(U).sum()), S.gv[S.gv.isin(U)].nunique()
n1u, f1u = int(pub.gv.isin(U).sum()), pub.gv[pub.gv.isin(U)].nunique()
same62 = set(c5.gv[c5.gv.isin(U)]) == LF
first5 = c5[c5.gv.isin(LF)].groupby("gv").date.min()
S["date"] = pd.to_datetime(S.action_taken_date)
firstS = S[S.gv.isin(LF)].groupby("gv").date.min()
fq = pd.concat([first5.rename("c5"), firstS.rename("s")], axis=1)
changed_first = fq[fq.c5 != fq.s]
name_gv = dict(zip(c5.gv, c5.parent))


def d10(x):
    return "none" if pd.isna(x) else x.strftime("%Y-%m-%d")


print("device filter", n5u, f5u, n2u, f2u, n1u, f1u, same62, "first letter differs", len(changed_first), len(fq))

e = ev[ev.case.isin(C5)]
t1_lost = int(((ev.day0_tier == 1) & (ev.publicly_traded_in_letter_year == 1) & ~ev.case.isin(C5)).sum())
t1_gain = int(((ev.day0_tier == 1) & (ev.publicly_traded_in_letter_year == 0) & ev.case.isin(C5)).sum())
t1_172 = int(((ev.day0_tier == 1) & (ev.publicly_traded_in_letter_year == 1)).sum())
t1_c5 = int((e.day0_tier == 1).sum())
t2_c5 = int((e.day0_tier == 2).sum())
print("tier", t1_172, t1_lost, t1_gain, t1_c5, t2_c5, "not built", len(in214))

# -------------------------------------------------------------
# Bridge tab
# -------------------------------------------------------------
B = []


def add(step, n, text):
    B.append({"Step": step, "Letters": n, "What it means": text})


add("Event-study list: all gvkey-linked device letters", 206, "scripts/23 manifest and letter_event_dates_2026-11-06.csv. A letter is in if its FDA name links to any gvkey.")
for w, g in out206.groupby("why"):
    add(f"  less: {w}", -len(g), "; ".join(sorted(set(g.recipient_name_fda)))[:400])
add("  = in both lists", len(both), "Same letter in the event-study list and column 5.")
for w, g in in214.groupby("why"):
    add(f"  plus: {w}", len(g), "; ".join(sorted(set(g.name)))[:400])
add("Warning letter file: column 5", 214, "Letters to publicly traded device makers or sellers, or their parents, on the letter date.")
add("", None, "")
add("Event-study list: letters flagged public by Compustat", 172, "The flag = 1 letters the event study uses.")
for w, g in out206[out206.case.isin(S172)].groupby("why"):
    add(f"  less: {w}", -len(g), "; ".join(sorted(set(g.recipient_name_fda)))[:400])
add("  plus: flagged not public, but on a US exchange on the letter date", len(flag0), "; ".join(sorted(set(flag0.name)))[:400])
add("  plus: letters not on the event-study list (detailed above)", len(in214), "")
add("Warning letter file: column 5", 214, "")
assert 172 - len(out206[out206.case.isin(S172)]) + len(flag0) + len(in214) == 214
assert 206 - len(out206) + len(in214) == 214
bridge = pd.DataFrame(B)

E = pd.DataFrame([
    ["Letters", 214, 206, 172],
    ["Companies (gvkeys)", c5.gv.nunique(), S.gv.nunique(), pub.gv.nunique()],
    ["Letters at firms in the 473-firm device panel", n5u, n2u, n1u],
    ["Firms in the 473-firm device panel", f5u, f2u, f1u],
], columns=["Measure", "Column 5", "Event-study list, all", "Event-study list, flagged public"])

foot = [
    "Footnotes",
    "1. Why the lists differ. They answer different questions. Column 5 asks: was the recipient, or its parent, trading on a US exchange on the letter date, and was it a device maker or seller? Each recipient was reviewed by hand with dated ownership. The event-study list asks: does the FDA name link to any Compustat gvkey? Its flag then asks whether that gvkey has a market value that fiscal year, which also counts OTC stocks and has no check on the letter date.",
    f"2. Same letter, different company. Of the {len(both)} letters in both lists, {len(gv_diff)} carry a different gvkey, and the letter file's company is the one that traded on the letter date: " + "; ".join(f"{r.name} ({r.date:%Y}): {r.company_name_compustat} vs. {r.parent}" for r in gv_diff.itertuples()) + ". All 5 are flagged not public on the event-study list, so they are outside its 172 today.",
    "3. Flagged not public but on an exchange. Besides the 5 in footnote 2, 5 letters are flagged 0 although the company was listed on the letter date: Merge Healthcare, Entellus, Cue Health, Abbott (2026) and Beta Bionics (2026). The flag needs a Compustat fiscal year, which is missing when a firm was acquired or delisted before year-end, or when the year has not been reported yet.",
    "4. Unrelated companies. 4 letters on the event-study list appear to link by name to a different firm: " + "; ".join(WRONG_FIRM.values()) + ". All 4 are flagged not public, so they do not reach the 172. These are judged from the names; the crosswalk rows themselves were not rechecked.",
    f"5. Effect on the device-only sample. Under the Stata rule (firms in the 473-firm panel), column 5 gives {n5u} letters at {f5u} firms. The firms are {'exactly the 62 letter firms in the panel' if same62 else 'not the same as the 62 letter firms in the panel'}. Each firm's first letter is the same on both lists for {len(fq) - len(changed_first)} of the {len(fq)} firms. Differences: " + ("; ".join(f"{name_gv.get(g, int(g))}: column 5 {d10(r.c5)}, event-study list {d10(r.s)}" for g, r in changed_first.iterrows()) or "none") + ".",
    f"6. Effect on day 0. The event-study file has day 0 for {t1_172} of the 172 at tier 1. Moving to column 5 removes {t1_lost} and adds {t1_gain}, giving {t1_c5} tier 1 letters and {t2_c5} tier 2 letters among the {len(e)} column 5 letters already in that file. The other {len(in214)} column 5 letters were not in that earlier file; the rebuilt file covers them.",
    "7. The BUS 776 firm-quarter panel already follows column 5. All 114 letter quarters in data/raw/panel/8K_Item_Counts_FiscalQuarter.csv (62 firms) contain a column 5 letter. The 206 list misses 14 of them and the 172 misses 18. The 15 column 5 letters at these firms that fall in an unflagged quarter fit the panel's rule of flagging the first letter per fiscal year. So the BUS 776 8-K results do not depend on this reconciliation. Only script 24's earlier event-date file used the 206; it has since been rebuilt on column 5 as letter_event_dates_column5_2026-11-06.csv.",
    "8. Case 423378. The warning letter file shows FDA's current name, Altivera Medical Holdings. The letter itself is addressed to Zynex Medical, Inc. The count does not change, because Zynex did not register for an exchange listing until Feb 2019 (SEC Form 8-A12B), but the warning letter file's stated reason should be updated.",
]

# -------------------------------------------------------------
# Letter tab
# -------------------------------------------------------------
why = pd.concat([out206.set_index("case").why, in214.set_index("case").why])
all_cases = sorted(C5 | S206, key=lambda c: A.date[A.case == c].iloc[0])
base = A.set_index("case")
sm = S.set_index("case")
ev2 = ev.set_index("case")
rows = []
for c in all_cases:
    a, s = base.loc[c], sm.loc[c] if c in S206 else None
    rows.append({
        "FDA case #": c, "Letter date": a.date.strftime("%Y-%m-%d"), "Company (warning letter file)": a["name"],
        "Publicly traded company (warning letter file)": a.parent, "gvkey (warning letter file)": a.gv,
        "Publicly traded on the letter date?": a["Publicly traded in the US on the letter date?"], "In column 5?": "Yes" if c in C5 else "No",
        "Company (event-study list)": None if s is None else s.company_name_compustat, "gvkey (event-study list)": None if s is None else s.gv,
        "Compustat public flag": None if s is None else int(s.flag), "On the event-study list?": "Yes" if c in S206 else "No",
        "Result": "Both" if c in C5 and c in S206 else ("Column 5 only" if c in C5 else "Event-study list only"),
        "Reason": why.get(c, ""), "Same gvkey?": "" if s is None or c not in C5 else ("Yes" if a.gv == s.gv else "NO"),
        "Note": OTC.get(c) or WRONG_FIRM.get(c) or "",
        "Day-0 tier": ev2.day0_tier.get(c) if c in ev2.index else None, "First public date": ev2.first_public_date.get(c) if c in ev2.index else None})
D = pd.DataFrame(rows)

path = os.path.join(PROC, f"warning_letter_sample_reconciliation_{stamp}.xlsx")
with pd.ExcelWriter(path, engine="openpyxl") as xw:
    bridge.to_excel(xw, sheet_name="Bridge", index=False)
    E.to_excel(xw, sheet_name="Effect on the sample", index=False)
    D.to_excel(xw, sheet_name="All letters compared", index=False)
    for name, widths in [("Bridge", [72, 10, 120]), ("Effect on the sample", [50, 14, 18, 18]),
                         ("All letters compared", [11, 12, 38, 34, 10, 16, 8, 32, 10, 9, 9, 16, 48, 8, 46, 7, 12])]:
        ws = xw.book[name]
        ws.freeze_panes = "A2"
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = w
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in ws[1]:
            c.font = Font(bold=True)
    ws = xw.book["All letters compared"]
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 60
    ws = xw.book["Bridge"]
    for r in range(2, ws.max_row + 1):
        if str(ws.cell(r, 1).value or "").strip().startswith(("Event-study", "Warning letter", "= in both")):
            for c in ws[r]:
                c.font = Font(bold=True)
    r0 = ws.max_row + 2
    for i, text in enumerate(foot):
        ws.merge_cells(start_row=r0 + i, start_column=1, end_row=r0 + i, end_column=3)
        c = ws.cell(r0 + i, 1, text)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.font = Font(bold=(i == 0), italic=(i > 0))
        ws.row_dimensions[r0 + i].height = 15 if i == 0 else 15 * (len(text) // 190 + 1)
print("saved", path)
print(bridge.iloc[:, :2].to_string())
print(E.to_string())
print(gv_diff[["case", "name", "company_name_compustat", "parent"]].to_string())
print(changed_first)
print(foot[5])
