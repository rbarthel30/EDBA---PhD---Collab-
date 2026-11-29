# =============================================================
# Script: 28_letter_posting_and_closeout_dates.py
# Author: Armando Cuello (drafted with Claude)
# Purpose: For the 214 column 5 letters of the warning letter file, collect
#          (1) the date FDA posted the letter online, (2) the close-out date
#          (FDA's letter confirming the firm fixed the problems) and (3) the
#          letter text where it was still missing, and add them as a tab
#          "Posting and close-out dates" to the warning letter summary file.
# Inputs:  data/processed/warning_letters_summary_by_year_2026-09-27.xlsx (the 214)
#          data/warning_letters/ (Ryan's texts, saved FDA pages, manifest)
#          data/processed/warning_letter_pdf_log_2026-09-26.xlsx + data/raw/fda_warning_letter_pdfs/
#          data/raw/fda_warning_letter_index_cache/ (script 20 caches; this script adds to it)
# Outputs: new tab in data/processed/warning_letters_summary_by_year_2026-09-27.xlsx
#          data/processed/letter_posting_closeout_dates_<date>.csv (same rows, for Stata)
#          data/warning_letters/text_added/<case>_<firm>_<date>.txt (texts found here)
# Sources, all FDA-published:
#   A. fda.gov Warning Letters table, live (letters issued 2021 on): Posted Date,
#      Letter Issue Date, Closeout Letter (link and its posting date).
#   B. The same table as archived by the Internet Archive (xlsx export, captures
#      2021-2026): covers letters posted from March 2017; Posted Date and
#      Closeout Letter (posting date of the close-out letter).
#   C. FDA's old yearly lists (2008-2016, /ICECI/ pages, latest Internet
#      Archive capture of every page, mostly 2017-2019): Letter Issue Date and
#      Close Out Date. These lists never showed a posting date.
#   D. The letter pages themselves: old /ICECI/ pages carry FDA's own
#      <meta name="posted"> tag; newer pages carry a publish timestamp.
#   E. Close-out letter pages on the newer URL scheme (same MARCS-CMS number as
#      the warning letter, later date), live or archived. These are how FDA
#      posted close-outs from 2017 on, also for older letters.
# =============================================================
import datetime as dt
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pypdf import PdfReader
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
WL = ROOT / "data" / "warning_letters"
CACHE = ROOT / "data" / "raw" / "fda_warning_letter_index_cache"
PDF_DIR = ROOT / "data" / "raw" / "fda_warning_letter_pdfs"
SUMMARY = PROC / "warning_letters_summary_by_year_2026-09-27.xlsx"
TEXT_OUT = WL / "text_added"
STAMP = dt.date.today().isoformat()
TAB = "Posting and close-out dates"

FDA = "https://www.fda.gov"
TABLE_PAGE = FDA + "/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters"
NEW_PREFIX = FDA + "/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/"
UA = {"User-Agent": "Mozilla/5.0 (academic research)"}
CASE_IN_URL = re.compile(r"-(\d{4,7})-(\d{8})(?:-\d+)?/?$")


def cid(s):
    return s.astype(str).str.replace(r"\.0$", "", regex=True)


# -------------------------------------------------------------
# Polite fetching (the Internet Archive blocks fast clients with HTTP 429)
# -------------------------------------------------------------
_last = [0.0]


def get(url, archive=False, tries=5, **kw):
    for i in range(tries):
        if archive:
            wait = 3 - (time.time() - _last[0])
            if wait > 0:
                time.sleep(wait)
        try:
            r = requests.get(url, headers={**UA, **kw.pop("headers", {})}, timeout=120, **kw)
        except requests.RequestException:
            r = None
        _last[0] = time.time()
        if r is not None and r.status_code == 200:
            return r
        if r is not None and r.status_code == 404:
            return None
        code = r.status_code if r is not None else "error"
        pause = 90 if code == 429 else 10 * (i + 1)
        print(f"    {code} on {url[:110]} - waiting {pause}s", flush=True)
        time.sleep(pause)
    return None


def cached(path, fetch):
    """Read a cached file, or fetch it once and keep it."""
    path = Path(path)
    if path.exists():
        return path.read_bytes()
    r = fetch()
    if r is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return r.content


def cdx(url, **params):
    r = get("https://web.archive.org/cdx/search/cdx", archive=True,
            params=dict(url=url, filter="statuscode:200", fl="original,timestamp", **params))
    return [ln.split() for ln in (r.text.splitlines() if r is not None else []) if ln.strip()]


def name_key(s):
    s = re.sub(r"[^a-z0-9 ]", " ", str(s).lower())
    drop = {"inc", "llc", "ltd", "corp", "corporation", "co", "company", "the", "lp", "gmbh", "sa", "ag", "plc", "dba", "limited"}
    return " ".join(w for w in s.split() if w not in drop)


def nscore(a, b):
    return fuzz.token_set_ratio(name_key(a), name_key(b))


def todate(x):
    try:
        return pd.Timestamp(pd.to_datetime(x)).normalize()
    except Exception:
        return pd.NaT


# -------------------------------------------------------------
# The 214 letters
# -------------------------------------------------------------
A = pd.read_excel(SUMMARY, sheet_name="All letters with gvkey", dtype=str)
A = A[A["Counted in column 5?"] == "Yes"].copy()
A["case_id"] = cid(A["FDA case #"])
L = pd.DataFrame({"case_id": A.case_id.values,
                  "letter_date": pd.to_datetime(A["Letter date"]).values,
                  "recipient": A["Company that received the letter (FDA name)"].values,
                  "company": A["Publicly traded company (the recipient itself or its parent)"].values,
                  "gvkey": A["gvkey (Compustat)"].values})
assert len(L) == 214 and L.case_id.is_unique

