# Ironman 70.3 Race Explorer

Interactive charts of overall / swim / bike / run times per half-distance (70.3) Ironman race since 2010 (best, average, top 5% or 10% average, or the time needed to make the top 5% or 10%), for all athletes, men, women or any age group, of any nationality, and for races in any continent or country: against number of participants, as a ranking, or as a yearly trend.

Live at https://brynjads.github.io/him-stats/. The full-distance version is at https://brynjads.github.io/ironman-stats/.

## Updating the data
`python3 build_data.py` regenerates `data.js` (race list), `data/<group>.js` (one file per group: All, Men, Women and each age group) and `data/nat/<country>.js` (every group again, counting only athletes of that nationality); the page loads each file the first time it is needed; it needs `pandas`. It reads `../HIM_data_from_2010.csv` by default (the CSV lives in the parent `Projects` folder, since it is too large for GitHub); pass another path as an argument to override. Commit the new `data.js` and the `data/` folder.

## Data cleaning
- The CSV has no header row; the columns are the same as in the full-distance file.
- Full-distance results mixed into the file are dropped.
- An athlete's segment times only count if swim + T1 + bike + T2 + run adds up to their finish time (within 1%), and each time must be within plausible bounds.
- Legs marked as shortened in the results, or whose race median is under 75% of the typical race median, count as modified course.
- Races whose median finish time is under 4h10 or over 9h are excluded.
- Top 5% / 10% averages and "time to make top 5% / 10%" (the slowest time still inside the top 5% / 10%, i.e. the 5th / 10th percentile of times) are of each group's counted athletes in that race (rounded up, so at least one athlete). Averages, top-% values and cutoffs need at least 20 athletes (10 for an age group) and half of the group's finishers.
- Age groups come from the division column: pros, the 5-year bands, and 80+ (80-84, 85-89 and so on merged). Catch-all divisions such as M70+, plus para and relay entries, are left out of the age groups.
- Race location (where the race is held) comes from `race_locations.csv`: each row maps a race series, or a single race_id for championships that move venue, to a country; the build script assigns continents. Central America and the Caribbean count as North America. Add a row there when a new series appears (the build prints `no location for ...`).
- Nationality comes from the athlete's country in the results. Spelling variants (e.g. "Argentinia", "UNITED STATES", "Deutschland") are merged in `NAT_ALIAS` in `build_data.py`; ambiguous short codes and "Unknown" are dropped, and only countries with at least 100 results are offered. Within a nationality the same minimums apply, so top-% values for small nations appear only at races where enough of them finished.
- "All years together" (Years menu) is computed in the page from the per-edition numbers: best is the fastest edition, the average is weighted by athletes counted (the exact average over all those athletes), and top-% values and times to make the top 5% / 10% are the editions' values averaged by athletes counted (the typical edition, not an all-time percentile).
- Races renamed over the years are merged into one series under the latest name, via `race_series.csv` (old name, or a single race_id, -> series). The "Race name contains" search matches both the edition's name and its series.
- Duplicate races (the same results stored twice under different ids, sometimes under an old name or a second year) are dropped by the build: identical finish times, or the same year with the same men's and women's winning times and finisher counts within 2%. The earliest year is kept, then the copy with a date. The build prints each one it drops.
