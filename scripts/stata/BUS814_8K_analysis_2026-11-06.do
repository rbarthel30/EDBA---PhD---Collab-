* =====================================================================
* BUS814_8K_analysis_2026-11-06.do
*
* Armando Cuello, DBA dissertation: FDA warning letters and 8-K
* disclosure by medical device firms (SIC 3841-3845).
*
* PURPOSE
* This file builds the firm-quarter 8-K panel and the letter-level file
* into the analyses I use to ask whether, when and how device firms
* disclose an FDA warning letter, and how the market responds:
*   Part 1  Describe the 8-K panel: firms, quarters, filing activity
*   Part 2  Build the comparison sample: firms that received a letter,
*           matched to never-letter device firms in the same calendar
*           quarters
*   Part 3  Test whether letter firms file more 8-Ks around the letter
*           (all filings, Item 5.02, Item 8.01)
*   Part 4  Check that the result does not depend on one firm or on
*           firms with gaps in their filing record
*   Part 5  Figures for the 8-K panel
*   Part 6  The 8-K disclosure pattern: how often, how fast, which item,
*           and whether the firm or the FDA makes the letter public first
*   Part 7  Trace one mid-size firm (iRhythm): its 8-Ks, its stock price
*           and its cumulative abnormal return (illustrative, Yahoo data)
*
* HOW TO RUN IT
* 1. In Section 0, check that the folder path points to EDBA Collab.
* 2. Open this file in Stata's Do-file Editor and click "Do".
* Output is recorded in output/logs/BUS814_8K_analysis_2026-11-06.log;
* figures are saved in output/figures/.
* =====================================================================

version 18
clear all
set more off


* ---------------------------------------------------------------------
* 0. SETUP
* Point Stata at the project folder so every path below is relative to
* it, and record the whole run in one log.
* ---------------------------------------------------------------------
cd "~/Documents/DBA/EDBA Collab"
capture mkdir "data/processed/stata"
capture log close
log using "output/logs/BUS814_8K_analysis_2026-11-06.log", text replace


* =====================================================================
* PART 1. DESCRIBE THE 8-K PANEL
* =====================================================================

* ---------------------------------------------------------------------
* 1.1 Load the panel: one row per firm and fiscal quarter, with the
* number of 8-Ks the firm filed and the items they reported. For the
* description I use fiscal years 2008-2025, the complete years.
* ---------------------------------------------------------------------
import delimited "data/raw/panel/8K_Item_Counts_FiscalQuarter.csv", clear
keep if fyear <= 2025
count

* ---------------------------------------------------------------------
* 1.2 Count 8-K items using the current Sections 1-9 only. Items 1, 11
* and 12 are pre-2004 codes; Item 12 overlaps with Item 2.02 (earnings
* releases) in later years, so keeping it would double count. I drop
* them and rebuild the total number of items per firm-quarter.
* ---------------------------------------------------------------------
drop n_item_1 n_item_11 n_item_12
drop total_items
egen total_items = rowtotal(n_item_*)

* ---------------------------------------------------------------------
* 1.3 Count firms rather than rows, and split them into firms that ever
* received a warning letter and firms that never did.
* ---------------------------------------------------------------------
egen firm_tag = tag(gvkey)
count if firm_tag
tab fda_ever if firm_tag

* ---------------------------------------------------------------------
* 1.4 Describe 8-K activity per firm-quarter, overall and for letter vs.
* never-letter firms: number of filings, number of items, and the two
* items most relevant here (5.02 leadership changes, 8.01 other events).
* This shows whether letter firms differ in their normal filing level,
* which is why later tests compare each firm with its own baseline.
* ---------------------------------------------------------------------
summarize n_filings total_items n_item_5_02 n_item_8_01
tabstat n_filings total_items n_item_5_02 n_item_8_01, by(fda_ever) ///
    statistics(n mean sd median) format(%6.2f)

* ---------------------------------------------------------------------
* 1.5 Show when the letters arrived, by fiscal year (first letter per
* firm and year), to see how letters are spread over the sample period.
* ---------------------------------------------------------------------
tab fyear if fda_letter_fq == 1


