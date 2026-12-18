#!/usr/bin/env python3
"""Rend une vidéo verticale « duel de courbes » (Reels / TikTok / Shorts).

Usage :
    python render.py config.json              # vidéo finale (MP4)
    python render.py config.json --preview    # planche de contrôle JPG (rapide)

Deux modes :
  - "function" : séries définies par une expression en x (ex. "x**2", "1.1**x")
  - "data"     : séries lues dans des CSV (colonnes date,value), ex. cours de bourse
Voir SKILL.md pour la référence complète du fichier de config.
"""
import argparse, json, logging, math, os, subprocess, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams.update({"mathtext.fontset": "cm",
                     "font.family": ["Inter", "Poppins", "Montserrat", "DejaVu Sans"]})

PALETTE = ["#4da3ff", "#ff4d5e", "#ffc83d", "#9b6bff"]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août",
        "sept.", "oct.", "nov.", "déc."]
DEFAULTS = dict(
    title="", subtitle="qui gagne à la fin ?", brand="", source="", mode=None,
    width=1080, height=1920, fps=30, duration=30.0, hold=3.0, fade_out=1.2,
    pacing=None, slowdown=True, keys=None,
    normalize=None, invest_amount=1000, currency="$", start=None, end=None,
    x_range=[-1.6, 200], y_scale="linear", show_date=None, show_values=None,
    verdict="auto", music=None, output="duel.mp4",
    bg="#0b0b0e", grid="#1b1c24", axis="#3a3b46", text="#f2f2f2", accent="#ffc83d",
)


# ----------------------------------------------------------------- utilitaires
def esc(s):
    """Échappe les $ d'un texte généré (sinon matplotlib les lit comme du LaTeX)."""
    return s.replace("$", r"\$")


def fnum(v, money=False, cur="$"):
    """Format compact à la française : 1 234 / 12,3 k / 4,5 M / 1,2 Md."""
    a = abs(v)
    for lim, div, suf in ((1e12, 1e12, " T"), (1e9, 1e9, " Md"), (1e6, 1e6, " M"), (1e4, 1e3, " k")):
        if a >= lim:
            x = v / div
            s = f"{x:.1f}" if abs(x) < 100 else f"{x:.0f}"
            s = s.rstrip("0").rstrip(".") + suf
            break
    else:
        s = f"{v:,.0f}".replace(",", "\u202f") if a >= 100 else f"{v:.3g}"
    s = s.replace(".", ",")
    return esc(f"{s} {cur}") if money else s


def plain_len(s):
    return len(s.replace("$", "").replace("\\", "").replace("^", "").replace("{", "").replace("}", ""))


def to_year(d):
    d = np.datetime64(d[:10], "D")
    y = d.astype("datetime64[Y]").astype(int) + 1970
    return y + (d - np.datetime64(f"{y}-01-01")).astype(int) / 365.25


def year_label(x, month=True):
    y = int(math.floor(x))
    m = min(11, int((x - y) * 12))
    return f"{MOIS[m]} {y}" if month else str(y)


def read_csv(path, column=None):
    xs, ys = [], []
    with open(path, encoding="utf-8") as fh:
        lines = [l.strip() for l in fh if l.strip()]
    sep = ";" if lines[0].count(";") > lines[0].count(",") else ","
    head = [h.strip().lower() for h in lines[0].split(sep)]
    col = 1
    if column and column.lower() in head:
        col = head.index(column.lower())
    for l in lines:
        p = [c.strip() for c in l.split(sep)]
        if len(p) <= col or p[col] in ("", "null", "nan", "NaN"):
            continue
        try:
            x = to_year(p[0]) if "-" in p[0][1:] else float(p[0])
            ys.append(float(p[col])); xs.append(x)
        except ValueError:
            continue  # en-tête ou ligne invalide
    o = np.argsort(xs)
    return np.array(xs)[o], np.array(ys)[o]


