* =============================================================
* Script:  scripts/stata/04_event_grid.do
* Purpose: One row per letter event x relative trading day (-30 ... +250),
*          with the letter firm's market-adjusted return and the mean return
*          of never-letter device firms on the same calendar day.
* Inputs:  $WORK/events.dta, $WORK/cal_next.dta, $WORK/mkt.dta,
*          $WORK/crsp_daily.dta, $WORK/ctrl_mean.dta
* Outputs: $WORK/event_grid.dta
* Sample:  letters to firms in the SIC 3841-3845 universe with a first public
*          date (has_day0). Switch the local below to "ext" (adds tier-2
*          10-Q/10-K dates) or "alt" (letter issue date, all letters).
* =============================================================

local day0version "main"     // "main" = FDA posting date; "pub" = earlier of 8-K and FDA posting; "ext" = adds 10-Q/10-K; "alt" = letter issue date

use "$WORK/events.dta", clear
keep if in_universe == 1
generate day0 = day0_`day0version'
keep if !missing(day0)
format day0 %td

* first trading day on or after day 0 (an 8-K filed after the close is
* priced the next day; the [-1,+1] window covers both cases)
merge m:1 day0 using "$WORK/cal_next.dta", keep(match) nogenerate

keep case_id gvkey day0 tday0 letter_date first_letter letter_seq day0_source day0_tier
expand 281
bysort case_id: generate rel = _n - 31          // -30 ... +250
generate long tday = tday0 + rel

merge m:1 tday using "$WORK/mkt.dta", keep(match) keepusing(date) nogenerate
merge m:1 gvkey date using "$WORK/crsp_daily.dta", keep(master match) keepusing(ret ar) nogenerate
merge m:1 tday using "$WORK/ctrl_mean.dta", keep(master match) nogenerate

generate dar = ar - ar_ctrl
label variable rel "Trading days relative to day 0"
label variable dar "Letter firm minus mean never-letter firm (market-adjusted)"

* cumulative paths from day -30 (missing days add zero; see n_obs check)
sort case_id rel
by case_id: generate car_mkt  = sum(ar)
by case_id: generate car_diff = sum(dar)
by case_id: egen n_obs = count(ar)

generate yq = qofd(day0)
format yq %tq
label variable yq "Calendar year-quarter of day 0"

save "$WORK/event_grid.dta", replace

display _newline "Events in the grid: "
egen tag = tag(case_id)
count if tag
summarize n_obs if tag, detail
drop tag