* =====================================================================
* PART 2. BUILD THE COMPARISON SAMPLE
* Each letter firm is compared with never-letter device firms over the
* SAME calendar quarters (a stacked, calendar-matched design), so that
* market-wide or seasonal changes in 8-K filing affect both groups alike.
* =====================================================================

* ---------------------------------------------------------------------
* 2.1 Reload the full panel with all years (FY2008-2026). FY2026 is kept
* so that firms with a letter in FY2025 still have four quarters after
* the letter.
* ---------------------------------------------------------------------
import delimited "data/raw/panel/8K_Item_Counts_FiscalQuarter.csv", clear
count

* ---------------------------------------------------------------------
* 2.2 Convert the quarter-end date to a Stata date and a calendar
* quarter. Firms have different fiscal year-ends, so firms are matched
* on the calendar quarter in which their fiscal quarter ends.
* ---------------------------------------------------------------------
generate end_d = date(fqtr_end, "YMD")
format end_d %td
generate cq = qofd(end_d)
format cq %tq

* ---------------------------------------------------------------------
* 2.3 Measure event time: quarters relative to each firm's first letter.
* qi numbers the quarters in order; qi0 is the firm's first letter
* quarter; rel = 0 in the letter quarter, -1 the quarter before, +1 the
* quarter after. Never-letter firms have no event time (missing).
* ---------------------------------------------------------------------
generate qi = fyear*4 + fquarter
bysort gvkey: egen qi0 = min(cond(fda_letter_fq == 1, qi, .))
generate rel = qi - qi0
count if rel == 0

* ---------------------------------------------------------------------
* 2.4 Count each firm's 8-Ks over the whole panel (a firm that never
* files an 8-K cannot show a change in filing) and save the panel.
* ---------------------------------------------------------------------
bysort gvkey: egen tot8k = total(n_filings)
save "data/processed/stata/panel_8k.dta", replace

* ---------------------------------------------------------------------
* 2.5 Letter firms: keep the nine-quarter window around the first letter
* (four quarters before to four after). Keep firms whose window is
* complete in the panel and that filed at least one 8-K.
* ---------------------------------------------------------------------
keep if !missing(qi0) & inrange(rel, -4, 4)
bysort gvkey: generate nwin = _N
keep if nwin == 9 & tot8k > 0
egen tagf = tag(gvkey)
count if tagf

* ---------------------------------------------------------------------
* 2.6 Mark the letter firms (treat = 1) and save them. cohort names each
* letter firm's window, so control firms can be attached to every window
* they overlap. Then save the calendar quarters each window covers.
* ---------------------------------------------------------------------
generate cohort = gvkey
generate byte treat = 1
drop tagf nwin
save "data/processed/stata/treated.dta", replace
keep cohort cq rel
save "data/processed/stata/windows.dta", replace

* ---------------------------------------------------------------------
* 2.7 Control firms: never-letter device firms with at least one 8-K,
* counted only during their active filing span (first to last quarter
* with an 8-K). Quarters before a firm starts filing or after it stops
* (for example, after an acquisition) would add false zeros to the
* control average.
* ---------------------------------------------------------------------
use "data/processed/stata/panel_8k.dta", clear
keep if fda_ever == 0 & tot8k > 0
bysort gvkey: egen first8k = min(cond(n_filings > 0, end_d, .))
bysort gvkey: egen last8k  = max(cond(n_filings > 0, end_d, .))
keep if inrange(end_d, first8k, last8k)
egen tagf = tag(gvkey)
count if tagf

* ---------------------------------------------------------------------
* 2.8 Attach the control firms to each letter firm's window by calendar
* quarter. Each control quarter is copied into every window that covers
* it and takes that window's cohort and event time.
* ---------------------------------------------------------------------
drop first8k last8k tagf rel
joinby cq using "data/processed/stata/windows.dta"
generate byte treat = 0
egen tagf = tag(gvkey)
count if tagf
count
drop tagf

