# =============================================================
# Script: 26_build_inspection_summary.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: Inspection counterpart of the warning letter file. Keeps the
#          same sample window, the same 1,760 letters, the same company lists
#          and the same dated ownership rules, and counts FDA device inspections
#          by outcome (NAI/VAI/OAI) plus the time from inspection to letter.
# Inputs:  data/raw/fda_dashboard/inspections_<date>.xlsx (script 25)
#          data/processed/warning_letters_summary_by_year_2026-09-27.xlsx (the warning letter file)
#          data/processed/warning_letters_us_listing_status_2026-09-27.xlsx
#              (case -> FEI and SEC company; device company list by year)
#          scripts/19_warning_letter_us_listing_status.py (classify(): dated ownership rules)
#          data/processed/fda_firm_gvkey_crosswalk_unified_2026-09-28.csv
#          data/external/project_subsidiary_parent_overrides.csv
#          data/external/inspection_company_aliases.csv
#          data/warning_letters/ (letter texts), data/raw/fda_warning_letter_pdfs/ (letter PDFs)
# Outputs: data/processed/device_inspections_summary_by_year_<date>.xlsx
#          output/figures/device_inspections_by_outcome.png
#          output/figures/inspection_timing_around_letters.png
# Notes:   Columns are numbered to match the warning letter file. All years are CALENDAR
#          years, as in the warning letter file. Values, not formulas, as in the warning letter file.
# =============================================================
import datetime as dt
import functools
import glob
import importlib.util
import json
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl.styles import Alignment, Font
from pypdf import PdfReader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
PROC = os.path.join(ROOT, "data", "processed")
WL = os.path.join(ROOT, "data", "warning_letters")
FIG = os.path.join(ROOT, "output", "figures")
COUNT_FILE = os.path.join(PROC, "warning_letters_summary_by_year_2026-09-27.xlsx")
STATUS_FILE = os.path.join(PROC, "warning_letters_us_listing_status_2026-09-27.xlsx")
stamp = dt.date.today().isoformat()
WIN_A, WIN_B = pd.Timestamp("2008-10-02"), pd.Timestamp("2026-09-01")   # first and last letter in the warning letter file
OUT = ["NAI", "VAI", "OAI"]

spec = importlib.util.spec_from_file_location("s19", os.path.join(ROOT, "scripts", "19_warning_letter_us_listing_status.py"))
s19 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s19)
s19.fetch_submissions = functools.lru_cache(None)(s19.fetch_submissions)   # classify() calls it per record


def clean_id(s):
    return s.astype(str).str.replace(r"\.0$", "", regex=True)


# -------------------------------------------------------------
# 1. The warning letter file, read as the authority
# -------------------------------------------------------------
wl_sum = pd.read_excel(COUNT_FILE, sheet_name="Summary by year")
wl_sum.columns = ["Year", "c1", "c2", "c3", "c4", "c5", "c6", "via", "src", "notes"]
wl_tot = wl_sum[wl_sum.Year.astype(str).str.startswith("Total: sum")].iloc[0]
wl_unq = wl_sum[wl_sum.Year.astype(str).str.startswith("Total: unique")].iloc[0]
wl_year = wl_sum[pd.to_numeric(wl_sum.Year, errors="coerce").notna()].copy()
wl_year["Year"] = wl_year.Year.astype(int)
letters = pd.read_excel(COUNT_FILE, sheet_name="All letters with gvkey", dtype=str)
letters["case"] = clean_id(letters["FDA case #"])
letters["date"] = pd.to_datetime(letters["Letter date"])
letters["c5"] = letters["Counted in column 5?"] == "Yes"
status = pd.read_excel(STATUS_FILE, sheet_name="Letters with listing status", dtype=str)
status["case"] = clean_id(status["Case/Injunction ID"])
universe = pd.read_excel(STATUS_FILE, sheet_name="Device universe firm-years")
in_universe = set(zip(universe.sec_cik, universe.year))
listed_years = universe.groupby("sec_cik").year.agg(set).to_dict()
sic_of = universe.groupby("sec_cik").sic.first().to_dict()
name_of = universe.groupby("sec_cik").company.last().to_dict()

c5_cases = set(letters.case[letters.c5])
yes = status[status.case.isin(c5_cases) & status.sec_cik.notna()].copy()
yes["cik"] = yes.sec_cik.astype(float).astype(int)
yes["year"] = pd.to_datetime(yes["Action Taken Date"]).dt.year
SET4 = set(yes.cik)                                              # count file column 4, unique companies
SET3 = {c for c, y in zip(yes.cik, yes.year) if (c, y) in in_universe}   # count file column 3
name4 = dict(zip(yes.cik, yes.listed_entity))
name_of.update({c: n for c, n in name4.items() if c not in name_of})
assert len(c5_cases) == int(wl_tot.c5) and len(letters) == int(wl_tot.c1)
assert len(SET4) == int(wl_unq.c4) and len(SET3) == int(wl_unq.c3), (len(SET4), len(SET3))

