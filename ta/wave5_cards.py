"""Behaviour cards for ta.wave5: synthetic 15m candles, the engine walks them bar by bar.

    .venv/bin/python -m ta.wave5_cards          # writes charts/wave5_cards/*.png and checks expectations
"""
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ta import wave5 as w  # noqa: E402
from ta.indicators import atr  # noqa: E402

OUT = "charts/wave5_cards"
LEAD = [(0, 43500), (200, 40000)]          # decline into the start of the impulse
IMPULSE = [(60, 44000), (48, 42000), (80, 47500), (48, 45500)]        # waves 1-4
SUB = [(24, 46800), (12, 46100), (30, 48200), (12, 47500)]            # subwaves 1-4 of wave 5


def make(path, seed=3, noise=22):
    """OHLCV from (bars, target) legs. Every turn down gets a real bearish engulfing bar and vice versa."""
    rng = np.random.default_rng(seed)
    closes, turns, price = [float(path[0][1])], [], float(path[0][1])
    prev_dir = np.sign(path[1][1] - price)
    for bars, target in path[1:]:
        d = np.sign(target - price)
        if d != prev_dir:
            turns.append((len(closes), d))
        leg = np.linspace(price, target, bars + 1)[1:] + rng.normal(0, noise, bars)
        leg[-1] = target
        closes += list(leg)
        price, prev_dir = float(target), d
    c = np.array(closes)
    o = np.r_[c[0], c[:-1]]
    for i, d in turns:                     # shape the two bars around each turn
        o[i - 1] = c[i - 1] + d * 90
        c[i - 2] = o[i - 1]
        o[i] = c[i - 1]
        c[i] = o[i] + d * 260
        if i + 1 < len(o):
            o[i + 1] = c[i]
    hi = np.maximum(o, c) + rng.uniform(5, 45, len(c))
    lo = np.minimum(o, c) - rng.uniform(5, 45, len(c))
    t = pd.date_range("2026-01-05", periods=len(c), freq="15min", tz="UTC")
    return pd.DataFrame(dict(datetime=t, open=o, high=hi, low=lo, close=c, volume=1000.0))


CARDS = {
    "1_clean": ("Чистые 5 волн вверх -> шорт",
                LEAD + IMPULSE + SUB + [(28, 48900), (20, 48000), (10, 48350), (60, 45200)]),
    "2_extended": ("Растянутая 5-я: точка 5 переезжает, ранний шорт выбит",
                   LEAD + IMPULSE + SUB + [(20, 48200), (6, 47800), (14, 48800), (6, 48400), (16, 49300),
                                           (20, 48300), (60, 45800)]),
    "3_wave3": ("Главный импульс на 3-й: только малая коррекция, потом 4 и 5",
                LEAD + [(60, 44000), (48, 42000), (40, 45600), (8, 45250), (40, 47300), (40, 45000),
                        (50, 48600), (20, 47700), (40, 46000)]),
    "4_overlap": ("Волна 4 заходит на 1: не импульс, A-B-C",
                  LEAD + [(60, 44000), (48, 42000), (80, 47500), (50, 43500), (30, 45200), (50, 42800)]),
    "6_flat": ("Флэт на вершине: сигнал есть, подтверждения нет",
               LEAD + IMPULSE + SUB + [(28, 48900), (14, 48250), (14, 48750), (14, 48200), (14, 48700),
                                       (14, 48250), (14, 48650), (14, 48300)]),
}


def walk(m15, direction):
    k = float(round(m15.high.max() + m15.low.min()))
    view = m15 if direction == "up" else w.mirror(m15, k)
    st = dict(direction=direction, K=k, log=[])
    snaps = []
    w.run(view, st, since=view.datetime.iloc[230], snapshots=snaps)
    return view, st, snaps


def pick(snaps, limit=6):
    """Keep the first snapshot of each kind of change plus the latest ones, in order."""
    by_bar = {i: st for i, st in snaps if not st["log"][-1]["text"].startswith("вариант B")}
    snaps = sorted(by_bar.items())
    if len(snaps) <= limit:
        return snaps
    kinds, keep = set(), []
    for n, (_, st) in enumerate(snaps):
        kind = st["log"][-1]["text"].split(":")[0]
        if kind not in kinds:
            kinds.add(kind)
            keep.append(n)
    keep = keep[: limit - 1] + [len(snaps) - 1]
    for n in range(len(snaps) - 1, -1, -1):
        if len(set(keep)) >= limit:
            break
        keep.append(n)
    return [snaps[n] for n in sorted(set(keep))[:limit]]


