#!/usr/bin/env python3
"""Bande-son originale synthétisée (libre de droits) : audio.py <timing.json> <out.wav>"""
import json, sys, wave
import numpy as np
T = json.load(open(sys.argv[1])); SR = 44100; D = T["dur"]; n = int(SR * D); REV = T["rev"]
L = np.zeros(n); R = np.zeros(n); rng = np.random.default_rng(7)
def add(t, s, g=1, pan=0):
    i = int(t * SR); s = s[: max(0, n - i)]
    if i < 0 or not len(s): return
    L[i:i + len(s)] += s * g * (1 - max(0, pan)); R[i:i + len(s)] += s * g * (1 + min(0, pan))
def tt(d): return np.arange(int(SR * d)) / SR
def kick():
    t = tt(.32); return np.sin(2 * np.pi * (45 * t + 110 * (1 - np.exp(-t * 32)) / 32)) * np.exp(-t * 9)
def hat(d=.05):
    x = rng.standard_normal(int(SR * d)); x = np.diff(x, prepend=0); return x * np.exp(-tt(d)[: len(x)] * 70)
def clap():
    t = tt(.2); x = np.diff(rng.standard_normal(len(t)), prepend=0); return x * np.exp(-t * 24)
def note(f, d, a=.01, dec=5):
    t = tt(d); return sum(np.sin(2 * np.pi * f * h * t) / h ** 1.7 for h in (1, 2, 3, 4)) * np.minimum(1, t / a) * np.exp(-t * dec)
m = lambda k: 440 * 2 ** ((k - 69) / 12)
B = 60 / 120
CH = [(45, [57, 60, 64, 69]), (41, [57, 60, 65, 69]), (48, [55, 60, 64, 67]), (43, [55, 59, 62, 67])]
beats = int(REV / B)
for b in range(beats):
    t = b * B; bass, ch = CH[(b // 4) % 4]; full = b >= 4
    if t > REV - 1: break
    if full: add(t, kick(), .8)
    if full and b % 2: add(t, clap(), .16)
    for h in range(2): add(t + h * B / 2, hat(), .10 if h else .05, .2)
    for h in ((0, .75) if b % 2 == 0 else (.5,)): add(t + h * B, note(m(bass - 12), .4, dec=6), .34)
    for q in range(4):
        add(t + q * B / 4, note(m(ch[(b * 4 + q * 3) % 4] + 12), .3, .004, 13), .075 + .045 * b / beats, .5 if q % 2 else -.5)
for E in T["events"]:
    add(E["t"], note(m(76), .5, .003, 8), .22); add(E["t"] + .09, note(m(81), .6, .003, 7), .24)
t = tt(1.6); x = np.cumsum(rng.standard_normal(len(t))); x = np.diff(x - np.convolve(x, np.ones(60) / 60, "same"), prepend=0)
add(REV - 1.6, x / np.abs(x).max() * (t / 1.6) ** 2.5, .35); add(REV - 1.6, np.sin(2 * np.pi * (200 * t + 260 * t ** 2)) * (t / 1.6) ** 2, .12)
t = tt(2.2); add(REV, np.sin(2 * np.pi * (38 * t + 90 * (1 - np.exp(-t * 14)) / 14)) * np.exp(-t * 2.2), .95)
add(REV, np.diff(rng.standard_normal(len(t)), prepend=0) * np.exp(-t * 4), .13)
for k, p in ((57, 0), (64, -.4), (69, .4), (73, 0), (76, .2), (81, -.2)): add(REV + .02, note(m(k), 3.8, .01, 1.1), .16, p)
for i, k in enumerate((69, 73, 76, 81)): add(REV + .15 + i * .11, note(m(k + 12), .7, .003, 6), .12, .3)
S = np.stack([L, R], 1); S = np.tanh(S * 1.1); S *= .82 / np.abs(S).max()
f = int(.5 * SR); S[-f:] *= np.linspace(1, 0, f)[:, None]
w = wave.open(sys.argv[2], "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((S * 32767).astype("<i2").tobytes()); w.close()
