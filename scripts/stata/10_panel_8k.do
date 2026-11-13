* =============================================================
* Script:  scripts/stata/10_panel_8k.do
* Author:  Armando Cuello (drafted with Claude, Nov 6, 2026)
* Purpose: Firm-quarter 8-K panel (BUS 776 Assignment 2, Section 3):
*          (1) describe the panel; (2) stacked, calendar-matched comparison of
*          8-K filing by letter firms vs. never-letter device firms around the
*          letter quarter; (3) quarter-by-quarter (event-study) estimates and
*          figure, including the anticipation check (quarters -4 to -1).
* Input:   $RAW/panel/8K_Item_Counts_FiscalQuarter.csv
*          (one row per gvkey x fiscal quarter; FY2008-2026; 473 SIC 3841-3845 firms)
* Outputs: $OUT/tables/panel_descriptives.csv
*          $OUT/tables/panel_8k_did.csv
*          $OUT/tables/panel_8k_eventstudy.csv
*          $OUT/figures/panel_8k_eventstudy.png
* Sample rules (reproduce BUS 776 exactly: 54 letter firms, 339 control firms):
*   Letter firms: first letter quarter with all 9 quarters (-4..+4) in the
*                 panel, and at least one 8-K filed over the panel.
*   Controls:     never-letter firms (fda_ever = 0) with at least one 8-K,
*                 counted only within their active filing span.
*   Matching:     each letter firm is a cohort; control firm-quarters in the
*                 same calendar quarters as the cohort's window (stacked).
* Model:   y = b1 Treat + b2 Treat x LetterQtr + b3 Treat x Post
*              + cohort x calendar-quarter FE + e,   SEs clustered by firm.
*          Baseline period = quarters -4 to -1.
* Check:   Section 4b reproduces the BUS 776 paired test exactly (Python check,
*          Nov 6). The regression in Section 4 is the same comparison with
*          fixed effects and firm-clustered SEs (expect about +1.0 in the letter
*          quarter for all filings).
* Strict sample (48 firms, robustness): data/raw/panel/clean_sample_gvkeys.csv
* =============================================================

* ---------- 1. Load and set up the panel ----------
import delimited "$RAW/panel/8K_Item_Counts_FiscalQuarter.csv", clear varnames(1)

foreach v in fqtr_start fqtr_end fye end_date last_8k_date {
    generate `v'_d = date(`v', "YMD")
    format `v'_d %td
    drop `v'
    rename `v'_d `v'
}

generate int qi = fyear * 4 + fquarter              // fiscal-quarter counter
generate cq = qofd(fqtr_end)                        // calendar quarter of the fiscal quarter's end
format cq %tq
label variable qi "Fiscal-quarter counter (fyear*4 + fquarter)"
label variable cq "Calendar quarter in which the fiscal quarter ends"

bysort gvkey: egen tot8k = total(n_filings)
bysort gvkey: egen qi0   = min(cond(fda_letter_fq == 1, qi, .))
generate rel = qi - qi0
label variable rel "Fiscal quarters relative to the firm's first letter quarter"

xtset gvkey qi
save "$WORK/panel_8k.dta", replace

* ---------- 2. Describe the panel (FY2008-2025, as in BUS 776) ----------
preserve
    keep if fyear <= 2025
    display _newline "=== Panel structure, FY2008-2025 ==="
    xtdescribe, patterns(0)
    egen tagf = tag(gvkey)
    count if tagf
    bysort gvkey: generate nq = _N
    summarize nq if tagf, detail
    tab fda_ever if tagf
    tab end_status if tagf
    display _newline "Letter quarters by fiscal year:"
    tab fyear if fda_letter_fq == 1
    display _newline "8-K activity per firm-quarter, letter vs. never-letter firms:"
    tabstat n_filings total_items n_item_2_02 n_item_5_02 n_item_7_01 n_item_8_01, ///
            by(fda_ever) statistics(mean sd) format(%6.2f)

    collapse (count) firm_quarters = qi (mean) filings = n_filings ///
             (mean) item_502 = n_item_5_02 (mean) item_801 = n_item_8_01, by(fda_ever)
    export delimited using "$OUT/tables/panel_descriptives.csv", replace
restore

* ---------- 3. Build the stacked, calendar-matched sample ----------
* letter-firm windows
use "$WORK/panel_8k.dta", clear
keep if !missing(qi0) & inrange(rel, -4, 4)
bysort gvkey: generate nwin = _N
keep if nwin == 9 & tot8k > 0
generate cohort = gvkey
generate byte treat = 1
display _newline "Letter firms with a full window: "
egen tagf = tag(gvkey)
count if tagf
drop tagf nwin
tempfile treated
save `treated'

* the calendar quarters of each cohort's window
keep cohort cq rel
tempfile windows
save `windows'

* never-letter firms that file 8-Ks, joined to every cohort sharing the quarter.
* As in BUS 776, a control firm counts only during its active filing span
* (from its first to its last quarter with an 8-K), so quarters before a firm
* starts filing or after it stops (e.g., acquired) do not add structural zeros.
use "$WORK/panel_8k.dta", clear
keep if fda_ever == 0 & tot8k > 0
bysort gvkey: egen first8k = min(cond(n_filings > 0, fqtr_end, .))
bysort gvkey: egen last8k  = max(cond(n_filings > 0, fqtr_end, .))
keep if inrange(fqtr_end, first8k, last8k)
drop first8k last8k
drop rel
joinby cq using `windows'
generate byte treat = 0
display _newline "Control firms: "
egen tagf = tag(gvkey)
count if tagf
drop tagf

append using `treated'

