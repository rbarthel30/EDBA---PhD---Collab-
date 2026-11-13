* =============================================================
* Script:  scripts/stata/07_irhythm_case.do
* Purpose: Worked example for the Introduction and appendix (chair and
*          Dr. Minutti-Meza requests): iRhythm Technologies, gvkey 28367.
*          Cumulative return path from 60 trading days before to 400 after
*          the first public date (8-K, May 30, 2023), market-adjusted and
*          relative to never-letter device firms, with disclosure dates marked.
* Inputs:  $WORK/cal_next.dta, $WORK/mkt.dta, $WORK/crsp_daily.dta,
*          $WORK/ctrl_mean.dta
* Outputs: $OUT/figures/irhythm_car_path.png, $OUT/tables/irhythm_windows.csv
* Dates (sources in the worked-example briefing):
*   May 4, 2023   Q1 call; DOJ subpoena disclosed
*   May 30, 2023  8-K Item 8.01 (day 0)
*   Jun 6, 2023   FDA posts the letter
*   Aug 3, 2023   Q2 2023 call (first call after the letter; after the close)
*   Aug 1, 2024   Q2 2024 call; new 483 observations, CFO departure
*   Oct 21, 2024  First 510(k) clearance
* =============================================================

local g = 28367

* trading-day index of each marked date
local marks ""
foreach d in "04may2023" "30may2023" "06jun2023" "03aug2023" "01aug2024" "21oct2024" {
    use "$WORK/cal_next.dta", clear
    quietly summarize tday0 if day0 == td(`d')
    local t_`d' = r(mean)
}
local t0 = `t_30may2023'

use "$WORK/crsp_daily.dta", clear
keep if gvkey == `g'
merge 1:1 tday using "$WORK/ctrl_mean.dta", keep(master match) nogenerate
generate rel = tday - `t0'
keep if inrange(rel, -60, 400)
sort rel
generate dar = ar - ar_ctrl
generate car_mkt  = 100 * sum(ar)
generate car_diff = 100 * sum(dar)

* three-day windows around each disclosure (market-adjusted and vs. controls)
preserve
    clear
    set obs 6
    generate str10 event = ""
    generate rel0 = .
    local i = 0
    foreach d in "04may2023" "30may2023" "06jun2023" "03aug2023" "01aug2024" "21oct2024" {
        local ++i
        replace event = "`d'" in `i'
        replace rel0 = `t_`d'' - `t0' in `i'
    }
    tempfile ev
    save `ev'
restore
preserve
    cross using `ev'
    keep if inrange(rel, rel0 - 1, rel0 + 1)
    collapse (sum) car3_mkt = ar car3_diff = dar (count) ndays = ar, by(event rel0)
    replace car3_mkt  = 100 * car3_mkt
    replace car3_diff = 100 * car3_diff
    list, noobs
    export delimited using "$OUT/tables/irhythm_windows.csv", replace
restore

local xl ""
foreach d in "04may2023" "06jun2023" "03aug2023" "01aug2024" "21oct2024" {
    local r = `t_`d'' - `t0'
    local xl "`xl' `r'"
}

twoway (line car_diff rel, lcolor(navy) lwidth(medthick)) ///
       (line car_mkt rel, lcolor(maroon) lpattern(dash)), ///
       xline(0, lcolor(black)) xline(`xl', lcolor(gs10) lpattern(shortdash)) ///
       yline(0, lcolor(gs8)) ///
       xtitle("Trading days relative to the 8-K (May 30, 2023)") ///
       ytitle("Cumulative return (%)") ///
       legend(order(1 "iRhythm minus never-letter device firms" 2 "iRhythm, market-adjusted") ///
              rows(2) position(6)) ///
       title("iRhythm Technologies around its FDA warning letter") ///
       note("Dashed lines: Q1 2023 call (DOJ subpoena), FDA posting, Q2 2023 call, Q2 2024 call (new 483s), first 510(k) clearance.")
graph export "$OUT/figures/irhythm_car_path.png", replace width(2400)
