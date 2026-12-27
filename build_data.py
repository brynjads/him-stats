"""Aggregate the per-athlete Ironman 70.3 (half-distance) CSV into per-race statistics -> data.js (race list) + data/<group>.js (one file per group)
+ data/nat/<country>.js (the same per group, counting only athletes of one nationality)"""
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


# Some races appear twice under different ids (often under an older name, or filed under a second year).
# Duplicates: identical finish times, or the same year with the same men's and women's winning times and
# finisher counts within 2%. Keep the earliest year, then a copy with a date, then the bigger and newer record.
fin_ = d[(d.fs == "FIN") & (d.ot >= B["o"][0]) & (d.ot <= B["o"][1])]
gr_ = d.groupby("race_id")
info = pd.DataFrame({"year": gr_.year.first(), "dated": gr_.race_date.apply(lambda s: s.notna().any()), "reg": gr_.size(),
                     "name": gr_.race_name.first(), "fin": fin_.groupby("race_id").size(),
                     "sig": fin_.groupby("race_id").ot.apply(lambda s: hash(tuple(np.sort(s.to_numpy()))))})
best_ = fin_.groupby(["race_id", "g"]).ot.min().unstack()
info["bm"], info["bf"] = best_.get("Male"), best_.get("Female")
info = info.sort_index(ascending=False).sort_values(["year", "dated", "reg"], ascending=[True, False, False], kind="stable")
drop = {}
for rid, r in info.iterrows():
    if rid in drop or pd.isna(r.fin): continue
    same = info[(info.index != rid) & ~info.index.isin(list(drop)) & ((info.sig == r.sig) | ((info.year == r.year) & (info.bm == r.bm) &
                (info.bf == r.bf) & ((info.fin - r.fin).abs() <= 0.02 * np.maximum(info.fin, r.fin))))]
    for other in same.index:
        if other not in drop: drop[other] = rid
for other, kept in drop.items():
    print(f"duplicate dropped: {info.name[other]} (id {other}) = {info.name[kept]} (id {kept})")
d = d[~d.race_id.isin(list(drop))]

# race series: renamed races are merged under one name (race_series.csv maps an old name, or one race_id, to the series)
SER = {}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "race_series.csv")) as f:
    for key, series in list(csv.reader(f))[1:]:
        SER[int(key) if key.isdigit() else key] = series
d["comp0"] = d.competition.astype(str).str.strip()
d["series"] = d.race_id.map(SER).fillna(d.comp0.map(SER)).fillna(d.comp0)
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
def location(rid, series, comp):
    loc = LOC.get(int(rid)) or LOC.get(series) or LOC.get(str(comp).strip())
    if loc is None or loc == (None, None): print("no location for", series, rid)
    return loc or (None, None)


def age_group(di):
    """Normalise division labels to M/F + PRO, 18-24 ... 75-79, 80+; anything else (relay, para, ...) -> None"""
    m = re.fullmatch(r"([MF])(PRO|(\d\d)(?:-(\d\d)|\+))", str(di).strip())
    if not m: return None
    if m.group(2) == "PRO": return m.group(1) + "PRO"
    lo = int(m.group(3))
    if lo >= 80: return m.group(1) + "80+"
    return m.group(1) + m.group(2) if m.group(4) and int(m.group(4)) - lo <= 6 else None  # drop catch-alls like M70+ or M70-99


