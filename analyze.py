import datetime as dt
import pandas as pd
from ta.indicators import *
from ta.patterns import pivots, engulfing

TZ = "Europe/Berlin"
STEP = {"1h": 60, "15m": 15, "5m": 5}
now = pd.Timestamp.now(tz="UTC")
D = {}
for tf, m in STEP.items():
    df = pd.read_csv(f"data/BTCUSDT_{tf}.csv", parse_dates=["datetime"])
    closed = df[df.datetime + pd.Timedelta(minutes=m) <= now].reset_index(drop=True)
    D[tf] = df
    t = lambda i: closed.datetime.iloc[i].tz_convert(TZ).strftime("%d.%m %H:%M")
    c = closed.close
    r = rsi(c); a = atr(closed); x, p, mi = adx(closed)
    print(f"\n===== {tf} | last closed {t(-1)} close {c.iloc[-1]} | live {df.close.iloc[-1]}")
    print(f"RSI {r.iloc[-1]:.1f} ATR {a.iloc[-1]:.1f} ADX {x.iloc[-1]:.1f} +DI {p.iloc[-1]:.1f} -DI {mi.iloc[-1]:.1f}")
    print("RSI last 10:", [(t(i)[6:], round(r.iloc[i], 1)) for i in range(-10, 0)])
    print("last 8 bars:")
    for i in range(-8, 0):
        b = closed.iloc[i]
        print(f"  {t(i)} O {b.open} H {b.high} L {b.low} C {b.close} V {b.volume:.0f} ({b.volume/closed.volume.iloc[i-20:i].mean():.2f}x)")
    if tf != "5m":
        mas = {f"EMA{n}": ema(c, n).iloc[-1] for n in (10, 20, 50, 200)}
        mas.update({f"SMA{n}": sma(c, n).iloc[-1] for n in (50, 100, 200)})
        print("MAs:", {k: round(v) for k, v in sorted(mas.items(), key=lambda kv: kv[1]) if v == v})
    pv = pivots(closed)
    print("pivots:")
    for i, k, pr in pv[-(24 if tf == "1h" else 16):]:
        print(f"  {k} {pr} @ {t(i)} RSI {r.iloc[i]:.1f}")
    print("engulfing (recent):")
    for e in [e for e in engulfing(closed) if e["i"] >= len(closed) - 24]:
        print(f"  {t(e['i'])} {e['side']} body/ATR {e['body_atr']:.2f} vol {e['vol_x']:.2f}x wicks {e['wicks']} RSI {e['rsi']:.1f} C {e['close']} L {e['low']} H {e['high']}")

h = D["1h"].set_index("datetime")
def ext(a, b, label):
    s = h.loc[a:b]
    if len(s):
        hi, lo = s.high.idxmax(), s.low.idxmin()
        f = lambda x: x.tz_convert(TZ).strftime("%d.%m %H:%M")
        print(f"{label}: H {s.high.max()} @ {f(hi)} | L {s.low.min()} @ {f(lo)}")
print()
today = now.normalize()
for k in (3, 2, 1, 0):
    d = today - pd.Timedelta(days=k)
    ext(d, d + pd.Timedelta(hours=23, minutes=59), f"UTC day {d.date()}")
ext(today, today + pd.Timedelta(hours=7, minutes=59), "Asia (01:00-09:00 Berlin)")
ext(today + pd.Timedelta(hours=8), now, "London so far")
ext(now - pd.Timedelta(days=13), now, "13 days")