# -------------------------------------------------------------
# 2. One row per device inspection, inside the sample window
# -------------------------------------------------------------
xlsx = sorted(glob.glob(os.path.join(RAW, "fda_dashboard", "inspections_*.xlsx")))[-1]
cache = xlsx + ".devices.pkl"
raw = pd.read_pickle(cache) if os.path.exists(cache) else pd.read_excel(xlsx, dtype={"FEI Number": str, "Inspection ID": str})
raw.to_pickle(cache)
dev = raw[raw["Product Type"] == "Devices"].copy()
dev["end"] = pd.to_datetime(dev["Inspection End Date"], errors="coerce")
dev["cls"] = dev["Classification"].str.extract(r"\((NAI|VAI|OAI)\)")[0]
dev["rank"] = dev.cls.map({"OAI": 3, "VAI": 2, "NAI": 1}).fillna(0)
dev = dev.sort_values(["Inspection ID", "rank"], ascending=[True, False])
insp_all = dev.groupby("Inspection ID", as_index=False).agg(
    fei=("FEI Number", "first"), legal_name=("Legal Name", "first"), city=("City", "first"), country=("Country/Area", "first"),
    fiscal_year=("Fiscal Year", "first"), end=("end", "first"), outcome=("cls", "first"),
    project_areas=("Project Area", lambda s: "; ".join(sorted(set(map(str, s))))))
n_dash = len(insp_all)
n_before = int((insp_all.end < WIN_A).sum())
n_after = int((insp_all.end > WIN_B).sum())
insp = insp_all[insp_all.end.between(WIN_A, WIN_B)].copy()
insp["year"] = insp.end.dt.year
print("dashboard", n_dash, "before", n_before, "after", n_after, "in window", len(insp), insp.outcome.value_counts().to_dict())