man = pd.read_csv(WL / "warning_letter_texts_manifest_2026-10-19.csv", dtype=str)
man["case_id"] = cid(man.case_id)
man = man[man.case_id.isin(L.case_id)].drop_duplicates("case_id")
ryan_text = {f.split("_")[0]: f for f in os.listdir(WL / "text")}
ryan_html = {f.split("_")[0]: f for f in os.listdir(WL / "html")}
pdflog = pd.read_excel(PROC / "warning_letter_pdf_log_2026-09-26.xlsx", dtype=str)
pdflog["case_id"] = cid(pdflog.case_id)
pdflog = pdflog.drop_duplicates("case_id").set_index("case_id")

# best known URL of each letter's own page
page_url = {}
for c in L.case_id:
    u = man.loc[man.case_id == c, "source_url"]
    if len(u) and isinstance(u.iloc[0], str) and u.iloc[0].startswith("http"):
        page_url[c] = re.sub(r"^https?://web\.archive\.org/web/\d+(id_)?/", "", u.iloc[0])
    elif c in pdflog.index and isinstance(pdflog.at[c, "url"], str):
        page_url[c] = pdflog.at[c, "url"]


# =============================================================
# A. Live fda.gov table
# =============================================================
def live_table():
    path = CACHE / f"live_table_{STAMP}.json"
    if path.exists():
        return json.loads(path.read_text())
    params = {"_drupal_ajax": 1, "_wrapper_format": "drupal_ajax", "pager_element": 0, "view_args": "",
              "view_base_path": TABLE_PAGE.replace(FDA + "/", "") + "/datatables-data",
              "view_display_id": "warning_letter_solr_block", "view_name": "warning_letter_solr_index",
              "view_path": TABLE_PAGE.replace(FDA, ""), "draw": 1, "length": 500}
    hdr = {"X-Requested-With": "XMLHttpRequest", "Referer": TABLE_PAGE}
    rows, start, total = [], 0, None
    while total is None or start < total:
        j = get(FDA + "/datatables/views/ajax", params={**params, "start": start}, headers=hdr).json()
        total = j["recordsTotal"]
        if not j["data"]:
            break
        rows += j["data"]
        start += len(j["data"])
        time.sleep(1)
    assert len(rows) == total
    path.write_text(json.dumps(rows))
    return rows


def tdate(cell):
    m = re.search(r'datetime="(\d{4}-\d\d-\d\d)', cell or "")
    return pd.Timestamp(m.group(1)) if m else pd.NaT


print("A. live fda.gov table", flush=True)
live = {}
for x in live_table():
    href = re.search(r'href="([^"]+)"', x[2]).group(1)
    m = CASE_IN_URL.search(href)
    if not m:
        continue
    co = re.search(r'href="([^"]+)"', x[6] or "")
    live.setdefault(m.group(1), []).append(dict(
        posted=tdate(x[0]), issued=tdate(x[1]), url=FDA + href,
        closeout_url=FDA + co.group(1) if co else None, closeout_posted=tdate(x[6]) if co else pd.NaT))
print(f"    {sum(c in live for c in L.case_id)} of the 214 letters are in the live table")


# =============================================================
# B. Archived copies of the same table (xlsx export)
# =============================================================
print("B. archived fda.gov table exports", flush=True)
xurl = TABLE_PAGE.replace("https://", "") + "/datatables-data?page&_format=xlsx"
caps = cdx(xurl)
latest_per_year = {}
for orig, ts in caps:
    latest_per_year[ts[:4]] = max(latest_per_year.get(ts[:4], ""), ts)
exports = []
for y, ts in sorted(latest_per_year.items()):
    p = CACHE / "table_exports" / f"warning_letters_table_{ts}.xlsx"
    b = cached(p, lambda: get(f"https://web.archive.org/web/{ts}id_/https://{xurl}", archive=True))
    if not b:
        continue
    d = pd.read_excel(p, dtype=str)
    d["capture"] = ts
    exports.append(d)
    print(f"    capture {ts}: {len(d)} rows, letters issued {d['Letter Issue Date'].str[-4:].min()}-{d['Letter Issue Date'].str[-4:].max()}")
X = pd.concat(exports, ignore_index=True)
X["issued"] = pd.to_datetime(X["Letter Issue Date"], errors="coerce")
X["posted"] = pd.to_datetime(X["Posted Date"], errors="coerce")
X["closeout_posted"] = pd.to_datetime(X["Closeout Letter"], errors="coerce")
X = X.sort_values("capture")


def table_match(row, extra_dates=()):
    """Rows of the archived table for this letter: same issue date (the Dashboard's, or the date
    in the FDA address of the letter's page), recipient name match."""
    ok = (X.issued - row.letter_date).abs() <= pd.Timedelta(days=1)
    for d in extra_dates:
        if pd.notna(d):
            ok |= (X.issued - d).abs() <= pd.Timedelta(days=1)
    c = X[ok]
    if c.empty:
        return None
    c = c.assign(score=[nscore(row.recipient, n) for n in c["Company Name"]])
    c = c[c.score >= 80]
    if c.empty:
        return None
    best = c[c.score == c.score.max()]
    return dict(posted=best.posted.dropna().min(), closeout_posted=best.closeout_posted.dropna().max(),
                issued=best.issued.dropna().iloc[-1] if best.issued.notna().any() else pd.NaT,
                last_capture=best.capture.max(), name=best["Company Name"].iloc[-1])


# =============================================================
# C. FDA's old yearly lists (2008-2016) with their Close Out Date column
# =============================================================
print("C. FDA's old yearly lists (latest archived capture of every page)", flush=True)
OLDROW = re.compile(r"<tr>\s*<td[^>]*>\s*([A-Z][a-z]+ \d{1,2}, \d{4}|\d{1,2}/\d{1,2}/\d{4})\s*</td>\s*<td[^>]*>\s*<a href=\"([^\"]+)\">"
                    r"(.*?)</a>\s*</td>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>", re.S)