# athlete nationality: merge spelling variants; only countries with enough results get a filter option
NAT_ALIAS = {"Argentinia": "Argentina", "Korea": "South Korea", "KOREA": "South Korea", "Republic of Korea": "South Korea",
             "UNITED STATE": "United States", "UNITED STATES": "United States", "US": "United States", "USA": "United States",
             "USA (United States)": "United States", "Vereinigte Staaten": "United States", "Estados Unidos": "United States",
             "Russian Federation": "Russia", "RUSSIAN": "Russia", "Russian": "Russia", "RUS (Russia)": "Russia",
             "Czech Republic": "Czechia", "Tschechische Republik": "Czechia", "Taiwan, Province of China": "Taiwan",
             "Schweiz": "Switzerland", "Deutschland": "Germany", "German": "Germany", "GER (Germany)": "Germany",
             "The Netherlands": "Netherlands", "Nederland": "Netherlands", "NEDERLAND": "Netherlands", "Niederlande": "Netherlands",
             "Swaziland": "Eswatini", "Reunion": "Réunion", "RÃ©union": "Réunion", "Curacao": "Curaçao", "CuraÃ§ao": "Curaçao",
             "Gaudeloupe": "Guadeloupe", "GUADELOUPE": "Guadeloupe", "Virgin Islands": "US Virgin Islands",
             "Virgin Islands, U.S.": "US Virgin Islands", "United States Virgin Islands": "US Virgin Islands",
             "Virgin Islands, British": "British Virgin Islands", "Viet Nam": "Vietnam", "Macedonia": "North Macedonia",
             "Republic of North Macedonia": "North Macedonia", "Cote D'Ivoire": "Côte d'Ivoire", "CÃ´te d'Ivoire": "Côte d'Ivoire",
             "Syrian Arab Republic": "Syria", "Palestinian Territory": "Palestine", "Palestinian Territory, Occupied": "Palestine",
             "Holy See (Vatican City State)": "Holy See", "Cape Verde": "Cabo Verde", "Brunei Darussalam": "Brunei",
             "Macao": "Macau", "Hongkong": "Hong Kong", "Isle Of Man": "Isle of Man", "Tanzania, United Republic of": "Tanzania",
             "Lao People's Democratic Republic": "Laos", "Libyan Arab Jamahiriya": "Libya", "INDIA": "India", "IRAN": "Iran",
             "Saint Barthlemy": "Saint Barthélemy", "Saint BarthÃ©lemy": "Saint Barthélemy", "Ã…land Islands": "Åland Islands"}
NAT_JUNK = {"", "Unknown", "-Redacted-", "---", "Antarctica", "United States Minor Outlying Islands"}
MIN_NAT = 100  # fewest results (in this file) for a nationality to be offered
def nationality(c):
    c = str(c).strip()
    c = NAT_ALIAS.get(c, c)
    return None if c in NAT_JUNK or len(c) <= 3 else c  # short codes like "ES" or "D" are ambiguous


d["ag"] = d.di.map(age_group)
d["nat"] = d.c.map(nationality)
cnt = d.nat.value_counts()
d.loc[~d.nat.isin(cnt[cnt >= MIN_NAT].index), "nat"] = None
AGS = sorted(d.ag.dropna().unique(), key=lambda a: (a[0] == "M", a[1:] != "PRO", a[1:]))
GROUPS = [("A", "All athletes"), ("M", "Men"), ("F", "Women")] + [(a, a) for a in AGS]


def expand(df):
    """one row per athlete and group they count in: All, Men/Women, and their age group"""
    df = df[["race_id", "n", "g", "ag", "nat", "fs", "ok", "st", "bt", "rt", "ot"]].assign(pos=np.arange(len(df)))
    mf = df[df.g.isin(["Male", "Female"])]
    return pd.concat([df.assign(grp="A"), mf.assign(grp=mf.g.map({"Male": "M", "Female": "F"})), df[df.ag.notna()].assign(grp=df.ag)])


