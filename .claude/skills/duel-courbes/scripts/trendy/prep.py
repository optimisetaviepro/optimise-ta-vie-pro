#!/usr/bin/env python3
"""CSV (date,value en devise d'origine) -> fichiers « job » pour render.js, convertis en euros.
Usage : prep.py <dossier csv> <dossier sortie>   (EURUSD=X.csv requis ; tickers .PA déjà en euros)"""
import bisect, csv, datetime, json, os, sys
src, out = sys.argv[1:3]
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(out, exist_ok=True)
def rd(t):
    return [(r["date"], float(r["value"])) for r in csv.DictReader(open(f"{src}/{t}.csv"))]
fx = rd("EURUSD=X"); fd = [d for d, _ in fx]
def at(rows, ds, d):
    return rows[max(0, bisect.bisect_right(ds, d) - 1)][1]
MOIS = "janv. févr. mars avril mai juin juil. août sept. oct. nov. déc.".split()
for j in json.load(open(f"{here}/duels.json", encoding="utf-8")):
    S = [rd(j[k][3]) for k in "ab"]
    ds = [[d for d, _ in s] for s in S]
    lo = max(s[0][0] for s in S); hi = min(s[-1][0] for s in S)
    dates = [d for d in ds[0] if lo <= d <= hi]
    today = datetime.date.today().isoformat()
    if dates[-1] < today <= (datetime.date.fromisoformat(dates[-1]) + datetime.timedelta(7)).isoformat():
        dates.append(today)  # dernier cours connu
    V = []
    for k, s, dd in zip("ab", S, ds):
        eur = j[k][3].endswith(".PA")
        v = [at(s, dd, d) / (1 if eur else at(fx, fd, d)) for d in dates]
        V.append([round(1000 * x / v[0], 2) for x in v])
    job = dict(id=j["id"], hook=j["hook"], dates=dates,
               start=f"{MOIS[int(dates[0][5:7]) - 1]} {dates[0][:4]}", end=f"{dates[-1][8:]}/{dates[-1][5:7]}/{dates[-1][:4]}",
               s=[dict(name=j[k][0], icon=j[k][1], color=j[k][2], v=v) for k, v in zip("ab", V)])
    json.dump(job, open(f"{out}/{j['id']}.json", "w"), ensure_ascii=False)
    print(j["id"], dates[0], dates[-1], round(V[0][-1]), round(V[1][-1]))
