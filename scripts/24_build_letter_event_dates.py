# =============================================================
# Script: 24_build_letter_event_dates.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: One row per warning letter in COLUMN 5 of the warning letter file
#          (214 letters) with the candidate event dates for the Stata event
#          study: letter issue date, first firm 8-K that mentions a warning
#          letter, FDA posting date (where the FDA page records it reliably),
#          and the first public date (earlier of 8-K and FDA posting, as in
#          BUS 776 A2). REBUILT 2026-11-29: post_date (day 0, the dissertation's
#          main event date) now comes from script 28 for 208 of 214 letters, and
#          the file carries FDA's own issue date, the inspection behind the letter
#          (script 29) and the close-out date. Rebuilt 2026-11-06: letter list, company and gvkey
#          now come from the warning letter file, not the 206-letter manifest
#          (see warning_letter_sample_reconciliation_2026-11-06.xlsx).
# Inputs:  data/processed/warning_letters_summary_by_year_2026-09-27.xlsx
#          data/processed/warning_letters_us_listing_status_2026-09-27.xlsx
#          data/warning_letters/warning_letter_texts_manifest_2026-10-19.csv
#          data/warning_letters/html/*.html
#          data/processed/8k_device_event_disclosures_2026-07-19.csv
#          data/combined_9_28_26.csv (gvkey-cik link; 10-Q/10-K flags)
#          data/raw/edgar_submissions_cache/ (SEC industry codes)
# Outputs: data/processed/letter_event_dates_column5_<date>.csv
# Notes:   FDA posting dates are taken only from pages on the current fda.gov
#          URL scheme (live site, 2021+; Wayback copies, ~2014-2020), where the
#          page carries a machine-readable publish timestamp. Pages on the old
#          /ICECI/ scheme (2008-~2016) show only "Page Last Updated", which can
#          be years after the letter, so post_date is left missing there.
#          Blank dates do not all mean the same thing. k8_searched = 0: script 15
#          never searched this filer (SEC code outside 3841-3845 and 2833-2836).
#          periodic_searched = 0: the firm is not in the 10-Q/10-K file.
#          post_searched = 0: no saved FDA page for this letter.
# =============================================================
import json, os, re, datetime as dt
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WL = os.path.join(ROOT, "data", "warning_letters")
PROC = os.path.join(ROOT, "data", "processed")


def cid(x):
    return x.astype(str).str.replace(r"\.0$", "", regex=True)


# the 214 column 5 letters, with the company and gvkey the warning letter file assigns
A = pd.read_excel(os.path.join(PROC, "warning_letters_summary_by_year_2026-09-27.xlsx"), sheet_name="All letters with gvkey", dtype=str)
A = A[A["Counted in column 5?"] == "Yes"].copy()
A["case_id"] = cid(A["FDA case #"])
st = pd.read_excel(os.path.join(PROC, "warning_letters_us_listing_status_2026-09-27.xlsx"), sheet_name="Letters with listing status", dtype=str)
st["case_id"] = cid(st["Case/Injunction ID"])
cik_of = st[st.sec_cik.notna()].groupby("case_id").sec_cik.first().astype(float).astype(int)
txt = pd.read_csv(os.path.join(WL, "warning_letter_texts_manifest_2026-10-19.csv"), dtype=str)
txt["case_id"] = cid(txt.case_id)
man = pd.DataFrame({
    "case_id": A.case_id, "gvkey": pd.to_numeric(A["gvkey (Compustat)"]),
    "company_name_compustat": A["Publicly traded company (the recipient itself or its parent)"],
    "recipient_name_fda": A["Company that received the letter (FDA name)"],
    "letter_date": pd.to_datetime(A["Letter date"]),
    "publicly_traded_in_letter_year": 1})
man["sec_cik"] = man.case_id.map(cik_of)
man = man.merge(txt[["case_id", "html_file", "source"]], on="case_id", how="left")
assert len(man) == 214 and man.sec_cik.notna().all() and man.gvkey.notna().all()

def post_date(row):
    h = row.html_file
    if not isinstance(h, str) or "new URL scheme" not in str(row.source) and row.source != "fda.gov (live)":
        return pd.NaT
    p = os.path.join(WL, h)
    if not os.path.exists(p):
        return pd.NaT
    s = open(p, encoding="utf-8", errors="ignore").read()
    stamps = re.findall(r'datetime="(\d{4}-\d\d-\d\d)T(\d\d):(\d\d)', s)
    # the letter-date stamp is midnight on the letter date; the publish stamp
    # carries a clock time on the posting day
    cands = [pd.Timestamp(d) for d, hh, mm in stamps
             if pd.Timestamp(d) >= row.letter_date and (hh, mm) != ("00", "00")]
    return min(cands) if cands else pd.NaT