def compute(e, keys):
    """Per group of `keys` (e.g. race + athlete group) and per segment (swim, bike, run, overall):
    [best, athlete, athletes counted, average, top5% average, top10% average, time to make top 5%, time to make top 10%].
    The aggregate values are null unless at least 20 athletes (10 in an age group) are counted and they make up
    half of the group's finishers."""
    nfin = e[e.fs == "FIN"].groupby(keys).size()
    res = {}
    for i, m in enumerate("sbro"):
        lo, hi = B[m]
        c = col[m]
        v = e[(e.fs == "FIN" if m == "o" else e.ok) & (e[c] >= lo) & (e[c] <= hi)]
        v = v.sort_values(keys + [c, "pos"], kind="stable")  # ties keep file order, so "best" is the first listed
        t = v[c].to_numpy(dtype=float)
        gb = v.groupby(keys, sort=False)
        starts = np.flatnonzero(gb.cumcount().to_numpy() == 0)
        n = np.diff(np.append(starts, len(v)))
        cs = np.cumsum(t)
        before = np.where(starts > 0, cs[starts - 1], 0)
        k5, k10 = np.ceil(0.05 * n).astype(int), np.ceil(0.10 * n).astype(int)
        i5, i10 = starts + k5 - 1, starts + k10 - 1
        mean, top5, top10 = (cs[starts + n - 1] - before) / n, (cs[i5] - before) / k5, (cs[i10] - before) / k10
        kv = list(zip(*(v[k].to_numpy()[starts] for k in keys)))
        nf = nfin.reindex(pd.MultiIndex.from_tuples(kv, names=keys) if len(keys) > 1 else [k[0] for k in kv]).to_numpy()
        who = v.n.to_numpy()[starts]
        for j, key in enumerate(kv):
            min_n = 20 if key[-1] in ("A", "M", "F") else 10  # age groups are small, so allow fewer athletes
            rec = [int(t[starts[j]]), str(who[j]), int(n[j])]
            if n[j] >= max(min_n, 0.5 * nf[j]):
                rec += [int(round(x)) for x in (mean[j], top5[j], top10[j], t[i5[j]], t[i10[j]])]
            else:
                rec += [None] * 5
            res.setdefault(key, [None] * 4)[i] = rec
    return dict(sorted(res.items()))  # races in id order


meta = []
for rid, g in d.groupby("race_id"):
    fin = g[g.fs == "FIN"]
    med = fin.ot.median()
    ctry, cont = location(rid, g.series.iloc[0], g.competition.iloc[0])
    meta.append(dict(id=int(rid), name=g.race_name.iloc[0], comp=g.series.iloc[0], ctry=ctry, cont=cont,
                     year=int(g.year.iloc[0]), date=g.race_date.dropna().iloc[0] if g.race_date.notna().any() else None,
                     exc=exception(rid, g.exception.iloc[0]), reg=len(g), start=int((g.fs != "DNS").sum()), fin=len(fin),
                     bad=int(not (15000 <= med <= 32400))))  # median finish outside 4h10-9h => not a genuine half-distance result set
meta.sort(key=lambda r: (r["date"] or str(r["year"]), r["name"]))

e = expand(d)
per = {k: {} for k, _ in GROUPS}  # all nationalities: group -> race -> segments
for (rid, grp), segs in compute(e, ["race_id", "grp"]).items(): per[grp][int(rid)] = segs
nat = {}  # one nationality: nationality -> group -> race -> segments
for (nt, rid, grp), segs in compute(e[e.nat.notna()], ["nat", "race_id", "grp"]).items():
    nat.setdefault(nt, {}).setdefault(grp, {})[int(rid)] = segs

slug = lambda x: re.sub(r"[^A-Za-z0-9]+", "-", x).strip("-")
groups = [dict(key=k, label=l, file=slug(k.replace("+", "plus"))) for k, l in GROUPS]
nats = [dict(name=k, file=slug(k), n=int(cnt[k])) for k in sorted(nat)]
J = lambda x: json.dumps(x, separators=(",", ":"), ensure_ascii=False)
open("data.js", "w").write("window.RACES=" + J(meta) + ";\nwindow.GROUPS=" + J(groups) + ";\nwindow.NATS=" + J(nats) +
                           ";\nwindow.G={};window.N={};")
for folder in ("data", "data/nat"):
    os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):
        if f.endswith(".js"): os.remove(os.path.join(folder, f))
for gr in groups:
    open(f"data/{gr['file']}.js", "w").write(f"window.G[{json.dumps(gr['key'])}]=" + J(per[gr["key"]]) + ";")
for nt in nats:
    open(f"data/nat/{nt['file']}.js", "w").write(f"window.N[{J(nt['name'])}]=" + J(nat[nt["name"]]) + ";")
print(len(meta), "races;", sum(r["bad"] for r in meta), "flagged;", len(groups), "groups;", len(nats), "nationalities")
