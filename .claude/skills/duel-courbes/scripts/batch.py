#!/usr/bin/env python3
"""Génère une série de vidéos duel-courbes en une commande.

Usage :
    python batch.py <dossier_ou_configs...> [--preview] [--only motif]

Chaque config peut contenir une clé "fetch" pour télécharger ses données avant le rendu :
    "fetch": {"tickers": ["META", "GOOGL"], "start": "2016-12-19", "interval": "1wk"}
Les CSV sont écrits dans <dossier de la config>/data/ (noms : META.csv, fred_SP500.csv…).
Un échec (données indisponibles) n'arrête pas la série ; le résumé final liste tout.
"""
import argparse, glob, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--only", help="ne traiter que les configs dont le nom contient ce motif")
    a = ap.parse_args()
    configs = []
    for p in a.paths:
        configs += sorted(glob.glob(os.path.join(p, "*.json"))) if os.path.isdir(p) else [p]
    if a.only:
        configs = [c for c in configs if a.only in os.path.basename(c)]
    results = []
    for cfg_path in configs:
        name = os.path.basename(cfg_path)
        base = os.path.dirname(os.path.abspath(cfg_path))
        with open(cfg_path, encoding="utf-8") as fh:
            cfg = json.load(fh)
        print(f"\n=== {name} ===", flush=True)
        f = cfg.get("fetch")
        if f:
            cmd = [sys.executable, os.path.join(HERE, "fetch_data.py"), *f["tickers"],
                   "--start", f.get("start", "2016-12-19"), "--interval", f.get("interval", "1wk"),
                   "--outdir", os.path.join(base, "data")]
            if f.get("end"):
                cmd += ["--end", f["end"]]
            r = subprocess.run(cmd, capture_output=True, text=True)
            print(r.stdout.strip())
            if r.returncode != 0:
                results.append({"config": name, "ok": False, "step": "fetch"})
                continue
        cmd = [sys.executable, os.path.join(HERE, "render.py"), cfg_path] + (["--preview"] if a.preview else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        out = r.stdout.strip().splitlines()
        print("\n".join(out[:1] + out[-1:]))
        results.append({"config": name, "ok": r.returncode == 0, "step": "render",
                        "output": out[-1].split("-> ")[-1] if out and "->" in out[-1] else None,
                        "error": r.stderr.strip()[-300:] if r.returncode else None})
    ok = sum(r["ok"] for r in results)
    print("\nRÉSUMÉ", json.dumps({"ok": ok, "total": len(results), "items": results},
                                ensure_ascii=False, indent=1))
    sys.exit(0 if ok == len(results) else 1)


if __name__ == "__main__":
    main()