old_rows = []
caps_by_year = {}
years = sorted({d.year for d in L.letter_date if d.year <= 2017})


def parse_list(b, y, ts):
    out = []
    for issued, href, comp, office, subject, closeout in OLDROW.findall(b.decode("utf-8", "ignore")):
        u = re.search(r"ucm\d+", href)
        out.append(dict(year=y, issued=pd.to_datetime(issued), ucm=u.group(0) if u else href,
                        url=FDA + href if href.startswith("/") else href,
                        company=BeautifulSoup(comp, "lxml").get_text(" ", strip=True),
                        closeout=todate(BeautifulSoup(closeout, "lxml").get_text(" ", strip=True)),
                        closeout_na="N/A" in closeout, closeout_not_issued="Not Issued" in closeout,
                        capture=ts))
    return out


for y in years:
    caps = cdx(f"www.fda.gov/ICECI/EnforcementActions/WarningLetters/{y}/default.htm*")
    caps_by_year[y] = caps
    latest = {}
    for orig, ts in caps:
        m = re.search(r"[?&]Page=(\d+)", orig)
        pg = int(m.group(1)) if m else 1
        if "default.htm" not in orig.lower():
            continue                                   # the bare folder address does not replay
        if "Page=" not in orig and "?" in orig.split("default.htm")[-1].strip("?"):
            continue                                   # sorted or filtered views: skip
        if ts > latest.get(pg, ("", ""))[0]:
            latest[pg] = (ts, orig)
    n_before = len(old_rows)
    for pg, (ts, orig) in sorted(latest.items()):
        p = CACHE / "listing_pages_latest" / f"{y}_page{pg:03d}_{ts}.html"
        b = cached(p, lambda: get(f"https://web.archive.org/web/{ts}id_/{orig}", archive=True))
        if not b:
            continue
        old_rows += parse_list(b, y, ts)
    got = old_rows[n_before:]
    caps_y = sorted({r["capture"][:4] for r in got})
    print(f"    {y}: {len(latest)} pages, {len(got)} rows, captured {caps_y[0] if caps_y else '-'}-{caps_y[-1] if caps_y else '-'}, "
          f"{sum(pd.notna(r['closeout']) for r in got)} with a close-out date", flush=True)
# second pass: letters whose own page is not on the latest captures (FDA's paging
# shifted between captures) - read older captures of that year's pages until found
want = {}
for c, u in page_url.items():
    m = re.search(r"/(\d{4})/(ucm\d+)", u or "")
    if m and int(m.group(1)) in caps_by_year:
        want.setdefault(int(m.group(1)), set()).add(m.group(2))
seen_ucm = {r["ucm"] for r in old_rows}
for y, targets in sorted(want.items()):
    missing = targets - seen_ucm
    tried = 0
    for orig, ts in sorted(caps_by_year[y], key=lambda x: x[1], reverse=True):
        if not missing or tried >= 60:
            break
        if "default.htm" not in orig.lower():
            continue
        m = re.search(r"[?&]Page=(\d+)", orig)
        pg = int(m.group(1)) if m else 1
        p = CACHE / "listing_pages_latest" / f"{y}_page{pg:03d}_{ts}.html"
        if p.exists():
            continue
        tried += 1
        b = cached(p, lambda: get(f"https://web.archive.org/web/{ts}id_/{orig}", archive=True))
        if b:
            new = parse_list(b, y, ts)
            old_rows += new
            missing -= {r["ucm"] for r in new}
    if targets - seen_ucm:
        print(f"    {y} second pass: {len(targets - seen_ucm) - len(missing)} of {len(targets - seen_ucm)} missing letters found ({tried} more pages read)")
O = pd.DataFrame(old_rows).sort_values("capture")
# one row per letter page: latest capture, but keep a close-out date seen in any capture
O_best = O.groupby("ucm").agg(issued=("issued", "first"), company=("company", "last"), url=("url", "last"),
                              closeout=("closeout", "max"), closeout_na=("closeout_na", "all"),
                              closeout_not_issued=("closeout_not_issued", "any"),
                              capture=("capture", "max")).reset_index()


def names_for(c, recipient):
    out = [recipient]
    m = man.loc[man.case_id == c]
    if len(m):
        out += [x for x in [m.listing_company.iloc[0], m.recipient_on_letter.iloc[0], m.recipient_name_fda.iloc[0]] if isinstance(x, str)]
    if c in pdflog.index and isinstance(pdflog.at[c, "recipient_names"], str):
        out += [x.strip() for x in re.split(r"[;|]", pdflog.at[c, "recipient_names"]) if x.strip()]
    return list(dict.fromkeys(out))


def old_match(row):
    u = page_url.get(row.case_id, "")
    m = re.search(r"ucm\d+", u or "")
    if m and m.group(0) in set(O_best.ucm):
        return O_best[O_best.ucm == m.group(0)].iloc[0].to_dict() | {"rule": "same page"}
    c = O_best[(O_best.issued - row.letter_date).abs() <= pd.Timedelta(days=5)]
    if c.empty:
        return None
    names = names_for(row.case_id, row.recipient)
    c = c.assign(score=[max(nscore(x, n) for x in names) - abs((d - row.letter_date).days)
                        for n, d in zip(c.company, c.issued)])
    c = c[c.score >= 80].sort_values("score", ascending=False)
    if c.empty or (len(c) > 1 and c.score.iloc[0] - c.score.iloc[1] < 5):
        return None                                    # none, or ambiguous
    return c.iloc[0].to_dict() | {"rule": "name + date"}


