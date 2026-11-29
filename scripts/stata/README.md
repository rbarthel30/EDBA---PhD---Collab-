# Stata event study: FDA warning letters

Scripts in `scripts/stata/`, run through `00_master.do`. Set `global ROOT` in `00_master.do` to your EDBA Collab folder once. Logs go to `output/logs/`, tables to `output/tables/`, figures to `output/figures/`, and Stata datasets to `data/processed/stata/` (Compustat- and CRSP-derived files stay out of git, per the repo rules).

| Do-file | What it does | Needs WRDS? |
|---|---|---|
| `01_events.do` | Reads `letter_event_dates_column5_2026-11-29.csv` (script 24, rebuilt on the FDA posting dates of script 28) and the device universe; saves `events.dta`, `universe.dta`; prints day-0 coverage. Day 0 (`day0_main`) = FDA posting date; `day0_pub` (earlier of 8-K and posting), `day0_alt` (issue date) for robustness; inspection start/end for anticipation windows | No |
| `02_8k_pattern.do` | Dr. Bochkay's 8-K question: share of letters with an 8-K, Item 7.01 vs. 8.01, days from letter to 8-K, which came first (8-K or FDA posting) | No |
| `10_panel_8k.do` | Firm-quarter 8-K panel (BUS 776): describes the panel; stacked, calendar-matched comparison of 8-K filing by the 54 letter firms vs. 339 never-letter firms (letter quarter and after; Items 5.02, 8.01, 7.01, 2.02); quarter-by-quarter estimates and figure. Input: `data/raw/panel/8K_Item_Counts_FiscalQuarter.csv` | No |
| `03_crsp_import.do` | Links CRSP to gvkey (CCM), builds daily market-adjusted returns, never-letter control series | Yes |
| `04_event_grid.do` | Event × relative-day grid (−30 to +250) with letter-firm and control returns | Yes |
| `05_letter_window_tests.do` | H1: CAR[−1,+1] and CAR[−30,−2], letter vs. never-letter firms on the same dates; BUS 776 model (a) with year-quarter FE and firm-clustered SEs | Yes |
| `06_car_path.do` | Figure: how CAR evolves from day −30 to +250 (Dr. Bochkay's request) | Yes |
| `07_irhythm_case.do` | Worked example: iRhythm's return path with disclosure dates marked; three-day windows around each disclosure | Yes |

## WRDS extracts to pull (save as CSV in `data/raw/wrds/`)

Firm list: `data/processed/device_universe_gvkeys_2026-11-06.csv` (473 gvkeys; `letter_firm` = 1 for the 62 letter firms).

1. **`ccm_link.csv`** — CRSP/Compustat Merged, Link History (`crsp.ccmxpf_lnkhist`). Filter: gvkey in the list; `linktype` in (LU, LC); `linkprim` in (P, C). Columns: `gvkey, lpermno, linkdt, linkenddt`.
2. **`crsp_dsf.csv`** — CRSP Daily Stock File (`crsp.dsf`). Filter: the PERMNOs from file 1; dates 2007-01-01 to 2026-06-30. Columns: `permno, date, ret` (add `prc, shrout` if convenient, for market value).
3. **`crsp_dsi.csv`** — CRSP Daily Stock Market Indexes (`crsp.dsi`). Dates 2007-01-01 to 2026-06-30. Columns: `date, vwretd` (add `ewretd`).

Firm size (Dr. Bochkay's request, Nov 2026), pull now:
8. **`compustat_funda.csv`**: Compustat Fundamentals Annual (`comp.funda`). Company codes: upload `data/processed/wrds_gvkey_list_473.txt` (473 gvkeys). Fiscal years 2007 to 2025. Standard screens: `indfmt = INDL`, `datafmt = STD`, `popsrc = D`, `consol = C`. Columns: `gvkey, datadate, fyear, conm, sich, at, sale, emp, csho, prcc_f, ceq, lt, ni, xrd, fic`. Used for the firm-characteristics table (total assets, market value = csho x prcc_f, sales, employees, R&D intensity, ROA, leverage) and for the size groups.

Later (not needed for the first run):
4. **DGTW benchmark returns** (size, book-to-market and momentum portfolios), to compute BHAR[0,2] exactly as Bochkay, Hales and Chava (2020).
5. **Compustat quarterly** (`comp.fundq`): size, market-to-book, leverage, ROA, loss, for the BUS 776 controls.
6. **I/B/E/S**: analyst following and earnings surprise for the call-window model.
7. **Earnings call dates and transcripts** for the call-window tests (H2).

## Abnormal-return choices (first pass, to revisit with Dr. Bochkay)

- **First pass:** market-adjusted returns (stock return minus CRSP value-weighted index), so letter firms and never-letter firms are measured the same way on the same days.
- **To match Bochkay et al. (2020):** three-day buy-and-hold return minus a size/book-to-market/momentum matched portfolio, BHAR[0,2]. Added once the DGTW file is pulled.
- **Day 0 (changed 2026-11-29):** the date FDA posted the letter on fda.gov (`day0_main`). Robustness: first public date = earlier of the firm's 8-K and FDA's posting (`day0_pub`, BUS 776), and the letter issue date (`day0_alt`). In 27 of the 32 letters with an 8-K the firm announced the letter on or before FDA's posting, so CAR[-30,-2] also matters for those.
