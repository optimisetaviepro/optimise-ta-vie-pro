#!/usr/bin/env python3
"""Télécharge l'historique de cours (ajusté des splits et dividendes) -> CSV « date,value ».

Usage :
    python fetch_data.py NVDA AMD --start 2015-01-01 [--end 2025-12-31] [--interval 1wk] [--outdir data]

Tickers : format Yahoo Finance (NVDA, AMD, ^GSPC, ^FCHI, BTC-USD, GC=F, MC.PA ...).
Sources : Yahoo Finance (API chart, cours ajustés) ; préfixe « fred: » pour une série FRED (fred:NASDAQ100).
Affiche un résumé JSON par ticker (nom, devise, source, premier/dernier point).
"""
import argparse, csv, datetime as dt, json, os, sys, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"}


def ts(day):
    return int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp())


def get(url, timeout=25, headers=UA):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
        return r.read()


def yahoo(sym, start, end, interval):
    q = urllib.parse.quote(sym)
    err = None
    for host in ("query1", "query2"):
        url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{q}?period1={ts(start)}"
               f"&period2={ts(end)}&interval={interval}&events=div%2Csplit&includeAdjustedClose=true")
        try:
            data = json.loads(get(url))
            r = data["chart"]["result"][0]
        except Exception as e:  # réseau, ticker inconnu, format inattendu
            err = e
            continue
        ind = r["indicators"]
        vals = (ind.get("adjclose") or [{}])[0].get("adjclose") or ind["quote"][0]["close"]
        rows = [(dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(), v)
                for t, v in zip(r.get("timestamp", []), vals) if v is not None]
        meta = r.get("meta", {})
        return rows, {"name": meta.get("longName") or meta.get("shortName") or sym,
                      "currency": meta.get("currency"), "source": "Yahoo Finance (cours ajustés)"}
    raise RuntimeError(f"Yahoo: {err}")


def fred(sym, start, end, interval):
    """Séries FRED (Fed de St. Louis), ex. fred:NASDAQ100, fred:SP500 (10 dernières années seulement)."""
    sid = sym.split(":", 1)[1]
    txt = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={urllib.parse.quote(sid)}", timeout=90, headers={}).decode()  # User-Agent Python par défaut
    rows = []
    for line in txt.splitlines()[1:]:
        d, _, v = line.partition(",")
        if start <= d <= end and v not in ("", "."):
            rows.append((d, float(v)))
    return rows, {"name": sid, "currency": None, "source": "FRED, Federal Reserve Bank of St. Louis"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="+")
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--end", default=dt.date.today().isoformat())
    ap.add_argument("--interval", default="1wk", choices=["1d", "1wk", "1mo"])
    ap.add_argument("--outdir", default=".")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    failed = False
    for sym in a.tickers:
        errors = []
        for fn in ((fred,) if sym.lower().startswith("fred:") else (yahoo,)):
            try:
                rows, meta = fn(sym, a.start, a.end, a.interval)
                if len(rows) < 5:
                    raise RuntimeError(f"{fn.__name__}: seulement {len(rows)} points")
                break
            except Exception as e:
                errors.append(str(e))
        else:
            failed = True
            print(json.dumps({"ticker": sym, "ok": False, "errors": errors}, ensure_ascii=False))
            continue
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in sym)
        path = os.path.join(a.outdir, f"{safe}.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["date", "value"])
            w.writerows(rows)
        print(json.dumps({"ticker": sym, "ok": True, "csv": path, **meta, "points": len(rows),
                          "first": rows[0], "last": rows[-1]}, ensure_ascii=False))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