* ---------------------------------------------------------------------
* 2.9 Combine letter firms and controls into one stacked file and look
* at the raw averages: 8-Ks per firm-quarter by event quarter and group.
* ---------------------------------------------------------------------
append using "data/processed/stata/treated.dta"
count
save "data/processed/stata/panel_8k_stacked.dta", replace
tab rel treat, summarize(n_filings) means


* =====================================================================
* PART 3. DO LETTER FIRMS FILE MORE 8-Ks AROUND THE LETTER?
* Paired difference-in-differences. For each letter firm:
*   effect = (the letter firm's change from its year before the letter)
*          - (the change for control firms over the same calendar quarters)
* A t-test then asks whether the average effect across letter firms
* differs from zero.
* Periods: 1 = year before (quarters -4 to -1), 2 = letter quarter (0),
*          3 = year after (+1 to +4).
* The same steps run for three outcomes:
*   n_filings    all 8-K filings
*   n_item_5_02  departure or appointment of directors or officers
*   n_item_8_01  other events (voluntary; often used to announce the letter)
* =====================================================================
foreach y in n_filings n_item_5_02 n_item_8_01 {

    display _newline(2) "================ Outcome: `y' ================"

    * 3.1 Average control firm in each window quarter.
    use "data/processed/stata/panel_8k_stacked.dta", clear
    keep if treat == 0
    collapse (mean) C = `y', by(cohort rel)
    save "data/processed/stata/ctrl_means_`y'.dta", replace

    * 3.2 Place each letter-firm quarter next to its controls' average,
    *     then average by period: T = letter firm, C = its controls.
    use "data/processed/stata/panel_8k_stacked.dta", clear
    keep if treat == 1
    merge 1:1 cohort rel using "data/processed/stata/ctrl_means_`y'.dta", ///
        keep(match) nogenerate
    generate per = cond(rel < 0, 1, cond(rel == 0, 2, 3))
    collapse (mean) T = `y' C, by(cohort per)
    reshape wide T C, i(cohort) j(per)
    summarize T1 T2 T3 C1 C2 C3

    * 3.3 Each firm's effect for the letter quarter and the year after,
    *     and the test across firms (two-sided).
    generate d_letter = (T2 - T1) - (C2 - C1)
    generate d_after  = (T3 - T1) - (C3 - C1)
    ttest d_letter == 0
    ttest d_after == 0
    save "data/processed/stata/firm_effects_`y'.dta", replace
}


* =====================================================================
* PART 4. ROBUSTNESS (all 8-K filings, letter quarter)
* =====================================================================

* ---------------------------------------------------------------------
* 4.1 Check whether one firm drives the result. One firm (gvkey 27810)
* filed an unusually large number of 8-Ks in its letter quarter. The
* median shows the typical firm's effect; the test is then repeated
* without that firm.
* ---------------------------------------------------------------------
use "data/processed/stata/firm_effects_n_filings.dta", clear
summarize d_letter, detail
ttest d_letter == 0 if cohort != 27810

* ---------------------------------------------------------------------
* 4.2 Strict sample: drop six firms whose window contains quarters with
* no 8-Ks at all (OSIS, HAE, RWLK, ENTL, CFN, COCH), which may reflect
* gaps in the filing record rather than real behavior. The file's first
* line is not a usable variable name, so it is skipped and renamed.
* ---------------------------------------------------------------------
import delimited "data/raw/panel/clean_sample_gvkeys.csv", clear ///
    varnames(nonames) rowrange(2)
rename v1 cohort
count
save "data/processed/stata/strict48.dta", replace

use "data/processed/stata/firm_effects_n_filings.dta", clear
merge 1:1 cohort using "data/processed/stata/strict48.dta", keep(match) nogenerate
count
ttest d_letter == 0


* =====================================================================
* PART 5. FIGURES FOR THE 8-K PANEL
* =====================================================================

* ---------------------------------------------------------------------
* 5.1 Figure 1: raw averages, letter firms vs. controls, by event
* quarter, with no adjustment. The y-axis starts at zero so the change
* is shown at its true scale.
* ---------------------------------------------------------------------
use "data/processed/stata/panel_8k_stacked.dta", clear
collapse (mean) avg8k = n_filings, by(rel treat)
list rel treat avg8k, sepby(treat)

twoway (connected avg8k rel if treat == 1, lcolor(navy) mcolor(navy)) ///
       (connected avg8k rel if treat == 0, lcolor(gs8) mcolor(gs8) lpattern(dash) msymbol(square)), ///
    xline(-0.5, lpattern(dot) lcolor(cranberry)) xlabel(-4(1)4) ylabel(0(1)5) ///
    xtitle("Fiscal quarters relative to first FDA warning letter") ///
    ytitle("Average 8-K filings per firm-quarter") ///
    title("8-K filing by letter firms and control firms (raw averages)", size(medium)) ///
    legend(order(1 "Letter firms (54)" 2 "Never-letter device firms (338)") rows(1) position(6)) ///
    note("Control firms are measured in the same calendar quarters as each letter firm's window." ///
         "No adjustment: simple averages per event quarter.", size(small))
graph export "output/figures/fig1_raw_means.png", replace width(2000)

* ---------------------------------------------------------------------
* Figures 2-4 show the comparison quarter by quarter:
*   gap  = the letter firm's 8-Ks minus its controls' average that quarter
*   base = the firm's average gap over quarters -4 to -1
*   g    = gap - base (how far this quarter sits from the firm's usual gap)
* Each point is the average of g across firms, with a 95% confidence
* interval. The quarters before the letter show whether filing was
* already rising before the letter (anticipation).
* ---------------------------------------------------------------------

* ---------------------------------------------------------------------
* 5.2 Figure 2: all 8-K filings.
* ---------------------------------------------------------------------
use "data/processed/stata/panel_8k_stacked.dta", clear
keep if treat == 1
merge 1:1 cohort rel using "data/processed/stata/ctrl_means_n_filings.dta", ///
    keep(match) nogenerate
generate gap = n_filings - C
bysort cohort: egen base = mean(cond(rel < 0, gap, .))
generate g = gap - base
collapse (mean) m = g (sd) s = g (count) n = g, by(rel)
generate lo = m - invttail(n - 1, 0.025) * s / sqrt(n)
generate hi = m + invttail(n - 1, 0.025) * s / sqrt(n)
list rel m lo hi n

twoway (rcap lo hi rel, lcolor(gs8)) (connected m rel, lcolor(navy) mcolor(navy)), ///
    yline(0, lpattern(dash) lcolor(gs10)) xline(-0.5, lpattern(dot) lcolor(cranberry)) ///
    xlabel(-4(1)4) ylabel(-1(1)2) ///
    xtitle("Fiscal quarters relative to first FDA warning letter") ///
    ytitle("Extra 8-Ks per quarter vs. controls") ///
    title("8-K filing around the first FDA warning letter", size(medium)) ///
    note("54 letter firms vs. never-letter device firms in the same calendar quarters." ///
         "Measured against each firm's year before the letter (quarters -4 to -1). Bars = 95% CIs.", size(small)) ///
    legend(off)
graph export "output/figures/fig2_8k_eventstudy.png", replace width(2000)

* ---------------------------------------------------------------------
* 5.3 Figure 3: as Figure 2, without the one extreme firm (gvkey 27810).
* Same scale as Figure 2 so the two can be compared directly.
* ---------------------------------------------------------------------
use "data/processed/stata/panel_8k_stacked.dta", clear
keep if treat == 1
drop if cohort == 27810
merge 1:1 cohort rel using "data/processed/stata/ctrl_means_n_filings.dta", ///
    keep(match) nogenerate
generate gap = n_filings - C
bysort cohort: egen base = mean(cond(rel < 0, gap, .))
generate g = gap - base
collapse (mean) m = g (sd) s = g (count) n = g, by(rel)
generate lo = m - invttail(n - 1, 0.025) * s / sqrt(n)
generate hi = m + invttail(n - 1, 0.025) * s / sqrt(n)
list rel m lo hi n

twoway (rcap lo hi rel, lcolor(gs8)) (connected m rel, lcolor(navy) mcolor(navy) msymbol(diamond)), ///
    yline(0, lpattern(dash) lcolor(gs10)) xline(-0.5, lpattern(dot) lcolor(cranberry)) ///
    xlabel(-4(1)4) ylabel(-1(1)2) ///
    xtitle("Fiscal quarters relative to first FDA warning letter") ///
    ytitle("Extra 8-Ks per quarter vs. controls") ///
    title("8-K filing around the first FDA warning letter, excluding one outlier firm", size(medium)) ///
    note("53 letter firms (excludes one firm with 25 8-Ks in its letter quarter) vs. never-letter device firms." ///
         "Measured against each firm's year before the letter (quarters -4 to -1). Bars = 95% CIs.", size(small)) ///
    legend(off)
graph export "output/figures/fig3_8k_eventstudy_no_outlier.png", replace width(2000)

* ---------------------------------------------------------------------
* 5.4 Figure 4: leadership changes (Item 5.02), to see whether changes
* in directors or officers follow the letter and how long they last.
* ---------------------------------------------------------------------
use "data/processed/stata/panel_8k_stacked.dta", clear
keep if treat == 1
merge 1:1 cohort rel using "data/processed/stata/ctrl_means_n_item_5_02.dta", ///
    keep(match) nogenerate
generate gap = n_item_5_02 - C
bysort cohort: egen base = mean(cond(rel < 0, gap, .))
generate g = gap - base
collapse (mean) m = g (sd) s = g (count) n = g, by(rel)
generate lo = m - invttail(n - 1, 0.025) * s / sqrt(n)
generate hi = m + invttail(n - 1, 0.025) * s / sqrt(n)
list rel m lo hi n

twoway (rcap lo hi rel, lcolor(gs8)) (connected m rel, lcolor(maroon) mcolor(maroon)), ///
    yline(0, lpattern(dash) lcolor(gs10)) xline(-0.5, lpattern(dot) lcolor(cranberry)) ///
    xlabel(-4(1)4) ///
    xtitle("Fiscal quarters relative to first FDA warning letter") ///
    ytitle("Extra Item 5.02 8-Ks per quarter vs. controls") ///
    title("Leadership changes (8-K Item 5.02) around the first FDA warning letter", size(medium)) ///
    note("Item 5.02 = departure or appointment of directors or officers." ///
         "54 letter firms vs. never-letter device firms in the same calendar quarters." ///
         "Measured against each firm's year before the letter (quarters -4 to -1). Bars = 95% CIs.", size(small)) ///
    legend(off)
graph export "output/figures/fig4_502_eventstudy.png", replace width(2000)


* =====================================================================
* PART 6. THE 8-K DISCLOSURE PATTERN
* Do firms file an 8-K when they receive a warning letter? How quickly?
* Under which item (7.01 or 8.01)? And does the firm or the FDA make the
* letter public first? One row per warning letter to a public firm.
* =====================================================================

* ---------------------------------------------------------------------
* 6.1 Load the letters and flag those followed by an 8-K (an 8-K
* mentioning the letter, filed between 7 days before and 90 days after
* the letter date). k8_searched marks whether the firm's 8-Ks were
* searched: letters to conglomerates and to foreign filers (which file
* 6-Ks, not 8-Ks) were not, so for them the answer is unknown.
* ---------------------------------------------------------------------
import delimited "data/processed/letter_event_dates_column5_2026-11-06.csv", clear
count
generate byte has_8k = !missing(k8_date)
tab k8_searched has_8k

* ---------------------------------------------------------------------
* 6.2 Restrict to searched letters, then measure how often an 8-K
* follows and how many days after the letter it is filed. Item 8.01 is
* voluntary, so any 8-K here is the firm's choice, with no deadline.
* ---------------------------------------------------------------------
keep if k8_searched == 1
tab has_8k
summarize k8_lag_days if has_8k, detail

* ---------------------------------------------------------------------
* 6.3 Identify the item used: Item 8.01 (Other Events, filed) or Item
* 7.01 (Regulation FD, furnished). strpos() looks for each item code in
* the list of items the 8-K reported; Item 9.01 only means an exhibit,
* usually a press release, is attached.
* ---------------------------------------------------------------------
generate byte item701 = strpos(k8_items, "7.01") > 0 if has_8k
generate byte item801 = strpos(k8_items, "8.01") > 0 if has_8k
tab item701 item801
list company_name_compustat letter_date k8_date k8_lag_days k8_items if has_8k, noobs clean

* ---------------------------------------------------------------------
* 6.4 Compare the 8-K date with the date the FDA posted the letter, to
* see which source the market hears from first. FDA posting dates are
* available for letters from 2014 on. k8_first = 1 if the 8-K came on or
* before the posting.
* ---------------------------------------------------------------------
generate k8_d   = date(k8_date, "YMD")
generate post_d = date(post_date, "YMD")
format k8_d post_d %td
generate byte k8_first = (k8_d <= post_d) if has_8k & !missing(post_d)
tab k8_first
list company_name_compustat letter_date k8_d post_d if k8_first < ., noobs clean


* =====================================================================
* PART 7. TRACE ONE MID-SIZE FIRM: iRhythm Technologies (IRTC)
* An illustrative case: a mid-cap device firm with its first and only
* warning letter (issued May 25, 2023; 8-K under Item 8.01 on May 30,
* 2023; posted by FDA on June 6, 2023). Stock prices come from Yahoo
* Finance for now; sample-wide returns will use CRSP.
* =====================================================================

* ---------------------------------------------------------------------
* 7.1 iRhythm's 8-K filings in its nine-quarter window, next to the
* average control firm in the same calendar quarters (gvkey 28367).
* ---------------------------------------------------------------------
use "data/processed/stata/panel_8k_stacked.dta", clear
keep if treat == 1 & cohort == 28367
merge 1:1 cohort rel using "data/processed/stata/ctrl_means_n_filings.dta", ///
    keep(match) nogenerate
list rel cq n_filings C n_item_5_02 n_item_8_01 n_item_7_01, noobs clean

* ---------------------------------------------------------------------
* 7.2 Daily closing prices (Yahoo Finance, June 2022 - December 2024)
* for iRhythm, the S&P 500 and the iShares US Medical Devices ETF (IHI).
* Each series is set to 100 on May 30, 2023 (the 8-K date, the last
* close before the market reacted), so the stock and both benchmarks
* can be read on one scale.
* ---------------------------------------------------------------------
import delimited "data/raw/yahoo/irtc_yahoo_daily_2022-06_2024-12.csv", clear
generate d = date(date, "YMD")
format d %td
foreach v in irtc_close gspc ihi {
    egen b_`v' = max(cond(d == td(30may2023), `v', .))
    generate i_`v' = 100 * `v' / b_`v'
}
list d irtc_close i_irtc_close i_gspc i_ihi if inrange(d, td(24may2023), td(07jun2023)), noobs clean

* Figure 5: the stock over the full lifecycle, with the events numbered
* 1-7 (inspection, guidance cut, DOJ subpoena, letter / 8-K / FDA
* posting, first call after the letter, new Form 483s, 510(k) clearance).
twoway (line i_irtc_close d, lcolor(navy) lwidth(medthick)) ///
       (line i_ihi d, lcolor(gs8)) ///
       (line i_gspc d, lcolor(gs12) lpattern(dash)), ///
    xline(`=td(12aug2022)' `=td(02nov2022)' `=td(04may2023)' `=td(03aug2023)' `=td(01aug2024)' `=td(21oct2024)', lcolor(gs10) lpattern(dot)) ///
    xline(`=td(25may2023)' `=td(30may2023)' `=td(06jun2023)', lcolor(cranberry) lpattern(dash)) ///
    text(143 `=td(12aug2022)' "1" 143 `=td(02nov2022)' "2" 135 `=td(04may2023)' "3" ///
         143 `=td(30may2023)' "4" 143 `=td(03aug2023)' "5" 143 `=td(01aug2024)' "6" ///
         143 `=td(21oct2024)' "7", color(black) size(small)) ///
    ylabel(40(20)140) ///
    xlabel(`=td(01jul2022)' `=td(01jan2023)' `=td(01jul2023)' `=td(01jan2024)' `=td(01jul2024)' `=td(01jan2025)', format(%tdMon_CCYY)) ///
    xtitle("") ytitle("Price index (8-K date, May 30, 2023 = 100)") ///
    title("iRhythm (IRTC): stock price before, during and after the FDA warning letter", size(medium)) ///
    legend(order(1 "iRhythm (IRTC)" 2 "Medical device ETF (IHI)" 3 "S&P 500") rows(1) position(6)) ///
    note("1 Inspection ends (Aug 12, 2022)  2 Guidance cut tied to Zio AT (Nov 2022)  3 DOJ subpoena disclosed (May 4, 2023)" ///
         "4 Red: warning letter (May 25), 8-K (May 30), FDA posting (Jun 6, 2023)  5 Q2 2023 call (Aug 3, 2023)" ///
         "6 New Form 483s, CFO exit (Aug 1, 2024)  7 First 510(k) clearance (Oct 21, 2024)" ///
         "Source: Yahoo Finance daily closing prices (illustrative).", size(vsmall)) ///
    graphregion(margin(r+4))
graph export "output/figures/fig5_irtc_price_lifecycle.png", replace width(2000)
graph export "output/figures/fig5_irtc_price_lifecycle.pdf", replace

* ---------------------------------------------------------------------
* 7.3 Cumulative abnormal return (CAR), day by day, to show how the
* market's reaction builds over time rather than only in a short window.
* Abnormal return = iRhythm's daily return minus the device ETF's return
* the same day. Day 0 = May 31, 2023, the first trading day after the
* 8-K; the CAR is cumulated and set to zero on day -1 (May 30).
* ---------------------------------------------------------------------
generate ar = (irtc_close / irtc_close[_n-1] - 1) - (ihi / ihi[_n-1] - 1)
generate t = _n
summarize t if d == td(31may2023)
generate rel = t - r(mean)
keep if inrange(rel, -20, 60)
generate car = sum(ar)
egen c0 = max(cond(rel == -1, car, .))
replace car = 100 * (car - c0)
list d rel car if inlist(rel, -20, -1, 0, 1, 2, 4, 20, 45, 60), noobs clean

* Figure 6: the CAR path from 20 trading days before to 60 after.
twoway (connected car rel, lcolor(navy) mcolor(navy) msize(vsmall)), ///
    yline(0, lpattern(dash) lcolor(gs10)) ///
    xline(-3, lcolor(gs10) lpattern(dot)) xline(-0.5, lcolor(cranberry) lpattern(dash)) ///
    xline(4 45, lcolor(gs10) lpattern(dot)) ///
    text(4 -3 "Letter issued (not yet public)", place(w) size(vsmall)) ///
    text(4 0 "8-K reaction", place(e) size(vsmall)) ///
    text(-8 4 "FDA posts letter (day +4)", place(e) size(vsmall)) ///
    text(4 45 "Q2 2023 call (day +45)", place(w) size(vsmall)) ///
    ylabel(-30(5)5) xlabel(-20(10)60) ///
    xtitle("Trading days relative to first trading day after the 8-K (May 31, 2023 = 0)") ///
    ytitle("Cumulative abnormal return (%)") ///
    title("iRhythm: cumulative abnormal return around the warning letter", size(medium)) ///
    note("Abnormal return = iRhythm daily return minus iShares US Medical Devices ETF (IHI) return; cumulated from day -1 (May 30, 2023) = 0." ///
         "Source: Yahoo Finance daily closing prices. Illustrative single-firm example; sample CARs will use CRSP.", size(vsmall)) ///
    legend(off)
graph export "output/figures/fig6_irtc_car.png", replace width(2000)
graph export "output/figures/fig6_irtc_car.pdf", replace


* ---------------------------------------------------------------------
* Done. Close the log.
* ---------------------------------------------------------------------
log close
