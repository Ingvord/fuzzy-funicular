import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import StrMethodFormatter
import pandas as pd
from ta.indicators import rsi

BG, INK, MUTED, GRID = "#fcfcfb", "#1a1a19", "#6b6a63", "#e6e5df"
UP, DOWN, BLUE, GOLD = "#0f8a6a", "#d03b3b", "#2a6fdb", "#b57900"

full = pd.read_csv("data/BTCUSDT_15m.csv", parse_dates=["datetime"])
full["rsi"] = rsi(full.close)
d = full.tail(68).reset_index(drop=True)
t = d.datetime.dt.tz_convert("Europe/Berlin")
n = len(d)
at = lambda s: int((t.dt.strftime("%d %H:%M") == s).idxmax())

fig, (ax, rx) = plt.subplots(2, 1, figsize=(16, 11), sharex=True, gridspec_kw={"height_ratios": [3.6, 1], "hspace": .05})
fig.patch.set_facecolor(BG)
for a in (ax, rx):
    a.set_facecolor(BG); a.grid(axis="y", color=GRID, lw=.8); a.set_axisbelow(True)
    for s in a.spines.values(): s.set_visible(False)
    a.tick_params(length=0, colors=MUTED)

for i, b in d.iterrows():
    col = UP if b.close >= b.open else DOWN
    ax.vlines(i, b.low, b.high, color=col, lw=1, zorder=3)
    ax.add_patch(Rectangle((i - .34, min(b.open, b.close)), .68, max(abs(b.close - b.open), 5),
                           fc=BG if i == n - 1 else col, ec=col, lw=1.2, zorder=4))

lx = n + 15
def label(y, text, col, bold=False):
    ax.text(lx, y, text, va="center", fontsize=9.5, color=INK, fontweight="bold" if bold else "normal",
            bbox=dict(fc=BG, ec=col, lw=1.2, pad=2.5), zorder=6)
def zone(lo, hi, col, alpha):
    ax.axhspan(lo, hi, color=col, alpha=alpha, lw=0, zorder=1)
def level(y, col, ls="-", lw=1.4):
    ax.axhline(y, color=col, ls=ls, lw=lw, zorder=2)

level(61560, DOWN, lw=2); label(61575, "STOP 61,560", DOWN, True)
level(61490.9, INK, "--", 1); label(61450, "Invalidation: 15m close above 61,491", INK)
zone(61250, 61350, BLUE, .20); level(61300, BLUE, lw=1.6); label(61300, "ENTRY zone 61,250-61,350 (needs trigger)", BLUE, True)
level(60957, MUTED, ":"); label(60965, "15m 0.236  60,957", MUTED)
zone(60600, 60631, GOLD, .30); label(60615, "TP1 60,600-60,631: Fibo, old PDH, EMA/SMA50", GOLD, True)
zone(60093, 60127, GOLD, .55); label(60110, "PRIMARY 60,093-60,127: Fibo x2, 1h EMA/SMA200", GOLD, True)
zone(59661, 59761, GOLD, .20); label(59711, "Stretch 59,660-59,760: Fibo x2, 1h SMA100", GOLD)

# Bounce scenario, drawn in the empty space right of price
last = d.close.iloc[-1]
path = [(n - 1, last), (n + 3.5, 61300), (n + 8, 60615), (n + 10, 60780), (n + 13.5, 60110)]
ax.plot(*zip(*path), color=BLUE, ls="--", lw=1.6, zorder=5)
ax.annotate("", xy=path[-1], xytext=path[-2], arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.6))
ax.text(n + 1, 61660, "Scenario, not a forecast", fontsize=9, color=MUTED, style="italic")

a, b = at("01 10:30"), at("01 12:00")
ax.plot([a, b], d.high.iloc[[a, b]], color=INK, lw=1.8, zorder=5)
ax.text(a - 5, 61080, "Price: higher high\n61,282 → 61,491", ha="right", fontsize=9.5, color=INK, fontweight="bold")
for key, price, txt in (("30 21:15", 57831.2, "Swing low 57,831\n30.11 21:15"), ("01 02:30", 59228.8, "15m swing low 59,229\n01.12 02:30")):
    i = at(key)
    ax.annotate(txt, xy=(i, price), xytext=(i + 3, price - 40), va="center", fontsize=9, color=INK,
                arrowprops=dict(arrowstyle="->", color=MUTED))

ax.set_ylim(57700, 61730)
ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
ax.set_title(f"BTCUSDT.P 15m, Berlin time. Pullback short plan, NOT triggered. Last {last:,.0f} (hollow candle is still forming).",
             loc="left", color=INK, fontsize=13)

rx.plot(range(n - 1), d.rsi.iloc[:-1], color=BLUE, lw=2)
for y in (70, 30): rx.axhline(y, color=MUTED, ls="--", lw=1)
rx.plot([a, b], d.rsi.iloc[[a, b]], color=INK, lw=1.8)
rx.text(a - 1, 84, "RSI: lower high 74.8 → 71.9 (bearish divergence)", ha="right", va="center", fontsize=9.5, color=INK, fontweight="bold")
rx.text(n - .5, d.rsi.iloc[-2], f"{d.rsi.iloc[-2]:.1f} (last closed)", va="center", fontsize=9.5, color=INK)
rx.set_ylim(20, 92); rx.set_yticks([30, 50, 70]); rx.set_ylabel("RSI(14)", color=MUTED)
ticks = [i for i in range(n) if t.iloc[i].minute == 0 and t.iloc[i].hour % 3 == 0]
rx.set_xticks(ticks, [t.iloc[i].strftime("%d.%m\n%H:%M") for i in ticks])
rx.set_xlim(-1, n + 39)
fig.savefig("charts/BTCUSDT_short_20261201.png", dpi=120, bbox_inches="tight", facecolor=BG)
print("last", last, t.iloc[-1])