# ----------------------------------------------------------------- séries
def load_series(cfg, base):
    S = cfg["series"]
    for i, s in enumerate(S):
        s.setdefault("color", PALETTE[i % len(PALETTE)])
    mode = cfg["mode"] or ("function" if all("expr" in s for s in S) else "data")
    if mode == "function":
        x0, x1 = cfg["x_range"]
        X = np.linspace(x0, x1, 6000)
        env = {k: getattr(np, k) for k in ("sin", "cos", "tan", "exp", "log", "log2", "log10",
                                           "sqrt", "abs", "arctan", "sinh", "cosh", "tanh", "floor")}
        env.update(pi=np.pi, e=np.e, ln=np.log)
        try:
            from scipy.special import gamma
            env["factorial"] = lambda z: gamma(z + 1)
            env["gamma"] = gamma
        except ImportError:
            pass
        Ys = []
        with np.errstate(all="ignore"):
            for s in S:
                y = eval(s["expr"], {"__builtins__": {}}, {**env, "x": X})
                y = np.asarray(y, float) * np.ones_like(X)
                y[~np.isfinite(y)] = np.nan
                Ys.append(y)
    else:
        raw = []
        for s in S:
            p = s["csv"] if os.path.isabs(s["csv"]) else os.path.join(base, s["csv"])
            raw.append(read_csv(p, s.get("column")))
        lo = max(r[0][0] for r in raw)
        hi = min(r[0][-1] for r in raw)
        if cfg["start"]:
            lo = max(lo, to_year(str(cfg["start"])) if "-" in str(cfg["start"]) else float(cfg["start"]))
        if cfg["end"]:
            hi = min(hi, to_year(str(cfg["end"])) if "-" in str(cfg["end"]) else float(cfg["end"]))
        if hi <= lo:
            sys.exit("Les séries ne se chevauchent pas sur la période demandée.")
        X = np.linspace(lo, hi, 4000)
        Ys = [np.interp(X, t, v) for t, v in raw]
        if cfg["normalize"] == "invest":
            Ys = [y / y[0] * cfg["invest_amount"] for y in Ys]
        elif cfg["normalize"] == "base100":
            Ys = [y / y[0] * 100 for y in Ys]
    return mode, X, np.array(Ys)


def find_crossings(X, Ys, merge=0.012):
    R = X[-1] - X[0]
    out = []
    for i in range(len(Ys)):
        for j in range(i + 1, len(Ys)):
            d = Ys[i] - Ys[j]
            ok = np.isfinite(d[:-1]) & np.isfinite(d[1:])
            idx = np.where(ok & (d[:-1] * d[1:] < 0))[0]
            for k in idx:
                f = d[k] / (d[k] - d[k + 1])
                out.append((X[k] + f * (X[k + 1] - X[k]),
                            Ys[i][k] + f * (Ys[i][k + 1] - Ys[i][k])))
    out.sort()
    merged = []
    for c in out:  # fusionne les croisements trop proches (bruit des données)
        if merged and c[0] - merged[-1][0] < merge * R:
            merged[-1] = c
        else:
            merged.append(c)
    return merged


# ----------------------------------------------------------------- rythme
def build_xhead(cfg, mode, X, crosses):
    t_a = 0.4
    t_b = cfg["duration"] - cfg["hold"] - cfg["fade_out"]
    if cfg["keys"]:
        from scipy.interpolate import PchipInterpolator
        K = np.array(cfg["keys"], float)
        f = PchipInterpolator(K[:, 0], K[:, 1], extrapolate=False)
        return lambda t: float(np.clip(f(np.clip(t, K[0, 0], K[-1, 0])), X[0], X[-1])), K[-1, 0]
    x0, R = X[0], X[-1] - X[0]
    pacing = cfg["pacing"] or ("log" if mode == "function" else "linear")
    c = 0.01 * R
    dens = 1.0 / ((X - x0) + c) if pacing == "log" else np.ones_like(X)
    w = np.ones_like(X)
    if cfg["slowdown"] and crosses:
        last = crosses[-1][0]
        for cx, _ in crosses:
            amp = 4.0 if cx == last else 1.0
            sig = 0.06 * ((cx - x0) + c) if pacing == "log" else 0.03 * R
            w += amp * np.exp(-((X - cx) / sig) ** 2)
    dens = dens * w
    C = np.concatenate([[0], np.cumsum((dens[1:] + dens[:-1]) / 2 * np.diff(X))])
    C /= C[-1]

    def xh(t):
        u = min(1.0, max(0.0, (t - t_a) / (t_b - t_a)))
        u = 0.75 * u + 0.25 * (0.5 - 0.5 * math.cos(math.pi * u))
        return float(np.interp(u, C, X))
    return xh, t_b