def panel(ax, m15_real, view, st, i, number):
    k, sign = st["K"], 1 if st["direction"] == "up" else -1
    real = lambda x: x if sign == 1 else k - x
    d = m15_real.iloc[200: i + 1]
    x = d.index.values
    up = d.close >= d.open
    colors = np.where(up, "#26a69a", "#ef5350")
    ax.vlines(x, d.low, d.high, color=colors, lw=0.6)
    ax.bar(x, (d.close - d.open).abs().clip(lower=8), bottom=np.minimum(d.open, d.close), color=colors, width=0.8)
    ax.set_xlim(200, len(m15_real) + 40)
    ax.set_ylim(m15_real.low.iloc[200:].min() - 900, m15_real.high.iloc[200:].max() + 1100)
    index_of = {w.ts(t): n for n, t in zip(view.index, view.datetime)}

    def waves(pts, color, size, offset):
        xs = [index_of[t] for t, _ in pts]
        ys = [real(p) for _, p in pts]
        ax.plot(xs, ys, color=color, lw=1.2, alpha=0.9)
        for n in range(1, len(pts)):
            high = ys[n] > ys[n - 1]
            ax.annotate(str(n), (xs[n], ys[n]), color=color, fontsize=size, fontweight="bold", ha="center",
                        xytext=(0, offset if high else -offset - 7), textcoords="offset points")

    if st.get("pts"):
        seen = view.iloc[: i + 1]
        if st["wave"] == 5 and st["stage"] != "abc":
            start = pd.Timestamp(st["pts"][-2][0], unit="s", tz="UTC")
            top_t = pd.Timestamp(st["pts"][-1][0], unit="s", tz="UTC")
            a15 = float(atr(seen.iloc[-60:]).iloc[-1])
            trig = st.get("trigger") or w.trigger_level(seen, start, top_t, a15)
            sub = w.subwaves(seen, start, top_t, trig, a15)
            if sub:
                waves([(w.ts(t), p) for t, p in sub], "#1e6fd9", 8, 3)
        waves(st["pts"], "#e0a800", 12, 12)
        a15 = float(atr(seen.iloc[-60:]).iloc[-1])
        opts = w.options(st, float(seen.close.iloc[-1]), a15, k, sign)

        def level(y, color, style, text):
            ax.hlines(real(y), i - 60, i + 35, color=color, linestyles=style, lw=1)
            ax.text(i + 36, real(y), text, color=color, fontsize=7, va="center")

        if st.get("trigger") and st["stage"] in ("signal", "confirmed"):
            level(st["trigger"], "#555555", "-", "триггер")
        if st.get("cancel") and st["wave"] == 5:
            level(st["cancel"], "#c62828", "--", "отмена")
        notes = []
        for name, o in opts.items():
            if "targets" not in o:
                notes.append(f"{name}: {'выбит' if o['status'] == 'stopped' else 'отработан'}")
                continue
            notes.append(f"{name}: {'ГОТОВ' if o['ready'] else 'ждать'}  R {' / '.join(str(r) for r in o['net_r'])}")
            if o["ready"]:
                color = "#6a1b9a" if name == "A" else "#ef6c00"
                for t in o["targets"]:
                    level(t, color, ":", name)
        ax.text(0.01, 0.97, "\n".join(notes) or "входов нет", transform=ax.transAxes, va="top", fontsize=8,
                family="monospace", bbox=dict(fc="white", ec="#bbbbbb", alpha=0.9))
    stage = {"candidate": "КАНДИДАТ", "signal": "СИГНАЛ", "confirmed": "ПОДТВЕРЖДЁН",
             "abc": "ОТМЕНЁН (A-B-C)"}.get(st.get("stage"), "")
    entry = st["log"][-1]
    text = w.describe(entry, real)
    ax.set_title(f"кадр {number}: {stage}, волна {st.get('wave', '-')}\n{text}", fontsize=8.5)
    ax.tick_params(labelsize=7)
    ax.set_xticks([])


def card(name, title, m15, direction):
    view, st, snaps = walk(m15, direction)
    frames = pick(snaps)
    rows = (len(frames) + 1) // 2
    fig, axes = plt.subplots(rows, 2, figsize=(15, 4.2 * rows), squeeze=False)
    for ax in axes.flat:
        ax.axis("off")
    for n, (ax, (i, snap)) in enumerate(zip(axes.flat, frames), 1):
        ax.axis("on")
        panel(ax, m15, view, snap, i, n)
    fig.suptitle(f"{name}. {title}", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(f"{OUT}/{name}.png", dpi=105)
    plt.close(fig)
    return st, snaps


def main():
    os.makedirs(OUT, exist_ok=True)
    data = {name: (title, make(path), "up") for name, (title, path) in CARDS.items()}
    clean = data["1_clean"][1]
    data["5_mirror"] = ("Зеркало: 5 волн вниз -> лонг", w.mirror(clean, 88000), "down")
    results = {}
    for name in sorted(data):
        title, m15, direction = data[name]
        st, snaps = card(name, title, m15, direction)
        results[name] = (st, snaps)
        print(f"\n== {name}: final stage={st.get('stage')} wave={st.get('wave')} false ends={st.get('moves')}")
        for e in st["log"]:
            print("   ", e["text"])
    return results


if __name__ == "__main__":
    main()
