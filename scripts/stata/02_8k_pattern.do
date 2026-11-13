* =============================================================
* Script:  scripts/stata/02_8k_pattern.do
* Purpose: Dr. Bochkay's October request: do firms file an 8-K when they
*          receive a warning letter, how long after the letter, and under
*          which Item (7.01 Reg FD vs. 8.01 Other Events)?
* Inputs:  $WORK/events.dta
* Outputs: $OUT/tables/8k_pattern_by_year.csv, $OUT/tables/8k_pattern_summary.csv
* Note:    "Has 8-K" = an 8-K that mentions a warning letter, filed between
*          7 days before and 90 days after the letter (script 24). It depends
*          on the 8-K classification in script 15, so treat it as a lower bound.
* =============================================================

use "$WORK/events.dta", clear

generate byte has_8k  = !missing(k8_date)
generate byte item701 = strpos(k8_items, "7.01") > 0 if has_8k
generate byte item801 = strpos(k8_items, "8.01") > 0 if has_8k
generate byte item202 = strpos(k8_items, "2.02") > 0 if has_8k
generate letter_year  = year(letter_date)

label variable has_8k  "Firm filed an 8-K mentioning the letter (-7 to +90 days)"
label variable item701 "8-K filed under Item 7.01"
label variable item801 "8-K filed under Item 8.01"
label variable item202 "8-K filed under Item 2.02 (with earnings)"

display _newline "=== Share of letters with an 8-K ==="
tab has_8k
tab has_8k if in_universe

display _newline "=== Items used, among letters with an 8-K ==="
tab item701 item801 if has_8k
tab item202 if has_8k

display _newline "=== Days from letter to 8-K ==="
summarize k8_lag_days if has_8k, detail

display _newline "=== Which came first: 8-K or FDA posting? ==="
tab day0_source if has_day0

preserve
    collapse (count) letters = case_id (sum) with_8k = has_8k ///
             (sum) item701 item801 item202 (median) median_lag_days = k8_lag_days, ///
             by(letter_year)
    export delimited using "$OUT/tables/8k_pattern_by_year.csv", replace
restore

preserve
    collapse (count) letters = case_id (mean) share_with_8k = has_8k ///
             (mean) share_701 = item701 (mean) share_801 = item801 ///
             (median) median_lag_days = k8_lag_days
    export delimited using "$OUT/tables/8k_pattern_summary.csv", replace
restore
