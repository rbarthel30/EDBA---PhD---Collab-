* =============================================================
* Script:  scripts/stata/05_letter_window_tests.do
* Purpose: H1 (the shock). BUS 776 model (a):
*            CAR_L = b0 + b1*Treat + year-quarter FE + e
*          Letter firms' CAR around day 0 vs. never-letter device firms over
*          the same calendar days (pseudo-events). Windows: [-1,+1] (shock)
*          and [-30,-2] (anticipation, BUS 776 Threat 2).
* Inputs:  $WORK/event_grid.dta, $WORK/ctrl_daily.dta
* Outputs: $OUT/tables/h1_letter_window_<window>.csv (estimates in the log)
* Not yet: firm controls (size, market-to-book, leverage, volatility,
*          pre-event return) and letter severity; added once Compustat
*          and the severity coding are ready.
* =============================================================

foreach w in "m1p1" "m30m2" {
    if "`w'" == "m1p1"  local lo = -1
    if "`w'" == "m1p1"  local hi =  1
    if "`w'" == "m30m2" local lo = -30
    if "`w'" == "m30m2" local hi = -2
    local ndays = `hi' - `lo' + 1

    * ---- letter firms ----
    use "$WORK/event_grid.dta", clear
    keep if inrange(rel, `lo', `hi')
    collapse (sum) car = ar (count) ndays = ar, by(case_id gvkey day0 yq first_letter)
    generate byte treat = 1
    tempfile t
    save `t'

    * ---- never-letter firms on the same calendar days ----
    use "$WORK/event_grid.dta", clear
    keep if inrange(rel, `lo', `hi')
    keep case_id day0 yq first_letter tday
    joinby tday using "$WORK/ctrl_daily.dta"
    collapse (sum) car = ar (count) ndays = ar, by(case_id gvkey day0 yq first_letter)
    generate byte treat = 0

    append using `t'
    keep if ndays == `ndays'          // complete windows only
    label variable car "CAR[`lo',`hi'], market-adjusted"

    display _newline(2) "==================== Window [`lo',`hi'] ===================="
    display "Mean CAR, letter firms vs. never-letter firms (same dates):"
    tabstat car, by(treat) statistics(n mean median sd) format(%9.4f)
    ttest car, by(treat)

    display _newline "BUS 776 model (a): all letters, year-quarter FE, firm-clustered SEs"
    regress car i.treat i.yq, vce(cluster gvkey)

    display _newline "Same, first letter per firm only"
    regress car i.treat i.yq if first_letter == 1, vce(cluster gvkey)

    display _newline "Number of letter firms (clusters that identify Treat):"
    preserve
        keep if treat == 1
        egen tagf = tag(gvkey)
        count if tagf
    restore

    preserve
        collapse (count) n = car (mean) mean_car = car (median) median_car = car, by(treat)
        export delimited using "$OUT/tables/h1_letter_window_`w'.csv", replace
    restore
}