generate byte letterq = (rel == 0)
generate byte post    = (rel >= 1)
egen long fe = group(cohort cq)
generate relc = rel + 5                             // 1..9 (1 = quarter -4)
label define relc 1 "-4" 2 "-3" 3 "-2" 4 "-1" 5 "0" 6 "+1" 7 "+2" 8 "+3" 9 "+4"
label values relc relc
save "$WORK/panel_8k_stacked.dta", replace

display _newline "Mean 8-K filings per firm-quarter by event quarter:"
tab rel treat, summarize(n_filings) means

* ---------- 4. Difference-in-differences: letter quarter and after ----------
tempname h
postfile `h' str14 outcome double(b_letterq p_letterq b_post p_post) int(n_treated n_control) ///
    using "$WORK/did_results.dta", replace

foreach y in n_filings n_item_5_02 n_item_8_01 n_item_7_01 n_item_2_02 {
    display _newline(2) "=============== `y' ==============="
    areg `y' i.treat i.treat#i.letterq i.treat#i.post, absorb(fe) vce(cluster gvkey)
    local bq = _b[1.treat#1.letterq]
    local pq = 2 * ttail(e(df_r), abs(_b[1.treat#1.letterq] / _se[1.treat#1.letterq]))
    local bp = _b[1.treat#1.post]
    local pp = 2 * ttail(e(df_r), abs(_b[1.treat#1.post] / _se[1.treat#1.post]))
    post `h' ("`y'") (`bq') (`pq') (`bp') (`pp') (54) (339)
}
postclose `h'
preserve
    use "$WORK/did_results.dta", clear
    list, noobs
    export delimited using "$OUT/tables/panel_8k_did.csv", replace
restore

* ---------- 4b. BUS 776 comparison: paired test across the 54 windows ----------
* For each letter firm: change from its year before (quarters -4..-1) to the
* letter quarter (and to the year after, +1..+4), minus the same change for the
* average control firm in the same calendar quarters. t-test across windows.
* Expected (Python check, Nov 6): all filings +1.00 (p = 0.033), year after
* -0.09 (p = 0.60); controls 2.54 -> 2.58. These are the BUS 776 numbers.
foreach y in n_filings n_item_5_02 n_item_8_01 {
    use "$WORK/panel_8k_stacked.dta", clear
    preserve
        keep if treat == 0
        collapse (mean) C = `y' (count) n_ctrl = `y', by(cohort cq rel)
        tempfile cm
        save `cm'
    restore
    keep if treat == 1
    merge 1:1 cohort rel using `cm', keep(match) nogenerate
    generate per = cond(rel < 0, 1, cond(rel == 0, 2, 3))
    collapse (mean) T = `y' C, by(cohort per)
    reshape wide T C, i(cohort) j(per)
    generate d_letter = (T2 - T1) - (C2 - C1)
    generate d_after  = (T3 - T1) - (C3 - C1)
    display _newline(2) "=============== BUS 776 paired test: `y' ==============="
    display "Letter firms: year before, letter quarter, year after"
    summarize T1 T2 T3
    display "Control firms in the same calendar quarters"
    summarize C1 C2 C3
    ttest d_letter == 0
    ttest d_after == 0
}

* ---------- 5. Quarter-by-quarter estimates (anticipation check) ----------
use "$WORK/panel_8k_stacked.dta", clear
areg n_filings i.treat ib1.relc#1.treat, absorb(fe) vce(cluster gvkey)

matrix R = J(9, 4, .)
forvalues k = 1/9 {
    matrix R[`k', 1] = `k' - 5
    if `k' == 1 {
        matrix R[`k', 2] = 0
        matrix R[`k', 3] = 0
        matrix R[`k', 4] = 0
    }
    else {
        matrix R[`k', 2] = _b[`k'.relc#1.treat]
        matrix R[`k', 3] = _b[`k'.relc#1.treat] - invttail(e(df_r), .025) * _se[`k'.relc#1.treat]
        matrix R[`k', 4] = _b[`k'.relc#1.treat] + invttail(e(df_r), .025) * _se[`k'.relc#1.treat]
    }
}
preserve
    clear
    svmat R, names(col)
    rename (c1 c2 c3 c4) (rel b lo hi)
    export delimited using "$OUT/tables/panel_8k_eventstudy.csv", replace
    twoway (rcap lo hi rel, lcolor(navy)) (scatter b rel, mcolor(navy)), ///
        yline(0, lcolor(gs8)) xline(-0.5, lcolor(gs10) lpattern(dash)) ///
        xlabel(-4(1)4) xtitle("Fiscal quarters relative to the first warning letter") ///
        ytitle("Extra 8-K filings vs. never-letter firms") ///
        legend(off) title("8-K filing around FDA warning letters") ///
        note("54 letter firms, 339 never-letter device firms in the same calendar quarters. Quarter -4 = 0 by construction; 95% CIs, firm-clustered.")
    graph export "$OUT/figures/panel_8k_eventstudy.png", replace width(2400)
restore