# =============================================================
# D. The letter pages themselves (posting date; text where missing)
# =============================================================
def archived_page(url):
    """Same cache naming as script 20, so its saved pages are reused."""
    f = CACHE / "pages" / (re.sub(r"[^A-Za-z0-9]+", "_", url.split("fda.gov")[-1]) + ".html")
    if f.exists():
        return f.read_text(encoding="utf-8", errors="ignore")
    if url.startswith(NEW_PREFIX):                     # still live?
        r = get(url, tries=2)
        if r is not None and "Dear" in r.text:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(r.text, encoding="utf-8")
            return r.text
    for ts in ["2026", "2020", "2018", "2016", "2014", "2012"]:
        r = get(f"https://web.archive.org/web/{ts}id_/{url}", archive=True, tries=3)
        if r is not None and re.search(r"Dear|WARNING LETTER|Warning Letter", r.text):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(r.text, encoding="utf-8")
            return r.text
    return ""


def page_html(c):
    if c in ryan_html:
        return (WL / "html" / ryan_html[c]).read_text(encoding="utf-8", errors="ignore"), "saved page (Ryan)"
    u = page_url.get(c)
    if u:
        h = archived_page(u)
        if h:
            return h, "saved page (script 20)" if "web.archive" not in u else "archived page"
    return "", ""


def page_kind(html):
    """FDA relabels a warning-letter page once later letters are attached; read the label it shows."""
    full = letter_text(html)
    if len(re.sub(r"\s+", " ", full)) < 600:
        return "empty page"                            # page shell without the letter body
    body = re.sub(r"\s+", " ", full[:4000].upper())
    # wording found only in close-out letters ("has completed an evaluation of your [firm's]
    # corrective actions ... it appears that you have addressed the violation(s)")
    if re.search(r"COMPLETED AN EVALUATION OF (YOUR|THE) .{0,25}CORRECTIVE ACTIONS|"
                 r"APPEARS? (THAT )?(YOU|YOUR FIRM) (HAVE|HAS) ADDRESSED THE VIOLATION", body):
        return "close-out letter"
    if "RESPONSE LETTER" in body[:600] and "WARNING LETTER" not in body[:600]:
        return "response letter"
    return "warning letter"


def page_posted(html, letter_date):
    m = re.search(r'<meta name="posted" content="(\d{4}-\d\d-\d\d)"', html)
    if m:
        return pd.Timestamp(m.group(1)), "page tag 'posted' (old FDA site)"
    stamps = re.findall(r'datetime="(\d{4}-\d\d-\d\d)T(\d\d):(\d\d)', html)
    cands = [pd.Timestamp(d) for d, hh, mm in stamps if pd.Timestamp(d) >= letter_date and (hh, mm) != ("00", "00")]
    if cands:
        return min(cands), "page publish timestamp (new FDA site)"
    return pd.NaT, ""


def letter_text(html):
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "nav", "header", "footer", "noscript"]):
        t.decompose()
    # newer pages can hold several article blocks (header, letter): take the longest
    nodes = soup.find_all("div", attrs={"role": "article"}) + soup.find_all("div", class_="main") + soup.find_all("article")
    node = max(nodes, key=lambda n: len(n.get_text(" ", strip=True))) if nodes else (soup.body or soup)
    txt = node.get_text("\n")
    txt = "\n".join(ln.strip() for ln in txt.splitlines())
    txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
    return txt


def pdf_text(c):
    f = pdflog.at[c, "pdf_file"] if c in pdflog.index else None
    if not isinstance(f, str) or not (PDF_DIR / f).exists():
        return ""
    return "\n".join(p.extract_text() or "" for p in PdfReader(str(PDF_DIR / f)).pages)


# =============================================================
# E. Close-out letter pages on the newer URL scheme
# =============================================================
new_index = {}
for line in (CACHE / "archive_new_index.txt").read_text().split():
    u = line.split("?")[0].replace("http://", "https://").rstrip("/")
    m = CASE_IN_URL.search(u)
    if m:
        new_index.setdefault(m.group(1), set()).add(u)
for c, rows in live.items():
    for r in rows:
        new_index.setdefault(c, set()).add(r["url"])
        if r["closeout_url"]:
            new_index[c].add(r["closeout_url"])


def slug_date(u):
    m = CASE_IN_URL.search(u)
    return pd.Timestamp(dt.datetime.strptime(m.group(2), "%m%d%Y")) if m else pd.NaT


def closeout_pages(row):
    """Pages under the same MARCS-CMS number dated after the letter, opened and read."""
    out = []
    for u in sorted(new_index.get(row.case_id, [])):
        d = slug_date(u)
        if pd.isna(d) or d <= row.letter_date + pd.Timedelta(days=7):
            continue
        h = archived_page(u)
        if not h:
            out.append(dict(url=u, date=d, kind="not opened", posted=pd.NaT))
            continue
        kind = page_kind(h)
        posted, _ = page_posted(h, d)
        out.append(dict(url=u, date=d, kind=kind, posted=posted))
    return out


# =============================================================
# Build one row per letter
# =============================================================
print("D/E. letter pages and close-out pages", flush=True)
TEXT_OUT.mkdir(parents=True, exist_ok=True)
MATCHES = pd.read_csv(ROOT / "data" / "external" / "warning_letter_page_matches.csv", dtype=str).set_index("case_id")


def first_capture(urls):
    """Earliest copy of a letter page in the Internet Archive or the UNT End of Term
    archive: FDA had the letter online no later than this date."""
    best = None
    for u in urls:
        if not u:
            continue
        bare = re.sub(r"^https?://", "", u).split("?")[0]
        for orig, ts in cdx(bare, limit=1):
            d = pd.Timestamp(ts[:8])
            best = (d, "Internet Archive") if best is None or d < best[0] else best
        for col in ("eot2008", "eot2012"):
            r = get(f"https://webarchive.library.unt.edu/{col}/cdx", archive=True, tries=2, params=dict(url=bare, limit=1))
            if r is not None and r.text.strip():
                d = pd.Timestamp(r.text.split()[1][:8])
                best = (d, "UNT End of Term web archive") if best is None or d < best[0] else best
    return best


_old_site = {}