# ----------------------------------------------------------------- verdict
def make_verdict(cfg, mode, Ys, S):
    v = cfg["verdict"]
    if not v:
        return None, None
    fin = Ys[:, -1]
    w = int(np.nanargmax(fin))
    if v != "auto":
        return v, S[w]["color"]
    lab = S[w]["label"]
    if mode == "function" or len(S) < 2:
        return f"{lab} gagne !", S[w]["color"]
    o = int(np.nanargmax(np.where(np.arange(len(fin)) == w, -np.inf, fin)))
    if cfg["normalize"] == "invest":
        txt = (f"{lab} gagne : {fnum(fin[w], True, cfg['currency'])}"
               f"\ncontre {fnum(fin[o], True, cfg['currency'])} pour {S[o]['label']}")
    else:
        txt = f"{lab} gagne (×{fin[w] / fin[o]:.1f})".replace(".", ",")
    return txt, S[w]["color"]


# ----------------------------------------------------------------- rendu
def render(cfg, base, preview=False):
    mode, X, Ys = load_series(cfg, base)
    S = cfg["series"]
    crosses = find_crossings(X, Ys, merge=0.012 if mode == "data" else 0.0)
    xhead, t_end_anim = build_xhead(cfg, mode, X, crosses)
    show_date = cfg["show_date"] if cfg["show_date"] is not None else mode == "data"
    show_vals = cfg["show_values"] if cfg["show_values"] is not None else mode == "data"
    money = mode == "data" and cfg["normalize"] == "invest"
    verdict, vcol = make_verdict(cfg, mode, Ys, S)
    print(json.dumps({"mode": mode, "x": [round(float(X[0]), 3), round(float(X[-1]), 3)],
                      "crossings": [round(float(c[0]), 3) for c in crosses],
                      "final_values": [round(float(v), 2) for v in Ys[:, -1]],
                      "verdict": verdict}, ensure_ascii=False))

    W, H, FPS, D = cfg["width"], cfg["height"], cfg["fps"], cfg["duration"]
    BG = cfg["bg"]
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    ax = fig.add_axes([0.06, 0.27, 0.90, 0.50], facecolor=BG)
    k = W / 1080
    if cfg["title"]:
        fig.text(0.5, 0.875, cfg["title"], ha="center", color=cfg["text"],
                 fontsize=min(64, 64 * 16 / max(16, plain_len(cfg["title"]))) * k)
    if cfg["subtitle"]:
        fig.text(0.5, 0.835, cfg["subtitle"], ha="center", color=cfg["accent"], weight="bold",
                 fontsize=min(34, 34 * 32 / max(32, plain_len(cfg["subtitle"]))) * k)
    if cfg["brand"]:
        fig.text(0.5, 0.115, cfg["brand"], ha="center", color="#9a9aa3", fontsize=24 * k, weight="semibold")
    if cfg["source"]:
        fig.text(0.5, 0.085, cfg["source"], ha="center", color="#5d5e68", fontsize=15 * k)
    vtext = None
    if verdict:
        vtext = fig.text(0.5, 0.205, verdict, ha="center", va="center", color=vcol, weight="bold",
                         fontsize=min(42, 42 * 30 / max(30, max(plain_len(l) for l in verdict.split("\n")))) * k,
                         linespacing=1.3, alpha=0)

    date_txt = None
    if show_date:
        date_txt = fig.text(0.5, 0.205, "", ha="center", va="center", color="white",
                            fontsize=50 * k, weight="bold")

    logy = cfg["y_scale"] == "log"
    x0, R = X[0], X[-1] - X[0]
    min_span = (0.02 if mode == "function" else 0.03) * R
    pad_r = 0.42 if show_vals else 0.28

    def target(xe):
        m = X <= xe
        m[0] = True
        yv = Ys[:, m]
        ymax, ymin = np.nanmax(yv), np.nanmin(yv)
        span = max(xe - x0, min_span)
        xl, xr = x0 - 0.06 * span, x0 + span + pad_r * span
        if logy:
            pos = yv[yv > 0]
            lo, hi = (pos.min(), pos.max()) if pos.size else (1, 10)
            return np.array([xl, xr, lo / 1.6, hi * 1.8]), ymax, ymin
        lo = min(ymin, 0.0)
        hi = max(ymax, lo + 1e-9)
        top = hi + 0.18 * (hi - lo)
        bot = lo - 0.05 * (top - lo)
        return np.array([xl, xr, bot, top]), ymax, ymin

    def tickfmt(v, _):
        return fnum(v)

    def xfmt(v, _):
        if mode == "data" and R > 2.5:
            return f"{v:.0f}" if abs(v - round(v)) < 1e-6 else ""
        return fnum(v)

    cam = None
    times = np.arange(0, D, 2.0) if preview else np.arange(int(D * FPS)) / FPS
    proc, thumbs = None, []
    tmp_out = cfg["output"] + ".tmp.mp4" if cfg["music"] else cfg["output"]
    if not preview:
        proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-crf", "18", "-preset", "medium", "-movflags", "+faststart", tmp_out],
            stdin=subprocess.PIPE)

    prev_t = None
    for n, t in enumerate(times):
        xe = xhead(t)
        tv, ymax, ymin = target(xe)
        if cam is None or (preview and prev_t is None):
            cam = tv.copy()
        else:
            a_x, a_y = (0.15, 0.25) if not preview else (1, 1)
            cam[:2] += (tv[:2] - cam[:2]) * a_x
            if logy:
                cam[2:] = np.exp(np.log(cam[2:]) + (np.log(tv[2:]) - np.log(cam[2:])) * a_y)
            else:
                cam[2] += (tv[2] - cam[2]) * a_y
                if cam[3] > 0 and tv[3] > 0:
                    cam[3] = math.exp(math.log(cam[3]) + (math.log(tv[3]) - math.log(cam[3])) * a_y)
                else:
                    cam[3] += (tv[3] - cam[3]) * a_y
        prev_t = t
        # garde-fous : les têtes de courbe restent toujours dans le cadre
        span = max(xe - x0, min_span)
        cam[1] = max(cam[1], xe + 0.08 * span)
        if not logy:
            cam[3] = max(cam[3], ymax + 0.06 * (ymax - cam[2]))
            cam[2] = min(cam[2], ymin - 0.02 * (cam[3] - ymin))

        ax.cla()
        ax.set_facecolor(BG)
        if logy:
            ax.set_yscale("log")
        ax.set_xlim(cam[0], cam[1]); ax.set_ylim(cam[2], cam[3])
        ax.grid(color=cfg["grid"], lw=1); ax.set_axisbelow(True)
        for s in ax.spines.values():
            s.set_visible(False)
        if not logy:
            ax.axhline(0, color=cfg["axis"], lw=1.5)
        if cam[0] < 0 < cam[1]:
            ax.axvline(0, color=cfg["axis"], lw=1.5)
        ax.tick_params(colors="#7c7d88", labelsize=18 * k, length=0)
        ax.xaxis.set_major_locator(MaxNLocator(6, integer=(mode == "data" and R > 2.5)))
        ax.xaxis.set_major_formatter(FuncFormatter(xfmt))
        if not logy:
            ax.yaxis.set_major_locator(MaxNLocator(8))
            ax.yaxis.set_major_formatter(FuncFormatter(tickfmt))

        m = X <= xe
        m[0] = True
        xs = np.append(X[m], xe)
        heads = []
        for i, s in enumerate(S):
            ys = np.append(Ys[i][m], np.interp(xe, X, Ys[i]))
            for lw, al in ((14, .05), (9, .09), (5, .18)):
                ax.plot(xs, ys, color=s["color"], lw=lw * k, alpha=al, solid_capstyle="round")
            ax.plot(xs, ys, color=s["color"], lw=2.8 * k, solid_capstyle="round")
            heads.append((ys[-1], i))
        for cx, cy in crosses:
            if cx <= xe:
                ax.plot(cx, cy, "o", ms=12 * k, mfc=BG, mec="white", mew=2.5 * k, zorder=5)

        # étiquettes en tête de courbe, écartées verticalement si elles se chevauchent
        pix = [(ax.transData.transform((xe, y))[1] if np.isfinite(y) else -1e9, y, i) for y, i in heads]
        pix.sort()
        gap = (100 if show_vals else 46) * k
        placed = []
        for p, y, i in pix:
            q = p if not placed else max(p, placed[-1][0] + gap)
            placed.append((q, p, y, i))
        top_limit = ax.transAxes.transform((0, 0.97))[1]
        over = placed[-1][0] - top_limit if placed else 0
        if over > 0:
            placed = [(q - over, p, y, i) for q, p, y, i in placed]
        for q, p, y, i in placed:
            if not np.isfinite(y):
                continue
            s = S[i]
            ax.plot(xe, y, "o", ms=22 * k, color=s["color"], alpha=.25, zorder=6)
            ax.plot(xe, y, "o", ms=11 * k, color=s["color"], mec="white", mew=1.5 * k, zorder=7)
            lab = s["label"]
            if show_vals:
                lab = f"{lab}\n{fnum(y, money, cfg['currency'])}" if money else f"{lab}\n{fnum(y)}"
            ax.annotate(lab, (xe, y), xytext=(16 * k, (q - p) * 0.72 + 0), textcoords="offset points",
                        color=s["color"], fontsize=(32 if mode == "function" else 27) * k,
                        weight="bold" if mode == "data" else "normal", va="center", zorder=8, linespacing=1.15, annotation_clip=False)
        va = min(1.0, max(0.0, (t - t_end_anim) / 0.6)) if vtext is not None else 0.0
        if vtext is not None:
            vtext.set_alpha(va)
        if date_txt is not None:  # compteur de date sous le graphique, remplacé par le verdict
            date_txt.set_text(year_label(xe, month=R > 1.5))
            date_txt.set_alpha(0.9 * (1 - va))

        fig.canvas.draw()
        frame = np.asarray(fig.canvas.buffer_rgba()).copy()
        a = min(1.0, t / 0.5) * min(1.0, (D - t) / cfg["fade_out"])
        if a < 1:
            bg = np.array([int(BG[1:3], 16), int(BG[3:5], 16), int(BG[5:7], 16), 255], np.float32)
            frame = (frame * a + bg * (1 - a)).astype(np.uint8)
        if preview:
            thumbs.append(frame[::4, ::4, :3])
        else:
            proc.stdin.write(frame.tobytes())
            if n % (FPS * 5) == 0:
                print(f"  {t:4.0f}s / {D:.0f}s", flush=True)

    if preview:
        cols = 8
        while len(thumbs) % cols:
            thumbs.append(np.zeros_like(thumbs[0]))
        rows = [np.concatenate(thumbs[r:r + cols], axis=1) for r in range(0, len(thumbs), cols)]
        out = os.path.splitext(cfg["output"])[0] + "_preview.jpg"
        plt.imsave(out, np.concatenate(rows, axis=0))
        print("PREVIEW ->", out)
        return out

    proc.stdin.close(); proc.wait()
    if cfg["music"]:
        mus = cfg["music"] if os.path.isabs(cfg["music"]) else os.path.join(base, cfg["music"])
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp_out, "-i", mus,
                        "-filter_complex", f"[1:a]afade=t=out:st={D - 2}:d=2[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", cfg["output"]], check=True)
        os.remove(tmp_out)
    print("OK ->", cfg["output"])
    return cfg["output"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--preview", action="store_true", help="planche JPG d'une image toutes les 2 s")
    ap.add_argument("--output")
    ap.add_argument("--duration", type=float)
    a = ap.parse_args()
    with open(a.config, encoding="utf-8") as fh:
        user = json.load(fh)
    cfg = {**DEFAULTS, **user}
    if a.output:
        cfg["output"] = a.output
    if a.duration:
        cfg["duration"] = a.duration
    base = os.path.dirname(os.path.abspath(a.config))
    if not os.path.isabs(cfg["output"]):
        cfg["output"] = os.path.join(base, cfg["output"])
    os.makedirs(os.path.dirname(cfg["output"]), exist_ok=True)
    render(cfg, base, a.preview)


if __name__ == "__main__":
    main()
