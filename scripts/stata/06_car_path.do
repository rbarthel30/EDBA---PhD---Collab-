* =============================================================
* Script:  scripts/stata/06_car_path.do
* Purpose: Dr. Bochkay's request: show how CAR evolves over time (H3).
*          Average cumulative return of letter firms minus never-letter
*          device firms on the same calendar days, from day -30 to +250
*          around the letter's first public date, with a 95% band.
* Inputs:  $WORK/event_grid.dta
* Outputs: $OUT/figures/car_path_letters.png
*          $OUT/tables/car_path_letters.csv
* Next:    split by communication at the first post-letter call (high vs.
*          low remedial specificity; silent firms) once transcripts are coded.
* =============================================================

use "$WORK/event_grid.dta", clear
keep if n_obs >= 200          // events with returns on most days of the window

collapse (mean) mean_diff = car_diff (sd) sd_diff = car_diff (count) n = car_diff ///
         (mean) mean_mkt = car_mkt, by(rel)
generate se = sd_diff / sqrt(n)
generate lo = mean_diff - 1.96 * se
generate hi = mean_diff + 1.96 * se
foreach v in mean_diff lo hi mean_mkt {
    replace `v' = 100 * `v'
}
export delimited using "$OUT/tables/car_path_letters.csv", replace

twoway (rarea lo hi rel, color(gs13)) ///
       (line mean_diff rel, lcolor(navy) lwidth(medthick)) ///
       (line mean_mkt rel, lcolor(maroon) lpattern(dash)), ///
       xline(0, lcolor(black) lpattern(shortdash)) yline(0, lcolor(gs8)) ///
       xtitle("Trading days relative to the letter's first public date") ///
       ytitle("Cumulative return (%)") ///
       legend(order(2 "Letter firms minus never-letter device firms" ///
                    3 "Letter firms, market-adjusted" 1 "95% band") rows(3) position(6)) ///
       title("Cumulative abnormal returns around FDA warning letters") ///
       note("Cumulated from day -30. Never-letter firms: SIC 3841-3845 device firms on the same calendar days.")
graph export "$OUT/figures/car_path_letters.png", replace width(2400)