def old_site_rows(y, m):
    """FDA's pre-2009 warning letter index for one month (accessdata.fda.gov/scripts/wlcfm/date.cfm),
    latest archived copy: company, issue date, link to the letter on FDA's older site."""
    if (y, m) in _old_site:
        return _old_site[(y, m)]
    rows = []
    url = f"www.accessdata.fda.gov/scripts/wlcfm/date.cfm?MONTH={m}&YEAR={y}"
    caps = cdx(url)
    if caps:
        orig, ts = sorted(caps, key=lambda x: x[1])[-1]
        p = CACHE / "old_site_month_lists" / f"{y}_{m:02d}_{ts}.html"
        b = cached(p, lambda: get(f"https://web.archive.org/web/{ts}id_/{orig}", archive=True))
        if b:
            soup = BeautifulSoup(b.decode("utf-8", "ignore"), "lxml")
            for tr in soup.find_all("tr"):
                td = tr.find_all("td")
                links = [a.get("href", "") for a in tr.find_all("a") if a.get("href", "").endswith(".htm")]
                if len(td) >= 4 and links:
                    rows.append(dict(company=td[0].get_text(" ", strip=True), issued=todate(td[1].get_text(strip=True)),
                                     url=re.sub(r"^https?://web\.archive\.org/web/\d+(id_)?/", "", links[0])))
    _old_site[(y, m)] = rows
    return rows


def old_site_urls(r):
    if r.letter_date >= pd.Timestamp("2009-07-01"):
        return []
    rows = old_site_rows(r.letter_date.year, r.letter_date.month)
    names = names_for(r.case_id, r.recipient)
    hits = [x["url"] for x in rows if pd.notna(x["issued"]) and abs((x["issued"] - r.letter_date).days) <= 3
            and max(nscore(n, x["company"]) for n in names) >= 85]
    return hits[:1]


def wl_page(c, r, om, lv):
    """The warning letter's own page: the first candidate that reads as a warning letter.
    Returns (html, source, url, other pages seen)."""
    cands = []
    if c in ryan_html:
        cands.append(("ryan", ""))
    if page_url.get(c):
        cands.append(("url", page_url[c]))
    if om:
        cands.append(("url", om["url"]))
    if lv:
        cands.append(("url", lv[0]["url"]))
    # pages under the same MARCS-CMS number dated BEFORE the Dashboard date: the Dashboard
    # date is sometimes that of a later letter (the close-out), not the warning letter
    for u in sorted(new_index.get(c, [])):
        d = slug_date(u)
        if pd.notna(d) and d < r.letter_date - pd.Timedelta(days=7) and d > r.letter_date - pd.Timedelta(days=1500):
            cands.append(("url", u))
    # try first the pages whose own date agrees with the letter (FDA yearly list date, or the
    # date in the fda.gov address); pages of other letters in the same case come last
    def gap(cand):
        k, u = cand
        if k == "ryan":
            return 0
        d = om["issued"] if om and u == om["url"] else slug_date(u)
        return abs((d - r.letter_date).days) if pd.notna(d) else 30
    cands = sorted(dict.fromkeys(cands), key=gap)
    seen = []
    for kind_, u in cands:
        if kind_ == "ryan":
            h, src, url = (WL / "html" / ryan_html[c]).read_text(encoding="utf-8", errors="ignore"), "saved page (script 23)", page_url.get(c, "")
        else:
            h, src, url = archived_page(u), "FDA page (fda.gov or archived copy)", u
        if not h:
            continue
        k = page_kind(h)
        if k == "warning letter":
            return h, src, url, seen
        seen.append((k, url))
    return "", "", "", seen