man["post_date_page_stamp"] = man.apply(post_date, axis=1)     # the Nov 6 method, kept for comparison

# Day 0 = FDA posting date from script 28 (tab 'Posting and close-out dates' of the
# warning letter file): fda.gov tables (live and archived), FDA's 'posted' tag on the
# old letter pages, the publish timestamp on newer pages; first archived copy only
# as a flagged upper bound. Rebuilt 2026-11-29.
import glob
P = pd.read_csv(sorted(glob.glob(os.path.join(PROC, "letter_posting_closeout_dates_*.csv")))[-1], dtype=str)
P["case_id"] = cid(P.case_id)
P = P.set_index("case_id")
man["post_date"] = pd.to_datetime(man.case_id.map(P.posted))
man["post_source"] = man.case_id.map(P.posted_src).fillna("")
man["post_upper_bound"] = man.post_source.str.startswith("first archived copy").astype(int)
man["fda_issue_date"] = pd.to_datetime(man.case_id.map(P.fda_issue_date))
man["closeout_date"] = pd.to_datetime(man.case_id.map(P.closeout_date))
man["closeout_posted"] = pd.to_datetime(man.case_id.map(P.closeout_posted))
man["closeout_status"] = man.case_id.map(P.closeout_src).fillna("")
man["post_searched"] = 1          # every letter was searched by script 28
# inspection behind the letter (script 29)
T = pd.read_csv(sorted(glob.glob(os.path.join(PROC, "letter_inspection_timeline_*.csv")))[-1], dtype=str)
T["case_id"] = cid(T.case_id)
T = T.set_index("case_id")
man["insp_start"] = pd.to_datetime(man.case_id.map(T.start))
man["insp_end"] = pd.to_datetime(man.case_id.map(T.end))
man["insp_outcome"] = man.case_id.map(T.outcome).fillna("")
man["insp_tie"] = man.case_id.map(T.basis).fillna("None").str[:1].replace("N", "")
man["insp_id"] = man.case_id.map(T.iid).fillna("").str.replace(r"\.0$", "", regex=True)
# the letter's own date for the 8-K search window: FDA's issue date when it is earlier
# than the Dashboard date (Ocular Therapeutix: the Dashboard dates the close-out)
man["letter_date_search"] = man[["letter_date", "fda_issue_date"]].min(axis=1)

# 8-Ks that mention a warning letter, linked to gvkey through CIK
k = pd.read_csv(os.path.join(ROOT, "data", "processed", "8k_device_event_disclosures_2026-07-19.csv"))
k = k[(k.flag_warning_letter == True) & (k.is_device_domain == True)].copy()
k["file_date"] = pd.to_datetime(k.file_date)
link = pd.read_csv(os.path.join(ROOT, "data", "combined_9_28_26.csv"), usecols=["gvkey", "cik"], low_memory=False).drop_duplicates()
link = pd.concat([link, man[["gvkey", "sec_cik"]].rename(columns={"sec_cik": "cik"})]).drop_duplicates()
k = k.merge(link, on="cik", how="inner")


def sic_of(cik):
    p = os.path.join(ROOT, "data", "raw", "edgar_submissions_cache", f"{cik}.json")
    try:
        return int(json.load(open(p)).get("sic") or 0)
    except (OSError, ValueError):
        return 0


man["k8_searched"] = [int(3841 <= s_ <= 3845 or 2833 <= s_ <= 2836) for s_ in map(sic_of, man.sec_cik)]

def first_8k(row):
    g = k[(k.gvkey == row.gvkey) &
          (k.file_date >= row.letter_date_search - pd.Timedelta(days=7)) &
          (k.file_date <= row.letter_date_search + pd.Timedelta(days=90))]
    if g.empty:
        return pd.Series({"k8_date": pd.NaT, "k8_items": None, "k8_url": None})
    g = g.sort_values("file_date").iloc[0]
    return pd.Series({"k8_date": g.file_date, "k8_items": g["items"], "k8_url": g.url})

man = pd.concat([man, man.apply(first_8k, axis=1)], axis=1)
man["first_public_date"] = man[["k8_date", "post_date"]].min(axis=1)