# -------------------------------------------------------------
# 3. Which company does an inspection belong to?
# -------------------------------------------------------------
def key(name):
    s = re.sub(r"/[A-Z]{2}/?", " ", str(name).upper())
    s = re.sub(r"[^A-Z0-9 ]", " ", s.replace("&", " AND "))
    s = re.sub(r"\b(INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|PLC|NV|N V|AG|SA|LLC|L L C|LP|GMBH|BV|THE)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# names of the column 2 and column 4 companies only: no company outside the warning letter file can enter
keys = {}
for cik in set(sic_of) | SET4:
    names = {name_of.get(cik)}
    p = os.path.join(RAW, "edgar_submissions_cache", f"{cik}.json")
    if os.path.exists(p):
        d = json.load(open(p))
        names |= {d.get("name")} | {f.get("name") for f in d.get("formerNames", [])}
    for n in names:
        if n:
            keys.setdefault(key(n), set()).add(cik)
keys.pop("", None)
GENERIC = {"MEDICAL", "AMERICAN", "UNITED", "GENERAL", "NATIONAL", "ADVANCED", "APPLIED", "BIO", "INTERNATIONAL", "GLOBAL",
           "PRECISION", "NEW", "ALLIED", "UNIVERSAL", "PREMIER", "PACIFIC", "ATLANTIC", "INNOVATIVE", "ADVANCED MEDICAL",
           "MEDICAL DEVICES", "AMERICAN MEDICAL", "UNITED STATES", "CARE", "LIFE", "VISION", "SURGICAL", "DENTAL", "HEALTH",
           "HEALTHCARE", "DYNAMICS", "SYSTEMS", "TECHNOLOGIES", "HOLDINGS"}
prefix_keys = {k: v for k, v in keys.items() if k not in GENERIC and (len(k.split()) >= 2 or len(k) >= 5)}

cw = pd.read_csv(os.path.join(PROC, "fda_firm_gvkey_crosswalk_unified_2026-09-28.csv"), low_memory=False)
cw_map = {key(f): keys[key(c)] for f, c in zip(cw.firm_name_fda.fillna(""), cw.company_name_compustat.fillna("")) if key(c) in keys}
over = pd.read_csv(os.path.join(ROOT, "data", "external", "project_subsidiary_parent_overrides.csv"), dtype=str)
over_rules = {}
for r in over.itertuples():
    over_rules.setdefault(key(r.fda_firm_name), []).append((int(r.start_year), int(r.end_year), None if r.gvkey == "UNMAPPED" else r.parent_name))
alias = pd.read_csv(os.path.join(ROOT, "data", "external", "inspection_company_aliases.csv"))
alias["prefix"] = alias.name_starts_with.map(key)
alias["start"], alias["end"] = pd.to_datetime(alias.start_date), pd.to_datetime(alias.end_date.replace("2099-12-31", "2100-01-01"))
alias = alias.loc[alias.prefix.str.len().sort_values(ascending=False).index]


def by_label(label):
    lab = str(label).upper()
    return {c for c, n in name_of.items() if lab in str(n).upper()}


fei_name = status.groupby("FEI Number")["Legal Name"].agg(lambda s: s.mode().iat[0]).to_dict()


def is_listed(cik, d):
    if (cik, d.year) in in_universe:
        return True
    if cik in sic_of:                     # a column 2 company outside its listed years
        return False
    return s19.listing_status(s19.fetch_submissions(cik), d)[0] == "YES"


SMITHS_SITE, SMITHS_DATE = "3012307300", pd.Timestamp("2022-01-06")      # script 19 CASE_OVERRIDES: Smiths Medical until ICU bought it


def assign(legal, fei, d):
    """(cik or None, how). Warning letter file rules first, then wider name rules limited to its companies."""
    if fei == SMITHS_SITE and d < SMITHS_DATE:
        return None, "Warning letter file rule: not publicly traded on this date"
    blocked = False
    for name in (legal, fei_name.get(fei)):
        if name in s19.C:
            res = s19.classify(name, d, lambda c: ("", ""))
            if res["us_listed_at_letter"].startswith("Yes"):
                return int(res["sec_cik"]), "1 Warning letter file ownership rule for this name or site"
            blocked = True                  # a letter rule can stop short of a later owner, so keep looking
            break
    k = key(legal)
    y = d.year
    cands, how = None, None
    for r in alias.itertuples():
        if (k == r.prefix or k.startswith(r.prefix + " ")) and r.start <= d < r.end:
            cands, how = by_label(r.listed_company), "4 Alias table (subsidiary or acquisition)"
            break
    if cands is None:
        for a, b, parent in over_rules.get(k, []):
            if a <= y <= b:
                if parent is None:
                    return None, "Project override: no listed company"
                cands, how = keys.get(key(parent)) or by_label(parent), "2 Project crosswalk or override"
    if cands is None and k in cw_map:
        cands, how = cw_map[k], "2 Project crosswalk or override"
    if cands is None and k in keys:
        cands, how = keys[k], "3 Exact current or former SEC name"
    if cands is None:
        words = k.split()
        for n in range(len(words) - 1, 0, -1):
            cand = " ".join(words[:n])
            if cand in prefix_keys:
                cands, how = prefix_keys[cand], "5 Company name starts the site name"
                break
    if not cands:
        return (None, "Warning letter file rule: not publicly traded on this date") if blocked else (None, "No match")
    live = [c for c in cands if is_listed(c, d)]
    return (live[0], how) if live else (None, "Matched company not publicly traded on this date")


res = [assign(n, f, e) for n, f, e in zip(insp.legal_name, insp.fei, insp.end)]
insp["cik"] = [r[0] for r in res]
insp["how"] = [r[1] for r in res]
insp["company"] = insp.cik.map(name_of)
insp["sic"] = insp.cik.map(sic_of)
insp["lasik"] = insp.cik.isin(s19.DEVICE_USER_ONLY)
insp["in2"] = [(c, y) in in_universe for c, y in zip(insp.cik, insp.year)]
insp["in4"] = insp.cik.isin(SET4)
insp["in3"] = insp.in2 & insp.cik.isin(SET3)
print(insp.how.value_counts())

# -------------------------------------------------------------
# 4. Tie each of the 1,760 letters to its inspection
# -------------------------------------------------------------
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = re.compile(rf"\b(?:{MONTHS})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+(?:19|20)\d{{2}}\b", re.I)
man = pd.read_csv(os.path.join(WL, "warning_letter_texts_manifest_2026-10-19.csv"), dtype=str)
man["case"] = clean_id(man.case_id)
text_path = {c: os.path.join(WL, t) for c, t in zip(man.case, man.text_file) if isinstance(t, str)}
log = pd.read_excel(os.path.join(PROC, "warning_letter_pdf_log_2026-09-26.xlsx"), dtype=str)
log["case"] = clean_id(log.case_id)
pdf_path = {c: os.path.join(RAW, "fda_warning_letter_pdfs", os.path.basename(p)) for c, p in zip(log.case, log.pdf_file) if isinstance(p, str)}


def letter_text(case):
    p = text_path.get(case)
    if p and os.path.exists(p):
        return open(p, errors="ignore").read(), "text"
    p = pdf_path.get(case)
    if p and os.path.exists(p):
        try:
            return " ".join((pg.extract_text() or "") for pg in PdfReader(p).pages[:3]), "pdf"
        except Exception:
            return None, None
    return None, None


def cited(case, letter):
    """(letter cites an inspection?, last date in the sentence that describes it, source)."""
    s, src = letter_text(case)
    if not s or len(s) < 300:
        return None, pd.NaT, None
    s = re.sub(r"\s+", " ", s)[:9000]
    for sent in re.split(r"(?<=[a-z\)])\.\s", s):
        if re.search(r"inspect(ed|ion|ors?)", sent, re.I):
            ds = [pd.to_datetime(re.sub(r"(st|nd|rd|th),?|,|\.", " ", x), errors="coerce") for x in DATE.findall(sent)]
            ds = [x for x in ds if pd.notna(x) and x < letter]
            if ds:
                return True, max(ds), src
    return bool(re.search(r"inspect(ed|ion)", s, re.I)), pd.NaT, src


feis = status.groupby("case")["FEI Number"].agg(lambda s: sorted(set(s))).to_dict()
by_fei = {k: g.sort_values("end") for k, g in insp.groupby("fei")}
rows = []
for r in letters.itertuples():
    d = r.date
    gs = [by_fei[f] for f in feis.get(r.case, []) if f in by_fei]
    g = pd.concat(gs).sort_values("end") if gs else insp.iloc[0:0]
    use_text = r.c5                                   # letter texts were collected for the listed companies
    cites, txt, src = cited(r.case, d) if use_text else (None, pd.NaT, None)
    t0, basis = None, "None"
    if pd.notna(txt) and len(g):
        near = g[(g.end - txt).abs() <= pd.Timedelta(days=14)]
        if len(near):
            t0, basis = near.iloc[(near.end - txt).abs().values.argmin()], "A. Date matches the letter"
    pre = g[g.end <= d]
    if t0 is None and len(pre):
        recent = pre[pre.end >= d - pd.Timedelta(days=548)]
        oai = recent[recent.outcome == "OAI"]
        last12 = recent[recent.end >= d - pd.Timedelta(days=365)]
        if len(oai):
            t0, basis = oai.iloc[-1], "B. Last OAI at the site within 18 months"
        elif len(last12):
            t0, basis = last12.iloc[-1], "C. Last inspection within 12 months, not OAI"
    post = g[g.end > d]
    why = ""
    if t0 is None:
        if pd.notna(txt) and txt < WIN_A:
            why = "Inspection ended before the sample window"
        elif cites is False:
            why = "Letter cites no inspection"
        elif cites is True:
            why = "Letter cites an inspection; not on the Dashboard for this site"
        elif r.c5:
            why = "No letter text to check; no Dashboard inspection in the prior 12 months"
        else:
            why = "No Dashboard inspection at the site in the prior 12 months (letter text not collected)"
    rows.append(dict(case=r.case, feis="; ".join(feis.get(r.case, [])), text_date=txt, text_src=src, basis=basis, why=why,
                     insp_id=None if t0 is None else t0["Inspection ID"], insp_end=pd.NaT if t0 is None else t0.end,
                     outcome=None if t0 is None else t0.outcome, lag=None if t0 is None else (d - t0.end).days,
                     next_end=post.iloc[0].end if len(post) else pd.NaT, next_outcome=post.iloc[0].outcome if len(post) else None))
t = letters.merge(pd.DataFrame(rows), on="case")
t["group"] = t.c5.map({True: "c5", False: "c6"})
t["year"] = t.date.dt.year
tied5 = set(t.insp_id[t.c5].dropna())
tied6 = set(t.insp_id[~t.c5].dropna())
insp["letter_col"] = ["5" if i in tied5 else ("6" if i in tied6 else "") for i in insp["Inspection ID"]]
print(t.groupby("group").basis.value_counts())
print(t[t.c5].lag.describe())

# -------------------------------------------------------------
# 5. Summary tab
# -------------------------------------------------------------
YEARS = sorted(wl_year.Year)
SIC_TEXT = s19.SIC_TEXT_FULL
GROUPS = [
    ("1", lambda d: d, "1. FDA device inspections (all inspected firms, public and private; each inspection counted once; links to column 1 of the warning letter file)"),
    ("2", lambda d: d[d.in2], f"2. Inspections at US publicly traded medical device companies (the companies in column 2 of the warning letter file: SEC codes {SIC_TEXT}; counted only in years the company is in that column)"),
    ("3", lambda d: d[d.in3], "3. Inspections at the column 2 companies that received a warning letter (the 76 companies in column 3 of the warning letter file, in any year they were publicly traded; a subset of inspection column 2)"),
    ("4", lambda d: d[d.in4], "4. Inspections at all companies that received a warning letter as device makers/sellers (the 112 companies in column 4 of the warning letter file: column 3 plus diversified parents such as J&J, Abbott, Danaher; any year they were publicly traded)"),
    ("5", lambda d: d[d.letter_col == "5"], "5. Inspections tied to a column 5 warning letter (the inspection that led to one of the 214 letters; counted in the year the inspection ended; several letters can share one inspection)"),
    ("6", lambda d: d[d.letter_col == "6"], "6. Inspections tied to a column 6 warning letter only (letters to private or non-US-listed companies, unconfirmed recipients, LASIK chains)"),
    ("7", lambda d: d[d.letter_col == ""], "7. Inspections with no warning letter tied to them (inspection columns 5 + 6 + 7 = inspection column 1)"),
]


def group_cols(tag, d):
    return {tag: len(d), f"{tag}-NAI": int((d.outcome == "NAI").sum()), f"{tag}-VAI": int((d.outcome == "VAI").sum()), f"{tag}-OAI": int((d.outcome == "OAI").sum())}


rows = []
for y in YEARS:
    d = insp[insp.year == y]
    w = wl_year[wl_year.Year == y].iloc[0]
    row = {"Year": y, "WL1": int(w.c1), "WL2": int(w.c2), "WL3": int(w.c3), "WL4": int(w.c4), "WL5": int(w.c5), "WL6": int(w.c6)}
    for tag, f, _ in GROUPS:
        row.update(group_cols(tag, f(d)))
    row["cos2"] = d[d.in2].cik.nunique()
    row["cos4"] = d[d.in4].cik.nunique()
    note = []
    if y == 2008:
        note.append(f"Partial year: window starts {WIN_A:%b %d, %Y}, the first letter in the warning letter file.")
    if y == 2026:
        note.append(f"Partial year: window ends {WIN_B:%b %d, %Y}, the last letter in the warning letter file. Many inspections from this year have no final outcome yet.")
    if y in (2024, 2025):
        note.append("Recent year: FDA is still finalizing classifications, so counts can rise.")
    if y in (2020, 2021):
        note.append("Low inspection counts during the COVID-19 period.")
    row["notes"] = " ".join(note) or "Full year."
    rows.append(row)
S = pd.DataFrame(rows)
for tag, _, _ in GROUPS:                                   # identity checks
    assert (S[tag] == S[f"{tag}-NAI"] + S[f"{tag}-VAI"] + S[f"{tag}-OAI"]).all(), tag
assert (S["1"] == S["5"] + S["6"] + S["7"]).all()
assert (S.WL5 + S.WL6 == S.WL1).all()

HEAD = {"Year": "Year"}
for c, txt in [("WL1", "Warning letter file: column 1 (letters issued)"), ("WL2", "Warning letter file: column 2 (publicly traded device companies)"),
               ("WL3", "Warning letter file: column 3 (device companies with a letter)"), ("WL4", "Warning letter file: column 4 (all companies with a letter)"),
               ("WL5", "Warning letter file: column 5 (letters counted)"), ("WL6", "Warning letter file: column 6 (letters not counted)")]:
    HEAD[c] = txt
for tag, _, txt in GROUPS:
    HEAD[tag] = txt
    for o in OUT:
        HEAD[f"{tag}-{o}"] = f"{tag}. {o}"
HEAD["cos2"] = "Column 2 companies inspected that year (out of the warning letter file's column 2)"
HEAD["cos4"] = "Column 4 companies inspected that year"
HEAD["notes"] = "Data certainty comments"
order = list(HEAD)
S = S[order]
tot = {c: (S[c].sum() if c not in ("Year", "notes") else "") for c in order}
tot.update(Year="Total: sum of the years", notes="Adds the yearly rows. For company columns this counts company-YEARS, as in the warning letter file.")
unq = dict(tot)
unq.update(Year="Total: unique companies, 2008-2026", WL2=int(wl_unq.c2), WL3=int(wl_unq.c3), WL4=int(wl_unq.c4),
           cos2=insp[insp.in2].cik.nunique(), cos4=insp[insp.in4].cik.nunique(),
           notes="Counts each company once across the window. Inspection counts do not change between the two total rows.")
S_out = pd.concat([S, pd.DataFrame([tot, unq])], ignore_index=True).rename(columns=HEAD)

# -------------------------------------------------------------
# 6. Time tab
# -------------------------------------------------------------


def lag_block(g, tag):
    x = g.lag.dropna().astype(float)
    r = {f"{tag} letters": len(g), f"{tag} tied": len(x), f"{tag} not tied": len(g) - len(x)}
    r.update({f"{tag} {o}": int((g.outcome == o).sum()) for o in OUT[::-1]})
    r.update({f"{tag} p25": x.quantile(.25) if len(x) else None, f"{tag} median": x.median() if len(x) else None, f"{tag} p75": x.quantile(.75) if len(x) else None})
    return r


T = []
for y in YEARS + ["Total"]:
    g = t if y == "Total" else t[t.year == y]
    row = {"Year": y if y != "Total" else "Total, all years"}
    row.update(lag_block(g, "All")); row.update(lag_block(g[g.c5], "C5")); row["C5 date-confirmed"] = int((g.c5 & g.basis.str.startswith("A")).sum())
    row.update(lag_block(g[~g.c5], "C6"))
    T.append(row)
T = pd.DataFrame(T)
assert T.loc[T.Year != "Total, all years", "C5 letters"].tolist() == wl_year.c5.astype(int).tolist()
assert T.loc[T.Year != "Total, all years", "C6 letters"].tolist() == wl_year.c6.astype(int).tolist()
tname = {"All": "column 1", "C5": "column 5", "C6": "column 6"}
ren = {}
for k, v in tname.items():
    ren.update({f"{k} letters": f"Warning letters, {v} of the warning letter file", f"{k} tied": f"{v}: letters tied to an inspection", f"{k} not tied": f"{v}: letters with no inspection found",
                f"{k} OAI": f"{v}: inspection outcome OAI", f"{k} VAI": f"{v}: inspection outcome VAI", f"{k} NAI": f"{v}: inspection outcome NAI",
                f"{k} p25": f"{v}: days, inspection end to letter, 25th percentile", f"{k} median": f"{v}: days, inspection end to letter, MEDIAN", f"{k} p75": f"{v}: days, inspection end to letter, 75th percentile"})
ren["C5 date-confirmed"] = "column 5: tied inspections whose date matches the letter itself"
T_out = T.rename(columns=ren)

# -------------------------------------------------------------
# 7. Footnotes and method
# -------------------------------------------------------------
c5, c6 = t[t.c5], t[~t.c5]
sum1, sum5, sum6, sum7 = int(S["1"].sum()), int(S["5"].sum()), int(S["6"].sum()), int(S["7"].sum())
both = len(tied5 & tied6)
why5 = c5.why[c5.why != ""].value_counts()
why_txt = "; ".join(f"{v} - {k.lower()}" for k, v in why5.items())
share_dates = c5.basis.str.startswith("A").sum()
oai_a = (c5[c5.basis.str.startswith("A")].outcome == "OAI").sum()
pub_sample = set(clean_id(man.case_id[pd.to_numeric(man.in_project_sample) == 1]))
overlap, only206, only214 = len(pub_sample & c5_cases), len(pub_sample - c5_cases), len(c5_cases - pub_sample)
n_rule = insp[insp.in2 | insp.in4].how.value_counts()
n_alias = int(n_rule.filter(like="4 Alias").sum())
n_any = int((insp.in2 | insp.in4).sum())
foot = [
    "Footnotes",
    f"1. How the two files link. The warning letter file counts LETTERS; this file counts the INSPECTIONS behind them, over the same window ({WIN_A:%b %d, %Y} to {WIN_B:%b %d, %Y}), the same calendar years, and the same companies. Each inspection column carries the number of the warning letter column it matches, and the letter counts are repeated on the left of this tab so the two can be read side by side. Letter to inspection: column 1 ({int(wl_tot.c1):,} letters) = column 5 ({int(wl_tot.c5)}) + column 6 ({int(wl_tot.c6):,}). Inspection counterpart: column 1 ({sum1:,} inspections) = column 5 ({sum5}) + column 6 ({sum6}) + column 7 ({sum7:,}). Column 7 has no counterpart in the letter file: it is the inspections that produced no warning letter, which is why inspections far outnumber letters. The letter file's columns are not changed here; they are read directly from it and checked year by year when this file is built.",
    f"2. Letters and inspections do not map one to one, so inspection columns 5 and 6 are not equal to letter columns 5 and 6. Of the {len(c5)} column 5 letters, {int(c5.lag.notna().sum())} are tied to an inspection and {int(c5.lag.isna().sum())} are not ({why_txt}). Those {int(c5.lag.notna().sum())} letters trace to {len(tied5)} distinct inspections, because one inspection can lead to more than one letter and a letter can name several facilities. {int(c6.lag.notna().sum()):,} of the {len(c6):,} column 6 letters are tied to an inspection, tracing to {len(tied6 - tied5)} further inspections. {both} inspection(s) tied to both a column 5 and a column 6 letter are counted in column 5. Yearly rows also differ because a letter is counted in the year it was issued and its inspection in the year it ended: a letter issued in January usually traces to an inspection from the prior year. The 'Time to letter by year' tab is arranged by letter year, so its letter counts match columns 1, 5 and 6 of the letter file in every year.",
    f"3. Window cut. The FDA Inspections export held {n_dash:,} device inspections. {n_before:,} ended before {WIN_A:%b %d, %Y} and {n_after:,} ended after {WIN_B:%b %d, %Y}; both were removed, leaving {sum1:,}. Inspections are placed by inspection END date. The fiscal-year output built earlier is replaced by this file; inspection counts here use calendar years to match the letter file, so single years differ from any fiscal-year figure.",
    f"4. Outcomes: NAI = No Action Indicated, VAI = Voluntary Action Indicated, OAI = Official Action Indicated. These are FDA's FINAL classifications. An inspection covering several project areas is counted once at its worst device classification (OAI, then VAI, then NAI). Outcomes are only shown once FDA has finalized every project area of an inspection, so the most recent inspections can be missing.",
    f"5. Time to letter. Inspection end date to the letter date on the warning letter file. Inspections are matched by FDA site number (FEI), using every site named on the letter. Tied inspection, in order: A = a site inspection ending within 14 days of the inspection date quoted in the letter itself (text or PDF; column 5 letters only); B = otherwise the last OAI at the site in the 18 months before the letter; C = otherwise the last inspection at the site in the 12 months before the letter. For column 5, {share_dates} of the {int(c5.lag.notna().sum())} tied letters are confirmed by rule A, and {oai_a} of those {share_dates} inspections are OAI. Rule B looks for OAIs, so the OAI share of all tied letters overstates it; the rule A figure is the cleaner read. Column 6 letters use rules B and C only, because letter texts were not collected for them, so column 6 timing is less certain.",
    f"6. Company link. Inspection records carry no SEC code or ticker. The warning letter file's dated ownership rules were applied first, at the inspection end date, to every FDA name or site in that file. Other site names were then linked only to companies already in columns 2 or 4 of the letter file, so no new companies enter: project crosswalk and overrides, exact current or former SEC name, the alias table for subsidiaries and acquisitions, then a company name that starts the site name. {n_alias} of the {n_any:,} inspections in columns 2-4 rely on the alias table (data/external/inspection_company_aliases.csv). Its ownership dates were checked against the letter file's rules, SEC delisting filings and company filings or releases; the evidence for each row is in that file, and one row (Biosense Webster) has no separate source. Columns 2-4 are a floor: a subsidiary with an unrelated name can be missed. LASIK chains are excluded from columns 3-5, as in the letter file.",
    f"7. Warning letter file vs. the event-study sample. This file follows column 5 ({len(c5_cases)} letters). The earlier event-study list held 206 gvkey-linked letters: {overlap} were in both, {only206} in the 206 only, and {only214} in column 5 only. Every difference is explained in warning_letter_sample_reconciliation_2026-11-06.xlsx, and the event-date file is now rebuilt on column 5 (letter_event_dates_column5_2026-11-06.csv).",
]
how = [
    ("1. FDA device inspections", "Database", "FDA Data Dashboard - Inspections (datadashboard.fda.gov/oii/cd/inspections.htm), 'Entire Inspections Dataset' export, pulled by scripts/25_fetch_fda_dashboard_inspections.py."),
    ("", "Filters used", "Product Type = Devices."),
    ("", "What we got", f"{n_dash:,} device inspections (rows are per project area, so inspections are counted by Inspection ID)."),
    ("", "These are not EIRs", "The Dashboard gives one summary line per inspection (site, dates, project area, classification). Establishment Inspection Reports are not in this data; they are available by FOIA request."),
    ("", "Not on the Dashboard", "State inspections, pre-approval inspections, mammography facility inspections, nonclinical labs, inspections awaiting a final enforcement action, and inspections not yet fully classified. MDSAP audits were removed by FDA."),
    ("2. Sample window", "Window", f"{WIN_A:%b %d, %Y} to {WIN_B:%b %d, %Y}: the first and last letter dates in the warning letter file. Inspections are kept if their END date falls inside it. See footnote 3."),
    ("", "Year basis", "Calendar year of the inspection end date, matching the warning letter file. FDA's own fiscal year is kept on the inspection tab for reference only."),
    ("3. Link to the warning letter file", "Source of the letter counts", "data/processed/warning_letters_summary_by_year_2026-09-27.xlsx. Letter counts, company counts, and each letter's column 5 status are read from it, not rebuilt. The build stops if any total or year fails to match."),
    ("", "Letter sample", f"{int(wl_tot.c1):,} letters; {int(wl_tot.c5)} in column 5; {int(wl_tot.c6):,} in column 6."),
    ("", "Company sample", f"Column 2: {int(wl_unq.c2)} unique companies. Column 3: {int(wl_unq.c3)}. Column 4: {int(wl_unq.c4)}. No other company is used."),
    ("4. Matching inspections to companies", "Method", "See footnote 6. The rule that linked each inspection is shown on the 'Inspections at listed cos' tab."),
] + [("", f"Link rule: {k}", f"{v:,} inspections in columns 2-4") for k, v in sorted(n_rule.items())] + [
    ("", "Listing test", "An inspection counts for a company only if that company was publicly traded on the inspection date. For column 2 companies this uses the letter file's list of companies by year; for diversified parents, the same SEC filing test as script 19."),
    ("5. Each column", "Column 1", "Every device inspection in the window. Same role as column 1 of the letter file: the full population, public and private."),
    ("", "Column 2", "Inspections where the inspected site belonged to a company in the letter file's column 2 for that year."),
    ("", "Column 3", "Column 2 inspections at the companies that received a letter (letter file column 3). The company is included in every year it is listed, not only the year of its letter, so the file shows inspections that did and did not lead to letters."),
    ("", "Column 4", "Inspections at the column 3 companies plus diversified parents that received device letters (letter file column 4), in any year they were publicly traded. Columns 3 and 4 overlap: column 3 is inside column 4."),
    ("", "Column 5", "The distinct inspections tied to the letter file's column 5 letters. See footnote 5 for the rules."),
    ("", "Column 6", "The distinct inspections tied to column 6 letters and not to a column 5 letter."),
    ("", "Column 7", "All remaining inspections: no warning letter tied to them. Columns 5 + 6 + 7 = column 1 in every year."),
    ("6. Time to letter by year tab", "What it shows", "Arranged by LETTER year, so the letter rows equal columns 1, 5 and 6 of the letter file. Letters tied + letters not tied = letters issued. OAI + VAI + NAI = letters tied. Medians are of the letters tied to an inspection."),
    ("7. Detail tabs", "All letters with inspection", "One row per letter in the letter file (all 1,760), same first columns as its 'All letters with gvkey' tab, plus the tied inspection, its outcome, the days to the letter and the basis, so any count can be filtered and rebuilt."),
    ("", "Inspections at listed cos", "One row per inspection in columns 2-6, with company, SEC code, columns it counts in and link rule."),
    ("8. Known limitations", "Text", "Column 1-7 outcomes are FDA's. Company links in columns 2-4 are a floor. FDA shows CURRENT firm names, so where the letter file has no dated rule an older inspection can carry a later owner's name. Labcorp's 2011 letter is still marked to verify in the letter file."),
    ("9. To repeat", "Steps", "1) Run scripts/25_fetch_fda_dashboard_inspections.py. 2) Run scripts/26_build_inspection_summary.py with the same warning letter file. Needs pandas, openpyxl, requests, websocket-client, pypdf, matplotlib."),
    ("Built", "", stamp),
]
how = pd.DataFrame(how, columns=["Step", "Item", "Detail"])

# -------------------------------------------------------------
# 8. Detail tabs and workbook
# -------------------------------------------------------------
L = pd.DataFrame({
    "FDA case #": t.case, "Letter date": t.date.dt.strftime("%Y-%m-%d"), "Year": t.year,
    "Company that received the letter (FDA name)": t.iloc[:, 3],
    "Publicly traded in the US on the letter date?": t["Publicly traded in the US on the letter date?"],
    "Counted in column 5?": t["Counted in column 5?"],
    "Publicly traded company (the recipient itself or its parent)": t["Publicly traded company (the recipient itself or its parent)"],
    "gvkey (Compustat)": t["gvkey (Compustat)"], "FEI number(s) on the letter": t.feis,
    "Tied inspection ID": t.insp_id, "Inspection end date": t.insp_end.dt.strftime("%Y-%m-%d"), "Inspection outcome": t.outcome,
    "Days, inspection end to letter": t.lag, "How the inspection was tied": t.basis, "Inspection date quoted in the letter": pd.to_datetime(t.text_date).dt.strftime("%Y-%m-%d"),
    "Why no inspection was found": t.why, "Next inspection end date at the site": t.next_end.dt.strftime("%Y-%m-%d"), "Next inspection outcome": t.next_outcome})
keep = insp[insp.in2 | insp.in4 | (insp.letter_col != "")].sort_values(["company", "end"])
I = pd.DataFrame({
    "Inspection ID": keep["Inspection ID"], "FEI number": keep.fei, "Inspected firm (FDA name)": keep.legal_name, "City": keep.city, "Country": keep.country,
    "Inspection end date": keep.end.dt.strftime("%Y-%m-%d"), "Year": keep.year, "FDA fiscal year": keep.fiscal_year, "Outcome": keep.outcome, "Project area(s)": keep.project_areas,
    "Publicly traded company": keep.company, "SEC code": keep.sic, "In column 2?": keep.in2.map({True: "Yes", False: ""}), "In column 3?": keep.in3.map({True: "Yes", False: ""}),
    "In column 4?": keep.in4.map({True: "Yes", False: ""}), "Tied to a letter in column": keep.letter_col, "How the company was linked": keep.how})

path = os.path.join(PROC, f"device_inspections_summary_by_year_{stamp}.xlsx")
with pd.ExcelWriter(path, engine="openpyxl") as xw:
    S_out.to_excel(xw, sheet_name="Summary by year", index=False)
    T_out.to_excel(xw, sheet_name="Time to letter by year", index=False)
    how.to_excel(xw, sheet_name="How the data was pulled", index=False)
    L.to_excel(xw, sheet_name="All letters with inspection", index=False)
    I.to_excel(xw, sheet_name="Inspections at listed cos", index=False)
    widths = {"How the data was pulled": [32, 30, 110], "All letters with inspection": [11, 12, 7, 42, 16, 16, 34, 11, 16, 12, 12, 10, 11, 32, 12, 40, 12, 10],
              "Inspections at listed cos": [11, 13, 40, 16, 14, 12, 7, 8, 8, 32, 32, 8, 8, 8, 8, 9, 40]}
    for name, w_list in widths.items():
        ws = xw.book[name]
        for i, w in enumerate(w_list, 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = w
    for name in ("Summary by year", "Time to letter by year"):
        ws = xw.book[name]
        for i in range(1, ws.max_column + 1):
            head = str(ws.cell(1, i).value)
            ws.column_dimensions[ws.cell(1, i).column_letter].width = 22 if len(head) > 40 else (70 if head == "Data certainty comments" else (16 if i == 1 else 9 if len(head) < 12 else 14))
    for ws in xw.book.worksheets:
        ws.freeze_panes = "B2" if ws.title in ("Summary by year", "Time to letter by year") else "A2"
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in ws[1]:
            c.font = Font(bold=True)
    for name in ("All letters with inspection", "Inspections at listed cos"):
        ws = xw.book[name]
        ws.auto_filter.ref = ws.dimensions
    ws = xw.book["Summary by year"]
    ws.row_dimensions[1].height = 230
    for r in (len(S_out), len(S_out) + 1):
        for c in ws[r]:
            c.font = Font(bold=True)
    r0 = ws.max_row + 2
    for i, text in enumerate(foot):
        ws.merge_cells(start_row=r0 + i, start_column=1, end_row=r0 + i, end_column=20)
        c = ws.cell(r0 + i, 1, text)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.font = Font(bold=(i == 0), italic=(i > 0))
        ws.row_dimensions[r0 + i].height = 15 if i == 0 else 15 * (len(text) // 200 + 1)
    ws = xw.book["Time to letter by year"]
    ws.row_dimensions[1].height = 105
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
print("saved", path)

# -------------------------------------------------------------
# 9. Figures
# -------------------------------------------------------------
INK, MUTED, GRID, BG = "#0b0b0b", "#52514e", "#e6e5e0", "#ffffff"
COL = {"OAI": "#2a78d6", "VAI": "#eb6834", "NAI": "#1baf7a"}
STACK = ["OAI", "VAI", "NAI"]
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.edgecolor": GRID, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})


def style(ax):
    ax.yaxis.grid(True, color=GRID, linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)


fig, axes = plt.subplots(2, 1, figsize=(9, 7.2), sharex=True)
for ax, g, title in [(axes[0], insp, "Column 1: all FDA device inspections"), (axes[1], insp[insp.in2], "Column 2: inspections at US publicly traded medical device companies")]:
    c = g.groupby("year").outcome.value_counts().unstack(fill_value=0).reindex(YEARS, fill_value=0)
    bottom = 0
    for o in STACK:
        ax.bar(c.index, c[o], bottom=bottom, width=.72, color=COL[o], label=o, edgecolor=BG, linewidth=1)
        bottom = bottom + c[o]
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold")
    style(ax)
axes[0].legend(frameon=False, ncol=3, loc="upper right")
axes[1].set_xticks(YEARS)
axes[1].set_xticklabels([f"{y % 100:02d}" for y in YEARS])
axes[1].set_xlabel("Calendar year of inspection end date. 2008 and 2026 are partial years.")
fig.supylabel("Inspections", color=MUTED, fontsize=10)
fig.suptitle("FDA device inspections by outcome", x=.075, ha="left", fontsize=13, fontweight="bold")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "device_inspections_by_outcome.png"), dpi=200, facecolor=BG)

found = c5[c5.lag.notna()]
ev = c5[["case", "date", "feis"]].assign(fei=c5.feis.str.split("; ")).explode("fei").merge(insp[["fei", "end", "outcome", "Inspection ID"]], on="fei")
ev["month"] = ((ev.end - ev.date).dt.days / 30.44).apply(lambda v: int(v // 1))
ev = ev[ev.month.between(-24, 23)]
fig, axes = plt.subplots(2, 1, figsize=(9, 7.2))
ax = axes[0]
ax.hist((found.lag.astype(float) / 30.44).clip(upper=16.99), bins=list(range(0, 18)), color=COL["OAI"], edgecolor=BG, linewidth=1.2, rwidth=.92)
med = found.lag.astype(float).median()
ax.axvline(med / 30.44, color=INK, linewidth=1.2, linestyle="--")
ax.text(5.15, ax.get_ylim()[1] * .9, f"Median {med:.0f} days (dashed line)", color=INK)
ax.set_xticks(range(0, 18))
ax.set_title(f"Inspection end to warning letter: {len(found)} of {len(c5)} column 5 letters", loc="left", fontsize=11, fontweight="bold")
ax.set_xlabel("Months from inspection end to letter (letters past 17 months are in the last bin)")
ax.set_ylabel("Letters")
ax = axes[1]
c = ev.groupby("month").outcome.value_counts().unstack(fill_value=0).reindex(range(-24, 24), fill_value=0)
bottom = 0
for o in STACK:
    ax.bar(c.index + .5, c.get(o, 0), bottom=bottom, width=.82, color=COL[o], label=o, edgecolor=BG, linewidth=.8)
    bottom = bottom + c[o]
ax.axvline(0, color=INK, linewidth=1.2, linestyle="--")
ax.text(.4, c.sum(axis=1).max() * .93, "Letter", color=INK)
ax.set_title("All inspections at the same sites, by month relative to the letter", loc="left", fontsize=11, fontweight="bold")
ax.set_xlabel("Months relative to the warning letter")
ax.set_ylabel("Inspections")
ax.legend(frameon=False, ncol=3, loc="upper right")
for ax in axes:
    style(ax)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "inspection_timing_around_letters.png"), dpi=200, facecolor=BG)

show = S[["Year", "1", "1-NAI", "1-VAI", "1-OAI", "2", "3", "4", "5", "6", "7", "cos2", "cos4"]]
print(show.to_string(index=False))
print(T[["Year", "C5 letters", "C5 tied", "C5 OAI", "C5 VAI", "C5 NAI", "C5 median", "C5 date-confirmed", "C6 letters", "C6 tied", "C6 median"]].to_string(index=False))
print(n_rule)
