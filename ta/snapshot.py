"""One market snapshot for /analyze: frames, reference levels, positioning and 24h scenario odds.

    .venv/bin/python -m ta.snapshot [--asof "YYYY-MM-DD HH:MM"]
"""
import argparse
import json
import sys
import urllib.request

import numpy as np
import pandas as pd

sys.path.insert(0, "data")

from ta.amd import history as history15  # noqa: E402
from ta.entry3 import history3  # noqa: E402
from ta.indicators import adx, atr, ema, rsi  # noqa: E402

TZ = "Europe/Berlin"
API = "https://api.bybit.com/v5/market/"


def frame(df):
    a, pdi, mdi = adx(df)
    return dict(close=float(df.close.iloc[-1]), rsi=round(float(rsi(df.close).iloc[-1]), 1),
                adx=round(float(a.iloc[-1])), plus_di=round(float(pdi.iloc[-1])),
                minus_di=round(float(mdi.iloc[-1])), atr=round(float(atr(df).iloc[-1])),
                **{f"ema{n}": round(float(ema(df.close, n).iloc[-1])) for n in (20, 50, 200)})


def resample(m15, rule, asof):
    d = m15.set_index("datetime").resample(rule).agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return d[d.index + pd.Timedelta(rule) <= asof].reset_index()


def high_low(df, start, end):
    g = df[(df.datetime >= start) & (df.datetime < end)]
    return dict(high=float(g.high.max()), low=float(g.low.min())) if len(g) else None


def scenarios(m15, asof, horizon=96):
    """Which edge of the last 24h goes first, from past moments with the same distances in ATR and trend."""
    a = atr(m15).values
    h1 = resample(m15, "1h", asof)
    e = ema(h1.close, 200)
    e.index = h1.datetime + pd.Timedelta(hours=1)
    up_trend = m15.close.values > e.reindex(m15.datetime + pd.Timedelta(minutes=15), method="ffill").values
    H, L, C = m15.high.values, m15.low.values, m15.close.values
    top, bottom, price = H[-horizon:].max(), L[-horizon:].min(), C[-1]
    du, dd = max(top - price, 0.1 * a[-1]) / a[-1], max(price - bottom, 0.1 * a[-1]) / a[-1]
    out = []
    for i in range(1000, len(m15) - horizon, 24):
        if up_trend[i] != up_trend[-1]:
            continue
        res = "flat"
        for j in range(i + 1, i + 1 + horizon):
            up, down = H[j] >= C[i] + du * a[i], L[j] <= C[i] - dd * a[i]
            if up or down:
                res = "flat" if up and down else "up" if up else "down"
                break
        out.append(res)
    n = len(out)
    return dict(up_level=float(top), down_level=float(bottom), trend="up" if up_trend[-1] else "down", n=n,
                up=round(100 * out.count("up") / n), down=round(100 * out.count("down") / n),
                flat=round(100 * out.count("flat") / n),
                random_walk_up=round(100 * float(dd / (du + dd))))


def public(path):
    with urllib.request.urlopen(API + path, timeout=20) as r:
        return json.load(r)["result"]["list"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", help="Berlin time, for replay; default now")
    args = ap.parse_args()
    asof = pd.Timestamp(args.asof, tz=TZ).tz_convert("UTC") if args.asof else pd.Timestamp.now(tz="UTC")
    m3, m15 = history3(asof), history15(asof)
    day = asof.floor("D")
    berlin_day = asof.tz_convert(TZ).normalize()
    at = lambda hhmm: (berlin_day + pd.Timedelta(f"{hhmm}:00")).tz_convert("UTC")
    out = dict(asof=asof.tz_convert(TZ).strftime("%d.%m %H:%M"),
               frames={"3m": frame(m3.iloc[-1500:].reset_index(drop=True)),
                       "15m": frame(m15.iloc[-3000:].reset_index(drop=True)),
                       "1h": frame(resample(m15.iloc[-8000:], "1h", asof)),
                       "4h": frame(resample(m15.iloc[-30000:], "4h", asof))},
               prev_day=high_low(m15, day - pd.Timedelta(days=1), day), today=high_low(m15, day, asof),
               asia=high_low(m15, at("01:00"), at("09:00")), london=high_low(m15, at("09:00"), at("15:30")),
               scenarios_24h=scenarios(m15, asof))
    if args.asof is None:
        oi = public("open-interest?category=linear&symbol=BTCUSDT&intervalTime=1h&limit=25")[::-1]
        tick = public("tickers?category=linear&symbol=BTCUSDT")[0]
        out["open_interest"] = dict(day_ago=round(float(oi[0]["openInterest"])), now=round(float(oi[-1]["openInterest"])))
        out["funding"] = float(tick["fundingRate"])
        out["last_price"] = float(tick["lastPrice"])
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
