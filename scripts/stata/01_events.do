* =============================================================
* Script:  scripts/stata/01_events.do
* Purpose: Read the letter-level event dates and the device universe;
*          save events.dta and universe.dta for later steps.
* Inputs:  $EVENTS (letter_event_dates_column5_2026-11-29.csv), $UNIVERSE
* Outputs: $WORK/events.dta, $WORK/universe.dta
* Day 0:   main = the date FDA posted the letter on fda.gov (changed 2026-11-29;
*          208 of 214 letters; post_upper_bound = 1 for 4 letters dated by the
*          first archived copy). pub = first public date, the earlier of the firm's
*          8-K and FDA's posting (BUS 776 Assignment 2), robustness.
*          ext = also uses the first 10-Q/10-K that discusses the letter.
*          alt = letter issue date. Inspection dates (insp_start, insp_end) are
*          for the anticipation windows.
* =============================================================

* ---- device universe (one row per gvkey) ----
import delimited "$UNIVERSE", clear varnames(1)
keep gvkey letter_firm
label variable letter_firm "Firm ever received a device warning letter (panel flag)"
save "$WORK/universe.dta", replace

* ---- letter events ----
import delimited "$EVENTS", clear varnames(1) stringcols(_all)
destring case_id gvkey letter_seq publicly_traded_in_letter_year ///
         k8_lag_days post_lag_days periodic_lag_days day0_tier post_upper_bound ///
         insp_end_to_post_days closeout_lag_days ///
         k8_searched post_searched periodic_searched, replace

foreach v in letter_date fda_issue_date k8_date post_date periodic_date first_public_date ///
             first_disclosure_date insp_start insp_end closeout_date closeout_posted {
    generate `v'_d = date(`v', "YMD")
    format `v'_d %td
    drop `v'
    rename `v'_d `v'
}

* keep letters sent while the parent was publicly traded
* (all 214 column 5 letters qualify; the line is kept as a safeguard)
keep if publicly_traded_in_letter_year == 1

* flag letters whose parent is in the SIC 3841-3845 device universe
merge m:1 gvkey using "$WORK/universe.dta", keep(master match) keepusing(letter_firm)
generate byte in_universe = (_merge == 3)
drop _merge letter_firm

generate byte has_day0    = !missing(post_date)
generate day0_main        = post_date
generate day0_pub         = first_public_date
generate day0_ext         = first_disclosure_date
generate day0_alt         = letter_date
format day0_main day0_pub day0_ext day0_alt %td
generate byte first_letter = (letter_seq == 1)

label variable day0_main    "Day 0: FDA posting date (main)"
label variable day0_pub     "Day 0 (robustness): first public date, earlier of 8-K and FDA posting"
label variable post_upper_bound "Posting date is the first archived copy (posted on or before)"
label variable insp_start   "Inspection start (from the letter's text)"
label variable insp_end     "Inspection end (FDA Dashboard; Form 483 issued)"
label variable fda_issue_date "Issue date on FDA's own page or list"
label variable day0_ext     "Day 0 incl. tier 2: earliest of 8-K, FDA posting, first 10-Q/10-K"
label variable day0_alt     "Day 0 (robustness): letter issue date"
label variable day0_tier    "1 = 8-K/FDA posting; 2 = 10-Q/10-K only; 0 = none"
label variable first_letter "Firm's first letter in the project letter set"
label variable in_universe  "Parent is in the SIC 3841-3845 device universe"
label variable k8_searched  "Filer was in the 8-K search (script 15)"
label variable post_searched "A saved FDA page can give a posting date"
label variable periodic_searched "Firm is in the 10-Q/10-K file"

save "$WORK/events.dta", replace

* ---- coverage report (goes to the log) ----
display _newline "Letters to publicly traded parents: " _N
count if has_day0
tab post_upper_bound if has_day0
tab day0_source, missing
tab in_universe has_day0
tab day0_tier in_universe
tab first_letter has_day0 if in_universe
