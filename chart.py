import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from ta.fibo import retracements, extensions, projection

main = (58188.7, 60978.3); big = (62180.0, 58188.7); local = (60631.4, 59200.1)
for n, s in (("1h up swing", main), ("1h down swing", big), ("15m down leg", local), ("15m up leg", (58730.0, 60631.4))):
    print(n, "retr", {k: round(v, 1) for k, v in retracements(*s).items()})
print("1h ext", {k: round(v, 1) for k, v in extensions(*main).items()})
print("3pt 58730->60631.4 from 59200.1", {k: round(v, 1) for k, v in projection(58730.0, 60631.4, 59200.1).items()})

d = pd.read_csv("data/BTCUSDT_15m.csv", parse_dates=["datetime"]).tail(120).reset_index(drop=True)
t = d.datetime.dt.tz_convert("Europe/Berlin")
fig, ax = plt.subplots(figsize=(16, 9))
for i, b in d.iterrows():
    col = "#26a69a" if b.close >= b.open else "#ef5350"
    ax.vlines(i, b.low, b.high, color=col, lw=1)
    ax.add_patch(plt.Rectangle((i - .35, min(b.open, b.close)), .7, max(abs(b.close - b.open), 4), color=col))
x = len(d) + 1
def line(y, label, color, ls="-", lw=1):
    ax.axhline(y, color=color, ls=ls, lw=lw)
    ax.text(x, y, f"{label} {y:,.0f}", va="center", fontsize=8, color=color)
for k, v in retracements(*main).items():
    line(v, f"1h {k}", "#777", ":")
line(60978.3, "PDH", "#000", "--"); line(58188.7, "PDL", "#000", "--")
line(60631.4, "Session high", "#8e24aa", "--"); line(58730.0, "Swing low 00:00", "#8e24aa", "--")
line(59200.1, "Today low", "#ff9800", "--")
line(60510.2, "YOUR TP", "green", lw=2); line(59378.6, "YOUR ENTRY", "blue", lw=2); line(59185.3, "YOUR STOP", "red", lw=2)
ax.axhspan(60180, 60215, color="green", alpha=.2)
ax.set_xlim(-1, len(d) + 17); ax.set_ylim(58000, 61150)
ticks = range(0, len(d), 12)
ax.set_xticks(list(ticks), [t.iloc[i].strftime("%d.%m\n%H:%M") for i in ticks])
ax.set_title("BTCUSDT.P 15m (Berlin time). Green band: primary target zone. Last candle is still forming.")
plt.tight_layout(); plt.savefig("charts/BTCUSDT_15m_long_20261130.png", dpi=130)