rows = []
for i, r in enumerate(L.itertuples(), 1):
    if i % 20 == 0:
        print(f"    {i}/214", flush=True)
    c = r.case_id
    out = dict(case_id=c, letter_date=r.letter_date, recipient=r.recipient, company=r.company, gvkey=r.gvkey)
    notes, comments = [], []
    if c in MATCHES.index:
        page_url[c] = MATCHES.at[c, "fda_page_url"]
        comments.append(f"FDA page matched by hand ({MATCHES.at[c, 'matched_on']}): {MATCHES.at[c, 'evidence']}")

    lv = [x for x in live.get(c, []) if abs((x["issued"] - r.letter_date).days) <= 7]
    om = old_match(r) if r.letter_date.year <= 2017 else None
    html, html_src, wl_url, other = wl_page(c, r, om, lv)
    tm = table_match(r, [slug_date(u) for u in [wl_url] + sorted(new_index.get(c, [])) if u])
    if wl_url:
        page_url[c] = wl_url
    if wl_url and pd.notna(slug_date(wl_url)) and (r.letter_date - slug_date(wl_url)).days > 7:
        comments.append(f"The Dashboard dates this letter {r.letter_date:%Y-%m-%d}, but FDA's warning letter page is dated "
                        f"{slug_date(wl_url):%Y-%m-%d}; the Dashboard date belongs to a later letter in the same case")

    # --- posting date (day 0) ---
    pp, pp_src = page_posted(html, r.letter_date if not wl_url or pd.isna(slug_date(wl_url)) else min(r.letter_date, slug_date(wl_url))) if html else (pd.NaT, "")
    if lv:
        out["posted"], out["posted_src"] = lv[0]["posted"], "fda.gov table (live)"
    elif tm and pd.notna(tm["posted"]):
        out["posted"], out["posted_src"] = tm["posted"], f"fda.gov table (archived {tm['last_capture'][:8]})"
    elif pd.notna(pp):
        out["posted"], out["posted_src"] = pp, pp_src
        if (pp - r.letter_date).days > 120:            # late tag: re-post, or first posting?
            fc = first_capture([wl_url] + old_site_urls(r))
            if not (fc and (pp - fc[0]).days > 30):
                comments.append(f"Long gap: FDA's own posting tag puts this letter online {(pp - r.letter_date).days} days after it was issued, "
                                "and no web archive has the page earlier, so FDA's date is kept")
            if fc and (pp - fc[0]).days > 30:
                out["posted"], out["posted_src"] = fc[0], f"first archived copy of the FDA page ({fc[1]}): posted no later than this date"
                comments.append(f"FDA's page tag says posted {pp:%Y-%m-%d}, but a web archive ({fc[1]}) already had the letter on fda.gov on "
                                f"{fc[0]:%Y-%m-%d}; the tag is a later re-posting, so day 0 is the earlier date (an upper bound: FDA posted it on or before)")
    else:
        out["posted"], out["posted_src"] = pd.NaT, ""
        urls = [wl_url, page_url.get(c), om["url"] if om else None] + old_site_urls(r)
        fc = first_capture(dict.fromkeys(u for u in urls if u)) if any(urls) else None
        if fc:
            out["posted"], out["posted_src"] = fc[0], f"first archived copy of the FDA page ({fc[1]}): posted no later than this date"
            why = ("FDA's 2008 letter pages were moved from FDA's older site (www.fda.gov/foi/warning_letters) and carry an empty posting tag"
                   if r.letter_date.year <= 2008 else "the FDA page carries no posting date and the letter is not in FDA's tables")
            comments.append(f"Day 0 is an upper bound, not FDA's posting record: {why}, so the date is the first time a web archive "
                            f"saw the letter on fda.gov ({fc[1]}). FDA posted it on or before this date.")
        else:
            comments.append("No posting date: no copy of this letter was found on fda.gov or in any archive of FDA's site "
                            "(Internet Archive, UNT End of Term archive, Common Crawl), so FDA may never have posted it. "
                            "Requested from FDA in the FOIA request (Attachment B).")
    if pd.notna(pp) and pd.notna(out["posted"]) and abs((pp - out["posted"]).days) > 7 and pp_src != out["posted_src"]:
        notes.append(f"letter page shows {pp:%Y-%m-%d} ({pp_src})")

    # --- issue date as FDA's own page or list records it ---
    if lv:
        out["fda_issue_date"], out["fda_issue_src"] = lv[0]["issued"], "fda.gov table (live)"
    elif tm and pd.notna(tm.get("issued", pd.NaT)):
        out["fda_issue_date"], out["fda_issue_src"] = tm["issued"], "fda.gov table (archived)"
    elif om and pd.notna(om["issued"]):
        out["fda_issue_date"], out["fda_issue_src"] = om["issued"], "FDA yearly list"
    elif wl_url and pd.notna(slug_date(wl_url)):
        out["fda_issue_date"], out["fda_issue_src"] = slug_date(wl_url), "date in the letter's fda.gov address"
    else:
        out["fda_issue_date"], out["fda_issue_src"] = pd.NaT, ""
    if pd.notna(out["fda_issue_date"]) and abs((out["fda_issue_date"] - r.letter_date).days) > 7:
        comments.append(f"Issue dates differ: FDA Data Dashboard {r.letter_date:%Y-%m-%d}, FDA's own {out['fda_issue_src']} "
                        f"{out['fda_issue_date']:%Y-%m-%d}")

    # --- close-out ---
    cos = closeout_pages(r)
    co_pages = [x for x in cos if x["kind"] == "close-out letter"]
    co_pages += [dict(url=u, date=slug_date(u), kind=k, posted=pd.NaT) for k, u in other
                 if k == "close-out letter" and u not in {x["url"] for x in co_pages} and pd.notna(slug_date(u))]
    out["closeout_date"], out["closeout_posted"], out["closeout_src"], out["closeout_url"] = pd.NaT, pd.NaT, "", ""
    if co_pages:
        x = sorted(co_pages, key=lambda x: x["date"])[0]
        out["closeout_date"], out["closeout_posted"] = x["date"], x["posted"]
        out["closeout_src"], out["closeout_url"] = "close-out letter page (date in its FDA address)", x["url"]
    if lv and lv[0]["closeout_url"]:
        out["closeout_posted"] = lv[0]["closeout_posted"]
        if pd.isna(out["closeout_date"]):
            out["closeout_date"] = slug_date(lv[0]["closeout_url"])
            out["closeout_src"], out["closeout_url"] = "fda.gov table (live)", lv[0]["closeout_url"]
    if tm and pd.notna(tm["closeout_posted"]) and pd.isna(out["closeout_posted"]):
        out["closeout_posted"] = tm["closeout_posted"]
        if pd.isna(out["closeout_date"]):
            out["closeout_src"] = f"fda.gov table (archived {tm['last_capture'][:8]}): posting date of the close-out letter only"
            comments.append("Only the posting date of the close-out letter is known: FDA's table lists it, but no copy of the "
                            "close-out letter itself was found to read its date")
    if om and pd.notna(om["closeout"]):
        if pd.isna(out["closeout_date"]):
            out["closeout_date"], out["closeout_src"] = om["closeout"], f"FDA yearly list, Close Out Date (archived {om['capture'][:8]})"
        elif abs((om["closeout"] - out["closeout_date"]).days) > 14:
            notes.append(f"FDA yearly list shows close-out {om['closeout']:%Y-%m-%d}")
    if pd.isna(out["closeout_date"]) and pd.isna(out["closeout_posted"]):
        if r.letter_date < pd.Timestamp("2009-09-01") or (om and om.get("closeout_na")):
            out["closeout_src"] = "not applicable: FDA issues close-out letters only for warning letters issued from September 1, 2009 (FDA list shows N/A)"
        else:
            seen = []
            if lv:
                seen.append(f"live fda.gov table {STAMP}")
            if tm:
                seen.append(f"fda.gov table as of {tm['last_capture'][:8]}")
            if om:
                seen.append(f"FDA yearly list as of {om['capture'][:8]}" + (" ('Not Issued')" if om.get("closeout_not_issued") else ""))
            seen.append("close-out letter pages under the same MARCS-CMS number (none)")
            out["closeout_src"] = "no close-out found: " + "; ".join(seen)
    for x in cos:
        if x["kind"] == "not opened":
            notes.append(f"could not open {x['url'].rsplit('/', 1)[-1]}")
    out["fda_list_match"] = om["rule"] if om else ""
    out["page_url"] = wl_url or (lv[0]["url"] if lv else page_url.get(c, "") or (om["url"] if om else ""))

    # --- letter text ---
    if c in ryan_text:
        out["text"], out["text_file"] = "Already had", f"data/warning_letters/text/{ryan_text[c]}"
    else:
        t, src = (letter_text(html), html_src) if html else ("", "")
        if len(t) < 1500 and html:
            t2 = pdf_text(c)
            if len(t2) > len(t) and not (c in pdflog.index and "close-out" in str(pdflog.at[c, "note"])):
                t, src = t2, "PDF of the FDA page saved by script 20"
        if t and len(t) >= 1500:
            fn = f"{c}_{re.sub(r'[^a-z0-9]+', '-', r.recipient.lower()).strip('-')[:50]}_{r.letter_date:%Y-%m-%d}.txt"
            (TEXT_OUT / fn).write_text(f"Source: {out['page_url']} ({src})\n\n{t}\n", encoding="utf-8")
            out["text"], out["text_file"] = "Added now", f"data/warning_letters/text_added/{fn}"
        else:
            out["text"], out["text_file"] = "Still missing", ""
            kinds = sorted({k for k, _ in other})
            comments.append("Letter text not found: " + (f"FDA's site has only the {' and '.join(kinds)} for this case, not the warning letter itself; "
                            if kinds else "no copy on fda.gov or in any archive of FDA's site; ")
                            + "requested from FDA in the FOIA request (Attachment B)")

    # --- checks ---
    if pd.notna(out["posted"]) and out["posted"] < r.letter_date and not wl_url:
        notes.append("posting date is before the letter date")
    if pd.notna(out["closeout_date"]) and out["closeout_date"] <= r.letter_date:
        notes.append("close-out date is not after the letter date")
    out["notes"] = "; ".join(dict.fromkeys(notes))
    out["comments"] = " | ".join(dict.fromkeys(comments))
    rows.append(out)

