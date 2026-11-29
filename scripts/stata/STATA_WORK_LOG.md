# Stata Work Log: FDA Warning Letter Event Study

Running record of what was built, what was decided, and what is outstanding. Newest session first. Location: `EDBA Collab/scripts/stata/STATA_WORK_LOG.md`.

---

## Session 6 — November 29, 2026: day 0 = FDA posting date, event file rebuilt

- New day 0: the date FDA posted the letter on fda.gov, now known for **208 of 214** letters (was 36), from scripts 28-29 (see tabs 'Posting and close-out dates', 'Inspection before letter' and 'Timeline summary' in the warning letter file). Robustness: `day0_pub` (earlier of 8-K and FDA posting, BUS 776), `day0_alt` (issue date).
- `letter_event_dates_column5_2026-11-29.csv` (script 24) replaces the 2026-11-06 file; `00_master.do`, `01_events.do`, `04_event_grid.do` comment and README updated. `01_events.do` tested in batch: 208 letters with day 0, 128 of the 132 in the device universe (was 44 tier 1).
- Timing (medians): inspection end to letter 125 days; letter to day 0 19 days; inspection end to day 0 153.5 days (the anticipation window, 194 letters); letter to close-out 535.5 days (110 closed).
- Who goes first, 32 letters with an 8-K: 8-K before posting 23, same day 4, FDA first 5; 8-K median 9 days before posting. Replaces the Nov 6 "6 of 10". 53 letters still not searched for 8-Ks/6-Ks.
- Not rerun: return steps 03-07 (CRSP not pulled; only iRhythm). `BUS814_8K_analysis_2026-11-06.do` left as sent to the chair (it still reads the Nov 6 file).
- Methods note for Dr. Bochkay: with day 0 = posting, firms that announce first (23 of 32 with an 8-K) react before day 0; keep CAR[-30,-2] and `day0_pub` as robustness.
- EIR FOIA request submitted 2026-11-29, FDA reference FDA-FOIA-2026-11525.

## Session 1h — November 6, 2026: event-date file rebuilt on column 5

`scripts/24_build_letter_event_dates.py` now reads the 214 column 5 letters of the warning letter file, with its company and gvkey. New file: `data/processed/letter_event_dates_column5_2026-11-06.csv`; the old `letter_event_dates_2026-11-06.csv` is kept. `00_master.do` and `01_events.do` point to the new file. Not yet run in Stata.

| | Old (172 flagged public) | New (214 column 5) |
|---|---|---|
| Firms | 88 | 111 |
| With an 8-K | 28 (16.3%) | 32 (15.0%) |
| Item 8.01 / 7.01 / 2.02 | 24 / 4 / 0 | 27 / 5 / 1 |
| Days to 8-K, median | 6 | 6.5 |
| Day 0, tier 1 | 54 (31%) | 58 (27%) |
| Tier 1 + 2 | 91 (53%) | 96 (45%) |
| No date | 81 | 118 |
| In the device panel: letters / firms / tier 1 | 115 / 56 / 40 | 132 / 62 / 44 |

- These replace the preview figures in Sessions 1 and 1b. The 173 letters on both lists kept identical dates.
- Blank dates are not all real blanks. 53 of the 214 were never in the 8-K search (SEC code outside 3841-3845 and 2833-2836), and 53 are not in the 10-Q/10-K file. New flags: `k8_searched`, `post_searched`, `periodic_searched`.

---

## Sent to chair — November 6, 2026 (afternoon)
Armando emailed Dr. Bochkay (cc Dr. Chychyla) the package in `output/chair_package_2026-11-09/`: results summary (version b, with "How to read it" notes), do-file (Parts 1-7, purpose comments only), session logs PDF, gvkey list. Asks: Compustat annual + CRSP daily returns for the 473 gvkeys; fast way to pull 8-K text and what to code; earnings-call transcripts and timing of textual analysis. EIR access noted as FOIA-only.
- Benchmark note: iRhythm CAR is robust to benchmark (S&P 500 or device ETF, market-adjusted or market model: day 0 -5% to -7%, day +4 about -18% to -19%). Full sample: market model vs. CRSP VW as main CAR; DGTW-matched BHAR (Bochkay et al. 2020) and industry-adjusted as robustness.

