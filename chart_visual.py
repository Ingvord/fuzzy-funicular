import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pandas as pd

INK, MUTED, GRID = "#1a1a19", "#6b6a63", "#e6e5df"
UP, DOWN, BLUE, GOLD = "#0f8a6a", "#d03b3b", "#2a6fdb", "#b57900"
TP, ENTRY, STOP = 60510.2, 59378.6, 59185.3

d = pd.read_csv("data/BTCUSDT_15m.csv", parse_dates=["datetime"]).tail(64).reset_index(drop=True)
t = d.datetime.dt.tz_convert("Europe/Berlin")
fig, (ax, bx) = plt.subplots(1, 2, figsize=(17, 9.5), sharey=True, gridspec_kw={"width_ratios": [2.15, 1], "wspace": .03})
fig.patch.set_facecolor("#fcfcfb")
for a in (ax, bx):
    a.set_facecolor("#fcfcfb"); a.grid(axis="y", color=GRID, lw=.8); a.set_axisbelow(True)
    for s in a.spines.values(): s.set_visible(False)
    a.tick_params(length=0, colors=MUTED)

n = len(d)
for i, b in d.iterrows():
    col = UP if b.close >= b.open else DOWN
    live = i == n - 1
    ax.vlines(i, b.low, b.high, color=col, lw=1)
    ax.add_patch(Rectangle((i - .34, min(b.open, b.close)), .68, max(abs(b.close - b.open), 5),
                           fc="#fcfcfb" if live else col, ec=col, lw=1.2, zorder=3))

zones = [(59748, 59816, "MA cluster 59,748-59,816", MUTED, 59775),
         (59905, 59921, "First obstacle 59,905-59,921", GOLD, 59945),
         (60180, 60215, "PRIMARY TARGET 60,180-60,215", GOLD, 60198),
         (60320, 60362, "Secondary 60,320-60,362", GOLD, 60341)]
for lo, hi, label, col, ly in zones:
    ax.axhspan(lo, hi, color=col, alpha=.38 if "PRIMARY" in label else .17, lw=0)
    ax.text(n + 1, ly, label, va="center", fontsize=9, color=INK, fontweight="bold" if "PRIMARY" in label else "normal")

def level(y, label, col, ls, ly=None, lw=1.2, bold=False):
    ax.axhline(y, color=col, ls=ls, lw=lw, zorder=2)
    ax.text(n + 1, ly or y, label, va="center", fontsize=9, color=INK, fontweight="bold" if bold else "normal",
            bbox=dict(fc="#fcfcfb", ec=col, lw=1, pad=2))

level(60978.3, "PDH 60,978", MUTED, "--")
level(60631.4, "Session high 60,631", MUTED, "--", 60645)
level(TP, "YOUR TP 60,510", UP, "-", 60490, 2, True)
level(ENTRY, "YOUR ENTRY 59,379 (limit)", BLUE, "-", 59400, 2, True)
level(59254.3, "1h Fibo 0.618  59,254", MUTED, ":", 59285)
level(STOP, "YOUR STOP 59,185", DOWN, "-", 59155, 2, True)
level(58730.0, "Swing low 58,730 (15m close below kills the idea)", INK, "--", 58730)

low_i = d[(t.dt.day == 30) & (t.dt.hour >= 9)].low.idxmin()
ax.annotate("Today's low 59,200\nonly 15 pts above your stop", xy=(low_i, 59200), xytext=(low_i - 21, 58930),
            fontsize=10, color=INK, fontweight="bold", arrowprops=dict(arrowstyle="->", color=INK))
ax.set_xlim(-1, n + 25); ax.set_ylim(58450, 61050)
ticks = [i for i in range(n) if t.iloc[i].minute == 0 and t.iloc[i].hour % 3 == 0]
ax.set_xticks(ticks, [t.iloc[i].strftime("%d.%m\n%H:%M") for i in ticks])
ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
ax.set_title(f"BTCUSDT.P 15m, Berlin time. Last {d.close.iloc[-1]:,.0f}. Hollow candle is still forming.", loc="left", color=INK, fontsize=12)

variants = [("Current", 59378.6, 59185.3, "0.150"), ("Wider\nstop", 59378.6, 59070, "0.093"),
            ("Structural\nstop", 59378.6, 58680, "0.041"), ("Deeper\nlimit", 59140, 58680, "0.063")]
for x, (name, e, s, q) in enumerate(variants):
    r = (TP - e) / (e - s)
    bx.add_patch(Rectangle((x - .3, e + 4), .6, TP - e - 4, fc=UP, alpha=.22, lw=0))
    bx.add_patch(Rectangle((x - .3, s), .6, e - s - 4, fc=DOWN, alpha=.35, lw=0))
    bx.hlines(e, x - .34, x + .34, color=BLUE, lw=2.5); bx.hlines(s, x - .34, x + .34, color=DOWN, lw=2.5)
    bx.text(x, 59990, f"{r:.2f}R" + ("\nunder 2R" if r < 2 else ""), ha="center", va="center", fontsize=15, fontweight="bold", color=INK)
    bx.text(x, e + 25, f"entry {e:,.0f}", ha="center", fontsize=8.5, color=INK)
    bx.text(x, s - 40, f"stop {s:,.0f}\nrisk {e - s:,.0f} pts\n{q} BTC", ha="center", va="top", fontsize=8.5, color=INK)
bx.axhline(TP, color=UP, lw=2); bx.axhline(59200.1, color=INK, lw=1, ls=":")
bx.text(3.48, 59200.1, "today's low", ha="right", va="bottom", fontsize=8, color=MUTED)
bx.set_xlim(-.5, 3.5); bx.set_xticks(range(4), [v[0] for v in variants])
bx.set_title("Variants to your TP (R before fees)\ngreen = reward, red = risk", loc="left", color=INK, fontsize=12)
fig.savefig("charts/BTCUSDT_long_visual_20261130.png", dpi=130, bbox_inches="tight", facecolor=fig.get_facecolor())
