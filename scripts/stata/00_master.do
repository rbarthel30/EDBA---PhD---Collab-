* =============================================================
* Script:  scripts/stata/00_master.do
* Author:  Armando Cuello (drafted with Claude, Nov 6, 2026)
* Purpose: Run the warning-letter event study in order.
*          Steps 01-02 and 10 run now (project data only).
*          Steps 03-07 need the WRDS extracts described in
*          scripts/stata/README.md, saved in data/raw/wrds/.
* Log:     output/logs/stata_master.log
* =============================================================
version 16
clear all
set more off

* >>> Set this once to the EDBA Collab folder on your computer <<<
global ROOT "~/Documents/DBA/EDBA Collab"

global PROC "$ROOT/data/processed"
global RAW  "$ROOT/data/raw"
global WORK "$ROOT/data/processed/stata"
global OUT  "$ROOT/output"
global DO   "$ROOT/scripts/stata"

* Event-date file built by scripts/24_build_letter_event_dates.py
* Rebuilt 2026-11-29: day 0 = FDA posting date (script 28) for 208 of 214 letters
global EVENTS "$PROC/letter_event_dates_column5_2026-11-29.csv"
* Device universe (SIC 3841-3845, FY2008-2025) from the firm-quarter 8-K panel
global UNIVERSE "$PROC/device_universe_gvkeys_2026-11-06.csv"

capture mkdir "$WORK"
capture mkdir "$OUT/logs"
capture mkdir "$OUT/tables"
capture mkdir "$OUT/figures"

capture log close
log using "$OUT/logs/stata_master.log", replace text

do "$DO/01_events.do"
do "$DO/02_8k_pattern.do"
do "$DO/10_panel_8k.do"

capture confirm file "$RAW/wrds/crsp_dsf.csv"
if _rc == 0 {
    do "$DO/03_crsp_import.do"
    do "$DO/04_event_grid.do"
    do "$DO/05_letter_window_tests.do"
    do "$DO/06_car_path.do"
    do "$DO/07_irhythm_case.do"
}
else {
    display as error "WRDS extracts not found in $RAW/wrds/ -- steps 03-07 skipped."
}

log close