## Session 5 — November 6, 2026: 8-K pattern and iRhythm trace (Armando)
Log: `output/logs/step8_8k_pattern.log`. Do-file Parts 6-7 added to `BUS814_8K_analysis_2026-11-06.do`; full run verified 15:08 (no errors). Figures: `fig5_irtc_price_lifecycle`, `fig6_irtc_car` (.png/.pdf). Data: `data/raw/yahoo/irtc_yahoo_daily_2022-06_2024-12.csv` (Yahoo Finance via browser; IRTC, ^GSPC, IHI; 650 days; checksums matched).

- 8-K pattern (Dr. Bochkay): 214 letters; 53 not searched (conglomerates, foreign filers filing 6-Ks) -> base 161. **32 of 161 (19.9%)** followed by an 8-K; lag median 6.5 days (mean 9.25, 1-41); **Item 8.01: 27, Item 7.01: 5**; 8-K on/before FDA posting in 6 of 10 (posting dates 2014+).
- iRhythm (gvkey 28367): letter quarter 2023q2 5 8-Ks vs 3.30 controls. Price 121.68 (May 30) -> 114.27 (May 31) -> 102.98 (Jun 6). CAR vs IHI: day 0 -6.5%, +4 -18.4%, +20 -21.2%, +45 -5.7% (Q2 call), +60 -10.9%. No pre-letter run-up.
- Corrections for the iRhythm worked example doc: Aug 4, 2023 = +18.3% to $115.30 (not +19.3% to $116.32); Oct 22, 2024 = +21.7% day, week +20.8% (not ~25%).
- To check: cause of the -14.8% drop on Sep 21, 2022 (not explained by current timeline).
- Deferred (Armando's next step, in email): code the content of the 32 8-Ks; search 8-Ks/6-Ks for the 53 unsearched letters.

## Session 4 — November 6, 2026: raw-means chart and robustness (Armando)
Logs: `step6_raw_means.log`, `step7_robustness.log`. Figures: `step6_raw_means.png`, `step7_8k_eventstudy_no_outlier.png`. Files: `firm_effects.dta`, `strict48.dta`.

- Raw means chart: controls flat ~2.5–2.6; letter firms ~2.8–3.0, peak 4.07 at quarter 0.
- Firm-level letter-quarter effect: mean 1.00, **median 0.48**, max 21.6 (gvkey 27810, 25 8-Ks in its letter quarter).
- Excluding gvkey 27810 (53 firms): **+0.61, t = 2.50, p = 0.016**.
- Strict sample (48 firms): **+1.02, t = 1.98, p = 0.053** (same size, less power).
- Figure without the outlier: quarter 0 = 0.61 (CI 0.12 to 1.10); all other quarters include zero; same y-scale as the first figure.

## Session 3 — November 6, 2026: item-level tests and quarter-by-quarter figure (Armando)
Logs: `output/logs/step3_items.log`, `output/logs/step4_figure.log`. Figure: `output/figures/step4_8k_eventstudy.png`.

Paired test, 54 windows (all match the Python check):
| Outcome | Letter quarter | p | Year after | p |
|---|---|---|---|---|
| All 8-K filings | +1.00 | .033 | −0.09 | .60 |
| Item 5.02 | +0.39 | .024 | +0.15 | .064 |
| Item 8.01 | +0.40 | .068 | −0.06 | .45 |

Quarter-by-quarter (gap vs. controls, minus each firm's −4..−1 average gap; 95% CIs): −4 −0.14, −3 −0.16, −2 −0.06, **−1 +0.36 (CI −0.09 to 0.82)**, **0 +1.00 (0.08 to 1.92)**, +1 −0.03, +2 0.02, +3 0.02, +4 −0.37. Only quarter 0 excludes zero. Raw gap is ~0.4 in every pre quarter (letter firms file more throughout), hence the firm baseline.
- Point for chairs: the −1 bump is not significant but visible; likely the FDA inspection / Form 483 preceding the letter. Worth one sentence in the proposal.
- (b) fixed-effects regression on hold at Armando's request.

Leadership-change figure (Item 5.02; log `step5_figure_502.log`, figure `output/figures/step5_502_eventstudy.png`): −4 −0.17 (CI −0.32 to −0.01), −3 −0.07, −2 0.17, −1 0.06, **0 +0.39 (0.05 to 0.72)**, +1 0.07, **+2 +0.36 (0.06 to 0.66)**, **+3 +0.29 (0.02 to 0.56)**, +4 −0.12. Two waves: letter quarter and 6–9 months later. Caveats: −4 borderline negative (52 firms); several intervals over nine quarters.

## Session 2 — November 6, 2026: BUS 776 comparison reproduced by hand in Stata (Armando)
Log: `output/logs/step2_comparison.log` (16 steps). Working files in `data/processed/stata/`: `panel_8k.dta`, `treated.dta`, `windows.dta`, `panel_8k_stacked.dta`, `ctrl_means.dta`.

- Full panel kept (FY2008–2026, 18,376 rows): FY2026 is needed for the +4 quarters of FY2025 letters (dropping it gives 52 letter firms, not 54).
- Letter firms with a full −4..+4 window and ≥1 8-K: **54**. Controls (never-letter, ≥1 8-K, active filing span): **339**; 338 overlap at least one window. Stacked file: 66,747 rows (66,261 control + 486 letter).
- Control means per window quarter: 484 cells (two windows start in 2007q4, which has no active control).
- Means, all 8-K filings: letter firms 3.04 → **4.07** → 3.00; controls **2.54 → 2.58** → 2.60.
- Paired test (54 windows): letter quarter **+1.00, t = 2.19, p = 0.033** (95% CI 0.08 to 1.92); year after **−0.09, t = −0.52, p = 0.60**. Exact match with BUS 776.
- Note for chairs: one letter firm filed 25 8-Ks in its letter quarter; check with the strict 48-firm sample.

Next (Armando's choice): (a) same test for Items 5.02 and 8.01, then (c) quarter-by-quarter figure. (b) fixed-effects regression on hold.

## Session 1g — November 6, 2026: FDA inspection data (chairs' request)

Chairs asked for EIRs for all inspections in the period. EIRs are not available in bulk (reading room lists 36 across all industries, none labeled device; otherwise FOIA), so the FDA Data Dashboard summary was pulled instead.

- Scripts 25-26 (Python, outside the Stata pipeline). Output: `data/processed/device_inspections_summary_by_year_2026-11-06.xlsx`, next to the warning letter file, with matching column numbers; two figures in `output/figures/`.
- Cut to the warning letter file's window (Oct 2, 2008 to Sep 1, 2026), calendar years, and its companies only.
- 33,123 device inspections; 2,416 at column 2 companies; 2,725 at column 4 companies. Of the 214 column 5 letters, 185 are tied to an inspection (178 distinct), 130 confirmed by the letter's own date; median 125 days to the letter.
- Alias table checked row by row and moved to exact dates (evidence in `data/external/inspection_company_aliases.csv`). 11 rows corrected; 87 inspections changed company; columns 1, 5, 6, 7 and the timing did not change.
- Script 19 has Cordis leaving J&J on 2015-10-19; Cardinal's 10-Q says 2015-10-02. No letter is affected, so script 19 was left as is.
- Letter lists reconciled (`data/processed/warning_letter_sample_reconciliation_2026-11-06.xlsx`, script 27): 206 less 33 plus 41 = 214. The BUS 776 panel already follows column 5 (all 114 letter quarters); only script 24's event-date file uses the 206.
- Open: update the warning letter file's reason for case 423378 (Zynex).

---

## Session 1f — November 6, 2026: first hands-on Stata session, descriptive statistics (Armando, Stata 19.5 SE)
Log: `output/logs/step1_descriptives.log` (closed 6 Nov 2026, 12:26).
Data: `data/raw/panel/8K_Item_Counts_FiscalQuarter.csv`, commands typed one at a time.

Commands learned: `cd`, `log using`, `import delimited`, `describe`, `count`, `keep if`, `drop`, `egen rowtotal`, `egen tag`, `tab`, `summarize`, `tabstat`, `log close`.

Results (all match the Python reconciliation):
- **17,524 firm-quarters**; **473 firms** (411 never-letter, 62 letter firms).
- Item counts rebuilt from **8-K Sections 1–9 only** (chair decision, Nov 6).
- **110 letter quarters** (first letter per fiscal year): 79 (72%) in FY2009–2015; none in FY2020; FY2025 = 7.

Next: Next session builds the letter-firm vs. control comparison (BUS 776 table) in Stata, one step at a time.

## Session 1e — November 6, 2026: project memory reconciled; item-code rule

### Done
1. **Reconciled `PROJECT_MEMORY_FDA_letters_8K.md`** (project doc from the earlier panel chat) against the data and scripts. All sample counts (473 / 62 / 58 / 56 / 54 / 48; 339 controls; 76 non-filers) and event-time totals for the 54 firms match exactly (all filings 153, 154, 160, 185, **220**, 164, 166, 171, 148; Item 5.02 22, 26, 39, 35, **52**, 34, 49, 47, 23; Item 8.01 27, 30, 34, 38, **55**, 31, 35, 32, 25).
2. **Wording clarified:** the memory file says controls are averaged "among the controls filing that quarter." The numbers (2.54 → 2.58) reproduce only with each control firm's **active filing span** (first to last 8-K), not "has a filing that quarter." The do-file uses the active-span rule.

### Decision
- **D7. 8-K item counts use Sections 1–9 only** (chair, Nov 6, 2026). Items 1, 11 and 12 (pre-2004 legacy codes) are dropped and `total_items` is rebuilt from the 28 current item columns. Item 12 duplicated Item 2.02 from 2020 on (3,654 filings; identical from 2022); Items 1 and 11 had 1 and 6 filings. `n_filings` and the item-level results (5.02, 8.01, 7.01, 2.02) are unaffected. FY2008–2025 mean `total_items` falls from 4.88 to 4.70 per firm-quarter. Applied in `10_panel_8k.do` (Section 1). This closes open point 1 in the project memory file.

---

## Session 1d — November 6, 2026: BUS 776 numbers fully reconciled

### Done
1. **Read the earlier panel analysis** in `Documents/Panel Data/Analysis/` (scripts and charts from the other chat): `build_3_questions.py`, `answer_control_firms_same_quarters.py`, `sample_tree.py`, and the figures.
2. **Found the two differences** behind the unmatched BUS 776 numbers:
   - Control firms count only within their **active filing span** (first to last quarter with an 8-K).
   - p-values come from a **paired t-test across the 54 windows** (each letter firm's change from its year before, minus the control firms' change in the same calendar quarters).
3. **Exact reproduction** (Python check): controls 2.54 → 2.58; letter quarter **+1.00 (p = 0.033)**; year after **−0.09 (p = 0.60)**. All BUS 776 figures now reproduce.
4. **`10_panel_8k.do` updated:** controls restricted to the active filing span; new Section 4b runs the BUS 776 paired test for all filings, Item 5.02 and Item 8.01. The fixed-effects regression stays as a second, more formal version of the same comparison.
5. **Strict sample copied** to `data/raw/panel/clean_sample_gvkeys.csv`: 48 firms (54 minus 6 with structural zeros in the window: OSIS, HAE, RWLK, ENTL, CFN, COCH), per the sample tree in the earlier analysis.

### Note
- The Session 1c regression numbers were computed before the active-span rule; rerun values will shift slightly. Section 4b is the one to compare with BUS 776.

---

## Session 1c — November 6, 2026: the firm-quarter 8-K panel

### Done
1. **Panel stored in the repo:** `data/raw/panel/8K_Item_Counts_FiscalQuarter.xlsx` (original) and `.csv` (same data, ISO dates, for Stata). 18,376 firm-quarters, 473 firms, FY2008–2026; 17,524 firm-quarters in FY2008–2025.
2. **Sample rules recovered and documented.** BUS 776's 54 letter firms and 339 controls are reproduced exactly by: letter firms = first letter quarter with all nine quarters (−4…+4) in the panel and at least one 8-K over the panel; controls = never-letter firms with at least one 8-K; both counted over all panel years.
3. **Do-file `10_panel_8k.do`** (runs without WRDS; added to `00_master.do`): panel description; stacked, calendar-matched difference-in-differences with cohort × calendar-quarter fixed effects and firm-clustered SEs; quarter-by-quarter estimates and figure.
4. **Python replication of the design (to check the Stata run against):**

| Outcome | Letter quarter | p | After (+1…+4) | p |
|---|---|---|---|---|
| All 8-K filings | **+1.03** | 0.025 | −0.05 | 0.79 |
| Item 5.02 (officer changes) | **+0.39** | 0.018 | +0.16 | 0.047 |
| Item 8.01 (other events) | +0.41 | 0.057 | −0.05 | 0.53 |
| Item 7.01 (Reg FD) | +0.12 | 0.37 | +0.04 | 0.63 |
| Item 2.02 (earnings) | +0.11 | 0.08 | +0.02 | 0.63 |

   Quarter by quarter (all filings, vs. quarter −4): −3: −0.03; −2: +0.06; −1: **+0.50** (p = 0.14); 0: **+1.16** (p = 0.02); +1 to +4: −0.17 to +0.21, none significant. Raw means, letter firms: 2.83–2.96 in quarters −4…−2, 3.43 in −1, 4.07 in the letter quarter.

### Matches and differences vs. BUS 776 (superseded by Session 1d)
- Letter quarter, all filings (+1.0, p = 0.03) and Item 5.02 (+0.39, p = 0.02): **reproduced**.
- Letter firms' pre-period means (2.9 in −4…−2; 3.4 in −1): **reproduced**.
- **Not reproduced:** BUS 776 reported "no lasting difference afterward (p = 0.61)"; this design gives p = 0.79. BUS 776 gave control means of 2.5–2.6; this design gives about 2.1 (2.3 counting each control firm-quarter once). The original calculation may have weighted controls differently. Worth checking against the BUS 776 working files before the numbers go into the proposal.
- **New:** Item 5.02 stays elevated after the letter (+0.16, p = 0.047), consistent with leadership changes continuing into the following year.

---

## Session 1b — November 6, 2026 (afternoon): day-0 coverage

### Done
1. **Third disclosure channel added** to `scripts/24_build_letter_event_dates.py`: the first 10-Q/10-K filed 0–135 days after the letter whose MD&A or risk factors substantively discuss a warning letter (flags from scripts 17/18), for a period ending no more than one quarter before the letter. New columns: `periodic_date`, `periodic_form`, `periodic_lag_days`, `first_disclosure_date` (earliest of 8-K, FDA posting, 10-Q/10-K), `day0_tier`.
2. **Coverage, letters to publicly traded parents (172):**
   - Tier 1 (8-K or FDA posting): **54**
   - Tier 2 (10-Q/10-K only): **37**
   - None: **81**
   - Day 0 available rises from 54 (31%) to **91 (53%)**; most of the gain is in 2010–2013.
   - 10-Q/10-K lag from the letter: median **63 days** (range 5–119).
   - Check: iRhythm's tier-2 date = Aug 4, 2023 (Q2 10-Q); its day 0 stays May 30 (8-K, tier 1).
3. **Do-files updated:** `01_events.do` reads the new columns and creates `day0_ext`; `04_event_grid.do` switch now has three settings: `"main"` (tier 1), `"ext"` (tiers 1 + 2), `"alt"` (letter issue date).

### Decision
- **D6. Main sample stays tier 1.** Tier-2 dates are usually about two months after the letter, and for pre-2014 letters FDA's posting (not observed) may have come first, so the 10-Q/10-K date can be after the market already knew. Use tier 2 for the CAR evolution figure and as robustness, not for the three-day shock test.

### Still open on Issue 1
- Recover FDA posting dates for 2008–2013 from FDA's archived year-index pages (would move letters from tier 2 or none into tier 1). Needs Ryan's script-23 cache or a new archive pull.
- 81 letters still have no disclosure date; they can only enter through the letter issue date (`"alt"`).

---

## Session 1 — November 6, 2026

### Done
1. **Event-date file built** (`scripts/24_build_letter_event_dates.py` → `data/processed/letter_event_dates_2026-11-06.csv`). One row per gvkey-linked device warning letter (206) with: letter issue date; first 8-K mentioning a warning letter (−7 to +90 days, items, URL); FDA posting date where the FDA page records it; first public date (day 0 = earlier of 8-K and FDA posting, as in BUS 776); which source set day 0; whether it is the firm's first letter.
   - Check: iRhythm (case 643474) → letter May 25, 2023; 8-K May 30 (Item 8.01); FDA posting June 6; day 0 = May 30 (8-K). Matches the hand-built worked example.
2. **Device universe file** (`data/processed/device_universe_gvkeys_2026-11-06.csv`): 473 gvkeys from the firm-quarter 8-K panel; 62 letter firms, 411 never-letter firms. Doubles as the WRDS request list.
3. **Stata pipeline drafted** in `scripts/stata/` (00_master to 07_irhythm_case) with a README listing the exact WRDS pulls. Steps 01–02 run on project data now; 03–07 wait for the WRDS extracts.
4. **8-K pattern, preliminary** (Python preview of what `02_8k_pattern.do` will report; rerun in Stata to confirm):
   - Letters to publicly traded parents: **172**.
   - With an 8-K mentioning the letter: **28 (16%)**. Item 8.01: 24; Item 7.01: 4; Item 2.02: 0.
   - Days from letter to 8-K: median **6**, mean 9.3, range 2–41.
   - Day 0 available: **54 of 172 (31%)**: 24 set by the 8-K, 30 by FDA posting.
   - FDA posting dates exist only for letters from **2014 on** (see Issue 1).

### Decisions made (revisit with Dr. Bochkay)
- **D1. Abnormal returns, first pass = market-adjusted** (return minus CRSP value-weighted index) for both letter and never-letter firms. Bochkay, Hales and Chava (2020) use **BHAR[0,2]** against a size/book-to-market/momentum matched portfolio (checked in the full text); add once the DGTW benchmark file is pulled. BUS 776 calls the measure a "three-day CAR"; the proposal should say which benchmark is used.
- **D2. Control firms = never-letter firms in the SIC 3841–3845 universe** (411), measured on the same calendar days. BUS 776 used the 339 that file 8-Ks; that filter can be added as a robustness check.
- **D3. Letter firms restricted to the SIC 3841–3845 universe** (drops letters to parents such as J&J or Abbott that are classified outside device SICs), to match BUS 776. Easy to relax.
- **D4. Windows:** CAR[−1,+1] for the shock (H1); CAR[−30,−2] for anticipation (BUS 776 Threat 2); path from −30 to +250 for the evolution figure (H3).
- **D5. Inference:** year-quarter fixed effects; standard errors clustered by firm; report the number of letter firms alongside the number of observations (BUS 776).

### Issues found
1. **Day-0 coverage is thin for 2009–2013, the peak letter years.** FDA's old /ICECI/ pages show only "Page Last Updated", which can be years after the letter (one 2008 letter shows 2015), so posting dates were left missing for them. Only 16% of letters have an 8-K. Options:
   - (a) Recover FDA posting dates for 2008–2013 from FDA's archived year-index pages (script 23 already reads these; check whether they list a posted date).
   - (b) Add the firm's first **10-Q/10-K that mentions the letter** as a disclosure channel (`combined_9_28_26.csv` already flags MD&A/risk-factor mentions by filing), and define day 0 as the earliest of 8-K, periodic filing, and FDA posting.
   - (c) Use the letter issue date as day 0 with a wider window (robustness option already in `04_event_grid.do`).
   - Recommendation: (a) + (b) first, (c) as robustness. Raise with Dr. Bochkay.
2. **8-K detection is a lower bound.** It relies on script 15's classification of 8-K text; a firm may disclose in an 8-K exhibit or press release the classifier missed.
3. **Stata not run yet.** The do-files were written without access to Stata, so the first run may need small fixes. Send the log (`output/logs/stata_master.log`) after the first run.

### Outstanding (next sessions)
- [ ] **Firm size (Dr. Bochkay):** Dr. Bochkay will pull WRDS data (Compustat + CRSP). Pull Compustat Fundamentals Annual for the 473 gvkeys (`data/processed/wrds_gvkey_list_473.txt`; spec = README file 8), then build the firm-characteristics table (letter vs. never-letter firms, year before the letter) in Stata step by step.
- [x] **End of today's Stata work: package for chair meeting (Mon Nov 9), to email:** built in `output/chair_package_2026-11-09/` (summary .docx, logs PDF, commented do-file `BUS814_8K_analysis_2026-11-06.do`, 4 figures, gvkey list). **Verified Nov 6, 14:26:** Armando ran the do-file end to end with no errors; every count, test and figure matches (log `output/logs/BUS814_8K_analysis_2026-11-06.log`). clean do-file(s) of what Armando ran, log(s) as PDF, one-page results summary.
  - Do-files must carry plain-English commentary above every block (what it does and why, in Armando's words) so he can speak to each step with the chairs.
- [ ] Armando: run `00_master.do` (steps 01, 02 and 10) and send the log; compare step 10 with the table in Session 1c.
- [ ] Armando/Ryan: pull the three WRDS files (CCM link, CRSP daily, CRSP index) per the README; then rerun to get H1, the CAR path figure, and the iRhythm figure.
- [x] Day-0 fix, step 1: 10-Q/10-K channel added (Session 1b).
- [ ] Day-0 fix, step 2: FDA posting dates for 2008–2013 from archived index pages (Issue 1).
- [ ] Pull DGTW benchmarks → BHAR[0,2] (match Bochkay et al. 2020).
- [ ] Compustat quarterly controls + letter severity → full BUS 776 model (a).
- [ ] Determinants regression (letter = 1/0), chair's October request (needs Compustat).
- [ ] Earnings call dates, transcripts, I/B/E/S → call-window model (H2) and the CAR path split by remedial specificity (H3).
- [~] Descriptive statistics: panel-level descriptives done in Session 1f; firm size etc. still needs Compustat.
