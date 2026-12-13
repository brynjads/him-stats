# Ironman 70.3 Race Explorer

Interactive charts of overall / swim / bike / run times per half-distance (70.3) Ironman race since 2010 (best, average, top 5% or 10% average, or the top 5% or 10% cutoff, i.e. the time needed to make it), for all athletes, men, women or any age group: against number of participants, as a ranking, or as a yearly trend.

Live at https://brynjads.github.io/him-stats/. The full-distance version is at https://brynjads.github.io/ironman-stats/.

## Updating the data
`python3 build_data.py` regenerates `data.js` (race list) and `data/<group>.js` (one file per group: All, Men, Women and each age group, loaded by the page when picked); it needs `pandas`. It reads `../HIM_data_from_2010.csv` by default (the CSV lives in the parent `Projects` folder, since it is too large for GitHub); pass another path as an argument to override. Commit the new `data.js` and the `data/` folder.

## Data cleaning
- The CSV has no header row; the columns are the same as in the full-distance file.
- Full-distance results mixed into the file are dropped.
- An athlete's segment times only count if swim + T1 + bike + T2 + run adds up to their finish time (within 1%), and each time must be within plausible bounds.
- Legs marked as shortened in the results, or whose race median is under 75% of the typical race median, count as modified course.
- Races whose median finish time is under 4h10 or over 9h are excluded.
- Top 5% / 10% averages and cutoffs are of each group's counted athletes in that race (rounded up, so at least one athlete). Averages, top-% values and cutoffs need at least 20 athletes (10 for an age group) and half of the group's finishers.
- Age groups come from the division column: pros, the 5-year bands, and 80+ (80-84, 85-89 and so on merged). Catch-all divisions such as M70+, plus para and relay entries, are left out of the age groups.