R = pd.DataFrame(rows)
R["days_to_post"] = (R.posted - R.letter_date).dt.days
R["days_to_closeout"] = (R.closeout_date - R.letter_date).dt.days
R.to_csv(PROC / f"letter_posting_closeout_dates_{STAMP}.csv", index=False, date_format="%Y-%m-%d")

# =============================================================
# The new tab
# =============================================================
cols = [("Publicly traded company (the recipient itself or its parent)", "company"), ("gvkey (Compustat)", "gvkey"),
        ("Company that received the letter (FDA name)", "recipient"), ("FDA case #", "case_id"),
        ("Issue date (FDA Data Dashboard, as in the rest of this file)", "letter_date"),
        ("Day 0: FDA posting date (1)", "posted"),
        ("Days from issue to posting", "days_to_post"),
        ("Issue date on FDA's own page or list (6)", "fda_issue_date"), ("Where FDA's issue date comes from", "fda_issue_src"),
        ("Where the posting date comes from", "posted_src"),
        ("Close-out letter date (2)", "closeout_date"), ("Close-out letter posted on fda.gov", "closeout_posted"),
        ("Days from letter to close-out", "days_to_closeout"), ("Where the close-out comes from (3)", "closeout_src"),
        ("Letter text (4)", "text"), ("Text file", "text_file"), ("FDA page of the letter", "page_url"),
        ("Close-out letter page", "closeout_url"),
        ("Comments: where information came from when not from FDA's own record, and why (5)", "comments"), ("Notes", "notes")]
wb = load_workbook(SUMMARY)
if TAB in wb.sheetnames:
    del wb[TAB]
ws = wb.create_sheet(TAB)
ws.append([h for h, _ in cols])
for c in ws[1]:
    c.font = Font(bold=True)
    c.alignment = Alignment(wrap_text=True, vertical="top")
for rec in R.sort_values(["company", "letter_date", "case_id"]).to_dict("records"):
    vals = []
    for _, k in cols:
        v = rec[k]
        if isinstance(v, pd.Timestamp):
            v = v.date() if pd.notna(v) else None
        elif v is None or (isinstance(v, float) and pd.isna(v)):
            v = None
        elif k == "case_id" or k == "gvkey":
            v = int(v) if str(v).isdigit() else v
        vals.append(v)
    ws.append(vals)
for row in ws.iter_rows(min_row=2):
    for cell in row:
        if isinstance(cell.value, dt.date):
            cell.number_format = "yyyy-mm-dd"
widths = [34, 9, 34, 10, 14, 14, 10, 14, 22, 34, 12, 12, 10, 44, 12, 30, 40, 40, 70, 40]
day0 = PatternFill("solid", fgColor="FFF2CC")
for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=6, max_col=6):
    for cell in row:
        cell.fill = day0
        cell.font = Font(bold=True)
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w
ws.freeze_panes = "A2"
ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{ws.max_row}"

