"""Aggregate the per-athlete Ironman 70.3 (half-distance) CSV into per-race statistics -> data.js (race list) + data/<group>.js (one file per group)"""
import pandas as pd, numpy as np, json, sys, os, re, math, csv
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


# where each race is held: race_locations.csv maps a series (or a single race_id, for championships that move) to its country
CONT = {"Africa": ["Egypt", "Morocco", "Rwanda", "South Africa"],
        "Asia": ["Bahrain", "China", "India", "Indonesia", "Israel", "Japan", "Kazakhstan", "Malaysia", "Oman", "Philippines", "Singapore",
                 "South Korea", "Sri Lanka", "Taiwan", "Thailand", "United Arab Emirates", "Vietnam"],
        "Europe": ["Andorra", "Austria", "Belgium", "Croatia", "Czechia", "Denmark", "Estonia", "Finland", "France", "Germany", "Greece",
                   "Hungary", "Ireland", "Italy", "Luxembourg", "Netherlands", "Norway", "Poland", "Portugal", "Russia", "Serbia", "Slovenia",
                   "Spain", "Sweden", "Switzerland", "Turkey", "United Kingdom"],
        "North America": ["Canada", "Costa Rica", "Dominican Republic", "El Salvador", "Mexico", "Panama", "Puerto Rico", "United States",
                          "US Virgin Islands"],  # incl. Central America and the Caribbean
        "Oceania": ["Australia", "New Zealand", "Northern Mariana Islands"],
        "South America": ["Argentina", "Brazil", "Chile", "Colombia", "Ecuador", "Paraguay", "Peru", "Uruguay"]}
CONT = {c: k for k, v in CONT.items() for c in v}
LOC = {}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "race_locations.csv")) as f:
    for key, country, cont in list(csv.reader(f))[1:]:
        LOC[int(key) if key.isdigit() else key] = (country or None, CONT[country] if country else cont or None)
def location(rid, comp):
    loc = LOC.get(int(rid)) or LOC.get(str(comp).strip())
    if loc is None or loc == (None, None): print("no location for", comp, rid)
    return loc or (None, None)


def age_group(di):
    """Normalise division labels to M/F + PRO, 18-24 ... 75-79, 80+; anything else (relay, para, ...) -> None"""
    m = re.fullmatch(r"([MF])(PRO|(\d\d)(?:-(\d\d)|\+))", str(di).strip())
    if not m: return None
    if m.group(2) == "PRO": return m.group(1) + "PRO"
    lo = int(m.group(3))
    if lo >= 80: return m.group(1) + "80+"
    return m.group(1) + m.group(2) if m.group(4) and int(m.group(4)) - lo <= 6 else None  # drop catch-alls like M70+ or M70-99


d["ag"] = d.di.map(age_group)
AGS = sorted(d.ag.dropna().unique(), key=lambda a: (a[0] == "M", a[1:] != "PRO", a[1:]))
GROUPS = [("A", "All athletes", None), ("M", "Men", "Male"), ("F", "Women", "Female")] + [(a, a, a) for a in AGS]


def stats(times, nfin, who, min_n):
    """[best, athlete, n, average, top5% average, top10% average, 5% cutoff, 10% cutoff]; the aggregate
    values are null unless at least min_n athletes are counted and they make up half of the group's finishers"""
    t = np.sort(times)
    best = [int(t[0]), who, int(len(t))]
    if len(t) < max(min_n, 0.5 * nfin): return best + [None] * 5
    k5, k10 = math.ceil(0.05 * len(t)), math.ceil(0.10 * len(t))
    return best + [int(round(x)) for x in (t.mean(), t[:k5].mean(), t[:k10].mean(), t[k5 - 1], t[k10 - 1])]


meta, per = [], {k: {} for k, _, _ in GROUPS}
for rid, g in d.groupby("race_id"):
    fin = g[g.fs == "FIN"]
    med = fin.ot.median()
    ctry, cont = location(rid, g.competition.iloc[0])
    meta.append(dict(id=int(rid), name=g.race_name.iloc[0], comp=g.competition.iloc[0], ctry=ctry, cont=cont,
                     year=int(g.year.iloc[0]), date=g.race_date.dropna().iloc[0] if g.race_date.notna().any() else None,
                     exc=exception(rid, g.exception.iloc[0]), reg=len(g), start=int((g.fs != "DNS").sum()), fin=len(fin),
                     bad=int(not (15000 <= med <= 32400))))  # median finish outside 4h10-9h => not a genuine half-distance result set
    for key, _, sel in GROUPS:
        sub = g if sel is None else g[g.g == sel] if key in ("M", "F") else g[g.ag == sel]
        if not len(sub): continue
        nfin = int((sub.fs == "FIN").sum())
        min_n = 20 if key in ("A", "M", "F") else 10  # age groups are small, so allow fewer athletes
        segs = []
        for m in "sbro":
            lo, hi = B[m]
            s = (fin if m == "o" else sub[sub.ok])
            s = s[(s[col[m]] >= lo) & (s[col[m]] <= hi) & s.index.isin(sub.index)]
            segs.append(stats(s[col[m]].to_numpy(), nfin, str(s.loc[s[col[m]].idxmin()].n), min_n) if len(s) else None)
        if any(segs): per[key][int(rid)] = segs  # swim, bike, run, overall

meta.sort(key=lambda r: (r["date"] or str(r["year"]), r["name"]))
groups = [dict(key=k, label=l, file=k.replace("+", "plus")) for k, l, _ in GROUPS]
open("data.js", "w").write("window.RACES=" + json.dumps(meta, separators=(",", ":"), ensure_ascii=False) +
                           ";\nwindow.GROUPS=" + json.dumps(groups, separators=(",", ":")) + ";\nwindow.G={};")
os.makedirs("data", exist_ok=True)
for f in os.listdir("data"):
    if f.endswith(".js"): os.remove(os.path.join("data", f))
for gr in groups:
    open(f"data/{gr['file']}.js", "w").write(f"window.G[{json.dumps(gr['key'])}]=" +
                                             json.dumps(per[gr["key"]], separators=(",", ":"), ensure_ascii=False) + ";")
print(len(meta), "races;", sum(r["bad"] for r in meta), "flagged;", len(groups), "groups")
