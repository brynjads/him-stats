"""Aggregate the per-athlete Ironman 70.3 (half-distance) CSV into one record per race -> data.js"""
import pandas as pd, json, sys
src = sys.argv[1] if len(sys.argv) > 1 else "../HIM_data_from_2010.csv"
# the half-distance CSV has no header row; it uses the same columns as the full-distance file
COLS = ("distance,competition,year,race_date,race_id,series_id,region,race_name,exception,aid,bi,n,c,g,di,kd,rid,rty,"
        "st,sr,sdr,sgr,odr,t1t,t1r,t1dr,t1gr,t2t,t2r,t2dr,t2gr,fs,aq,bt,br,bdr,bgr,rt,rr,rdr,rgr,ot,or,ogr,kdr").split(",")
d = pd.read_csv(src, header=None, names=COLS, low_memory=False)
d = d[d.distance == "HIM"]  # a few full-distance results are mixed into the file
d["exception"] = d.exception.fillna("None")
# plausible bounds (seconds) for 1.9 km swim / 90 km bike / 21.1 km run, to drop timing glitches
B = {"s": (1140, 5400), "b": (6300, 20000), "r": (3600, 20000), "o": (11000, 43200)}
col = {"s": "st", "b": "bt", "r": "rt", "o": "ot"}
MIN_AVG_N = 20  # fewest athletes a race average may be based on
d = d[d.fs != "DQ"]
# an athlete's segment times only count if swim+T1+bike+T2+run adds up to the finish time (within 1%)
tot = d.st + d.t1t.fillna(0) + d.bt + d.t2t.fillna(0) + d.rt
d["ok"] = ((tot - d.ot).abs() / d.ot < 0.01) & (d.fs == "FIN")
# Some shortened legs are not marked in the source data. If a race's median swim, bike or run time
# (of valid finishers) is under 75% of the typical race median, treat that leg as modified.
seg_med = d[d.ok].groupby("race_id")[["st", "bt", "rt"]].median()
short = seg_med < 0.75 * seg_med.median()
LEG = {"st": "Swim", "bt": "Bike", "rt": "Run"}
def exception(rid, given):
    legs = {given} if given in LEG.values() else set()
    if given == "All": return "All"
    if rid in short.index: legs |= {LEG[c] for c in LEG if short.loc[rid, c]}
    return "None" if not legs else legs.pop() if len(legs) == 1 else "All"
out = []
for rid, g in d.groupby("race_id"):
    fin = g[g.fs == "FIN"]
    med = fin.ot.median()
    rec = dict(id=int(rid), name=g.race_name.iloc[0], comp=g.competition.iloc[0],
               year=int(g.year.iloc[0]), date=g.race_date.dropna().iloc[0] if g.race_date.notna().any() else None,
               exc=exception(rid, g.exception.iloc[0]), reg=len(g), start=int((g.fs != "DNS").sum()), fin=len(fin),
               bad=int(not (15000 <= med <= 32400)))  # median finish outside 4h10-9h => not a genuine half-distance result set
    rec["avg"] = {}
    for key, sub in (("A", g), ("M", g[g.g == "Male"]), ("F", g[g.g == "Female"])):
        vals, avgs = [], []
        for m in "sbro":
            lo, hi = B[m]
            s = fin if m == "o" else sub[sub.ok]
            s = s[(s[col[m]] >= lo) & (s[col[m]] <= hi)]
            if m == "o": s = s[s.index.isin(sub.index)]
            if len(s):
                r = s.loc[s[col[m]].idxmin()]
                vals.append([int(r[col[m]]), str(r.n)])
                # mean time of the same athletes, plus how many were counted (for weighted yearly means)
                # only trust it if enough athletes are counted: >= 20 and >= half of this group's finishers
                nfin = int((sub.fs == "FIN").sum())
                ok_n = len(s) >= max(MIN_AVG_N, 0.5 * nfin)
                avgs.append([int(round(s[col[m]].mean())), int(len(s))] if ok_n else None)
            else:
                vals.append(None); avgs.append(None)
        rec[key] = vals          # best: [seconds, athlete] per swim/bike/run/overall
        rec["avg"][key] = avgs   # mean: [seconds, athletes counted] per swim/bike/run/overall
    out.append(rec)
out.sort(key=lambda r: (r["date"] or str(r["year"]), r["name"]))
open("data.js", "w").write("window.RACES=" + json.dumps(out, separators=(",", ":"), ensure_ascii=False) + ";")
print(len(out), "races;", sum(r["bad"] for r in out), "flagged")
