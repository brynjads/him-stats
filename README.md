# Ironman 70.3 Race Explorer

Interactive charts of the best or average overall / swim / bike / run times per half-distance (70.3) Ironman race since 2010, for all athletes, men or women: against number of participants, as a ranking, or as a yearly trend.

Live at https://brynjads.github.io/him-stats/. The full-distance version is at https://brynjads.github.io/ironman-stats/.

## Updating the data
`python3 build_data.py` regenerates `data.js` (needs `pandas`). It reads `../HIM_data_from_2010.csv` by default (the CSV lives in the parent `Projects` folder, since it is too large for GitHub); pass another path as an argument to override. Commit the new `data.js`.

## Data cleaning
- The CSV has no header row; the columns are the same as in the full-distance file.
- Full-distance results mixed into the file are dropped.
- An athlete's segment times only count if swim + T1 + bike + T2 + run adds up to their finish time (within 1%), and each time must be within plausible bounds.
- Legs marked as shortened in the results, or whose race median is under 75% of the typical race median, count as modified course.
- Races whose median finish time is under 4h10 or over 9h are excluded.