n = len(R)
have_post = R.posted.notna().sum()
have_co = (R.closeout_date.notna() | R.closeout_posted.notna()).sum()
foot = [
    "",
    f"Counts: {n} letters (column 5). Posting date found for {have_post}; close-out found for {have_co}; "
    f"letter text: {(R.text == 'Already had').sum()} already had, {(R.text == 'Added now').sum()} added now, "
    f"{(R.text == 'Still missing').sum()} still missing. Built {STAMP} by scripts/28_letter_posting_and_closeout_dates.py.",
    "(1) Day 0 = FDA posting date: the date FDA put the letter on fda.gov, the first day the public could read it. Blank = no FDA record of the posting date was found. Order of sources: fda.gov's Warning Letters table "
    "(live, letters issued 2021 on; archived copies of the same table cover letters posted from March 2017); "
    "then the letter page itself: old FDA pages (before 2017) carry FDA's own 'posted' tag, newer pages a publish timestamp. "
    "FDA's old yearly lists never showed a posting date.",
    "(2) Close-out letter date: the date on FDA's close-out letter (FDA's notice that the firm's corrective actions appear adequate). "
    "Taken from the close-out letter's own FDA address, or from the Close Out Date column of FDA's old yearly lists. "
    "Where only the fda.gov table had it, only its posting date is known.",
    "(3) A blank close-out means none was shown in the sources named, as of the dates named. Old yearly lists were last archived "
    "2017-2019, so a letter closed after that shows up only if FDA posted the close-out letter on the newer site.",
    "(4) Already had = text in data/warning_letters/text (script 23). Added now = text taken from the FDA page (or the PDF script 20 saved), "
    "written to data/warning_letters/text_added. Still missing = no copy of the warning letter itself was found online.",
    "(5) Comments: filled only when a value did not come straight from an FDA record (or is missing), saying where it came from and why. "
    "Every date in this tab comes from FDA's own pages or tables (live, or archived copies of fda.gov) unless a comment says otherwise.",
    "(6) Two issue dates are kept for comparison. The first is the FDA Data Dashboard date used throughout this file. The second is the date FDA's "
    "own warning letter table, yearly list or letter page gives. They agree for almost every letter; where they differ by more than 7 days the "
    "Comments column says so. A Dashboard date later than FDA's page usually means the Dashboard dated the case by a later letter (for example the close-out).",
]
foot += [
    "",
    "KNOWN ISSUES (found while building this tab, November 28-29, 2026; read before using these dates)",
    "1. Ocular Therapeutix (case 564663): the Dashboard date 2020-09-02 is the CLOSE-OUT letter's date. The warning letter itself was issued "
    "2018-10-17 and posted 2019-02-13 (FDA's warning letter table). The issue date used elsewhere in this file is therefore off by almost two years for this letter.",
    "2. Cutera (case 639552): Dashboard date 2022-11-10; FDA's table gives issue date 2023-02-08 and posting date 2023-02-14. Day 0 (2023-02-14) is from FDA.",
    "3. Six letters were never found online, so they have no day 0 and no text: Medivators 2009 (67963), LeMaitre Vascular 2010 (108487), Leica Microsystems "
    "2011 (105346), Labcorp 2011 (188133), St. Jude Medical Atlanta 2012 (274416), Dentsply Sirona 2013 (392673). Searched: fda.gov, FDA's tables and "
    "yearly lists (live and archived), the Internet Archive, the UNT End of Term web archive, Common Crawl and a web search. FDA may never have posted "
    "them. Copies are requested in the FOIA request (Attachment B).",
    "4. Four 2008 letters (LifeCell 40059, Power Medical Interventions 28006, Spacelabs 12286, Haemoscope 38179): FDA's pages carry an empty posting tag "
    "(moved from FDA's older site www.fda.gov/foi/warning_letters). Day 0 is the first archived copy of the letter on FDA's site (January to July 2009), "
    "an upper bound: FDA posted the letter on or before that date.",
    "5. Long posting gaps kept as FDA recorded them: Baxter Healthcare (433553) posted 572 days after issue, STOCKERT GmbH (446574) 408 days, "
    "Bio-Rad GmbH (457793) 322 days. FDA's own posting tag gives these dates and no archive has the pages earlier. Consider them outliers.",
    "6. The Dashboard shows CURRENT company names, so three letters were matched to FDA's page by hand (data/external/warning_letter_page_matches.csv): "
    "ICU Medical Costa Rica (331698) = letter to Hospira, Costa Rica plant, Aug 22, 2012 (same inspection); Valeant Amsterdam Logistics Center (222380) = "
    "Bausch & Lomb ELC SPL, June 11, 2012; EMD Millipore (85025) = Millipore H1N1 letter posted 2010-02-02 (lower certainty: the printed letter date "
    "September 29, 2009 is wrong, as the letter cites a November 5, 2009 email).",
    "7. Close-out dates: FDA issues close-out letters only for warning letters issued from September 1, 2009 (older letters show N/A). FDA's old yearly lists "
    "were last archived 2017-2019, so a pre-2017 letter closed after that shows a close-out only if FDA posted the close-out letter on its newer site. "
    "'Not Issued' on FDA's list means no close-out had been issued as of that capture.",
    "8. One MARCS-CMS case number can hold several letters (warning letter, response, close-out), and FDA has reused at least one number for another firm "
    "(441366: Western/Scott Fetzer 2014 and World Organic Corp 2018). Match on case number plus date and name, not case number alone.",
    "9. Labcorp ('Labcorp- PMD', 2011, case 188133): still unverified whether Labcorp was cited as a device maker/seller; the letter is one of the six never "
    "posted, so this waits for the FOIA copy.",
    "10. The Stata event-study input data/processed/letter_event_dates_column5_2026-11-06.csv (script 24) still carries FDA posting dates for only 36 letters. "
    "It should be rebuilt from this tab's day 0 before the event study is re-run.",
    "11. Inspection tab: 19 letters are tied to an inspection by inference (rules B/C), not by the date quoted in the letter, and 29 have no Dashboard "
    "inspection; see the Comments column of the 'Inspection before letter' tab.",
]
for line in foot:
    ws.append([line])
    ws.cell(ws.max_row, 1).alignment = Alignment(wrap_text=False)
wb.save(SUMMARY)

print("\nposting date:", have_post, "| close-out:", have_co,
      "| text:", R.text.value_counts().to_dict())
print(R.posted_src.value_counts().to_string())
print(R.closeout_src.str.replace(r"\(archived \d+\)|as of \d+", "", regex=True).value_counts().to_string())