# Third channel: first 10-Q/10-K filed 0-135 days after the letter whose MD&A or
# risk factors substantively discuss a warning letter (script 17/18 flags), for a
# period ending no more than one quarter before the letter. Kept as a separate
# tier: it is usually ~2 months after the letter, and for pre-2014 letters FDA's
# (unobserved) posting may have come first.
comb = pd.read_csv(os.path.join(ROOT, "data", "combined_9_28_26.csv"), low_memory=False,
                   usecols=["gvkey", "form", "filing_date", "period_end", "warning_letter_substantive_total"])
comb["filing_date"] = pd.to_datetime(comb.filing_date)
comb["period_end"] = pd.to_datetime(comb.period_end)
man["periodic_searched"] = man.gvkey.isin(comb.gvkey).astype(int)
comb = comb[comb.warning_letter_substantive_total > 0]

def first_periodic(row):
    g = comb[(comb.gvkey == row.gvkey) &
             (comb.filing_date >= row.letter_date) &
             (comb.filing_date <= row.letter_date + pd.Timedelta(days=135)) &
             (comb.period_end >= row.letter_date - pd.Timedelta(days=92))]
    if g.empty:
        return pd.Series({"periodic_date": pd.NaT, "periodic_form": None})
    g = g.sort_values("filing_date").iloc[0]
    return pd.Series({"periodic_date": g.filing_date, "periodic_form": g.form})

man = pd.concat([man, man.apply(first_periodic, axis=1)], axis=1)
man["first_disclosure_date"] = man[["k8_date", "post_date", "periodic_date"]].min(axis=1)
man["day0_tier"] = 0
man.loc[man.first_disclosure_date.notna(), "day0_tier"] = 2
man.loc[man.first_public_date.notna(), "day0_tier"] = 1
man["periodic_lag_days"] = (man.periodic_date - man.letter_date).dt.days
man["day0_source"] = pd.Series(pd.NA, index=man.index, dtype="object")
man.loc[man.first_public_date.notna() & (man.first_public_date == man.k8_date), "day0_source"] = "8-K"
man.loc[man.first_public_date.notna() & (man.first_public_date == man.post_date) & man.day0_source.isna(), "day0_source"] = "FDA posting"
man["k8_lag_days"] = (man.k8_date - man.letter_date).dt.days
man["post_lag_days"] = (man.post_date - man.letter_date).dt.days
man = man.sort_values(["gvkey", "letter_date"])
man["letter_seq"] = man.groupby("gvkey").cumcount() + 1   # 1 = firm's first letter in the project set

man["insp_end_to_post_days"] = (man.post_date - man.insp_end).dt.days
man["closeout_lag_days"] = (man.closeout_date - man.letter_date).dt.days
cols = ["case_id", "gvkey", "company_name_compustat", "recipient_name_fda", "letter_date", "fda_issue_date",
        "letter_seq", "publicly_traded_in_letter_year", "k8_date", "k8_items", "k8_lag_days",
        "post_date", "post_lag_days", "post_source", "post_upper_bound",
        "periodic_date", "periodic_form", "periodic_lag_days",
        "first_public_date", "day0_source", "first_disclosure_date", "day0_tier",
        "insp_start", "insp_end", "insp_outcome", "insp_tie", "insp_id", "insp_end_to_post_days",
        "closeout_date", "closeout_posted", "closeout_lag_days", "closeout_status",
        "source", "k8_url", "sec_cik", "k8_searched", "post_searched", "periodic_searched"]
out = man[cols]
stamp = dt.date.today().isoformat()
path = os.path.join(ROOT, "data", "processed", f"letter_event_dates_column5_{stamp}.csv")
out.to_csv(path, index=False, date_format="%Y-%m-%d")
print("wrote", path, len(out))
print("letters:", len(out), " publicly traded:", int(out.publicly_traded_in_letter_year.sum()))
print("with 8-K:", out.k8_date.notna().sum(), " with FDA post date:", out.post_date.notna().sum(),
      " with first public date:", out.first_public_date.notna().sum())
print(out.day0_source.value_counts(dropna=False).to_string())
print("day0 tier (1 = 8-K/FDA posting, 2 = 10-Q/10-K only, 0 = none), public parents:")
print(out[out.publicly_traded_in_letter_year == 1].day0_tier.value_counts().sort_index().to_string())
print("8-K lag (days) median:", out.k8_lag_days.median(), " FDA post lag median:", out.post_lag_days.median())
print(out[out.gvkey == 28367][cols[:14]].to_string())
print("searched: 8-K", out.k8_searched.sum(), " FDA page", out.post_searched.sum(), " 10-Q/10-K", out.periodic_searched.sum())
