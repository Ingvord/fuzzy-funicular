"""The user's RSI-alert entry, exactly as described on 2026-12-08. Written for longs; shorts run on
mirrored prices. No tuned parameters beyond the user's own words.

1. Trend: price against the 1h EMA 200 (the morning 1h/4h look).
2. Alert: 15m RSI(14) of the bar in progress (like the TradingView alert in Telegram) goes below the
   threshold: downtrend long < 30 / short > 60, uptrend long < 40 / short > 70.
3. After the alert, watch 15m and 3m: the first closed bullish body engulfing (on either) is the signal.
   The alert goes out when RSI returns to 50 without a signal (the one assumption here).
4. Limit at half the body of the consumed candle. Stop at today's extreme (else yesterday's).
5. Target: the nearest unfilled 15m imbalance beyond the entry (far edge; near edge = partial).
   Under 2R net of fees: not a trade.
The order lives until it fills, or until price reaches the target or the stop first.

    .venv/bin/python -m ta.entry3 scan [--asof "YYYY-MM-DD HH:MM"]
    .venv/bin/python -m ta.entry3 backtest
"""
import argparse
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "data")

from ta.amd import history as history15, net_r  # noqa: E402
from ta.indicators import ema, rma, rsi  # noqa: E402
from ta.wave5 import fetch_paced, mirror  # noqa: E402

TZ = "Europe/Berlin"
HIST3 = "data/hist_BTCUSDT_3m.csv"
FEE_LIMIT, FEE_MARKET = 0.00036, 0.001
THR_WITH, THR_AGAINST, RESET = 40, 30, 50
MIN_R = 2.0


def history3(asof):
    """3m bars since 2025, cached, strictly closed before `asof`."""
    bar = pd.Timedelta(minutes=3)
    now = asof.tz_convert(None).to_pydatetime()
    if os.path.exists(HIST3):
        h = pd.read_csv(HIST3, parse_dates=["datetime"])
        last = h.datetime.iloc[-1]
        if asof - last >= 2 * bar:
            more = fetch_paced("3", last.tz_convert(None).to_pydatetime(), now, 2)
            h = pd.concat([h.iloc[:-1], more]).drop_duplicates("datetime", keep="last")
            h = h.sort_values("datetime").reset_index(drop=True)
            h.to_csv(HIST3, index=False)
    else:
        h = fetch_paced("3", dt.datetime(2025, 1, 1), now, 2)
        h.to_csv(HIST3, index=False)
    return h[h.datetime + bar <= asof].reset_index(drop=True)


def engulf_up(O, C, j):
    """Closed bullish body engulfing at bar j (perp bars open at the prior close: 0.5 tolerance)."""
    return (C[j - 1] < O[j - 1] and C[j] > O[j] and C[j] >= O[j - 1] - 0.5
            and O[j] <= C[j - 1] + 0.5 and C[j] - O[j] > O[j - 1] - C[j - 1])


class Market:
    def __init__(self, m3, m15):
        self.t3 = m3.datetime
        self.O, self.H, self.L, self.C = (m3[c].values.astype(float) for c in ("open", "high", "low", "close"))
        self.n = len(m3)
        self.O15, self.H15, self.L15, self.C15 = (m15[c].values.astype(float) for c in ("open", "high", "low", "close"))
        close3 = (m3.datetime + pd.Timedelta(minutes=3)).values
        close15 = (m15.datetime + pd.Timedelta(minutes=15)).values
        self.i15 = np.searchsorted(close15, close3, side="right") - 1      # last closed 15m bar
        self.end15 = np.isin(close3, close15)                              # this 3m close also closes a 15m bar
        # live 15m RSI at every 3m close: Wilder state of the last closed 15m bar plus the bar in progress
        d = pd.Series(self.C15).diff()
        ag, al = rma(d.clip(lower=0), 14).values, rma((-d).clip(lower=0), 14).values
        k = np.clip(self.i15, 0, None)
        delta = self.C - self.C15[k]
        g, lo = np.clip(delta, 0, None), np.clip(-delta, 0, None)
        prev = np.clip(k - 1, 0, None)
        live = np.where(self.end15, 100 - 100 / (1 + ag[k] / al[k]),
                        100 - 100 / (1 + (ag[k] * 13 + g) / 14 / ((al[k] * 13 + lo) / 14)))
        self.R = live
        self.R15 = rsi(m15.close).values
        h1 = m15.set_index("datetime").close.resample("1h").last().dropna()
        e = ema(h1, 200)
        e.index = e.index + pd.Timedelta(hours=1)
        self.e200 = e.reindex(pd.to_datetime(close3, utc=True), method="ffill").values
        self.up = self.C > self.e200
        self.thr = np.where(self.up, THR_WITH, THR_AGAINST)
        day = m3.datetime.dt.floor("D")
        self.day_low = m3.groupby(day).low.cummin().values
        self.prev_low = day.map(m3.groupby(day).low.min().shift()).values

    def imbalance(self, k, price):
        """Nearest unfilled bearish 15m gap above `price` known at 15m bar k: (near, far)."""
        H, L = self.H15, self.L15
        best, high_after = None, -np.inf
        for i in range(k - 1, 0, -1):
            high_after = max(high_after, H[i + 1]) if i + 1 <= k else high_after
            lo, hi = H[i + 1], L[i - 1]
            if hi > lo:
                top_left = max(lo, max(H[i + 2:k + 1], default=lo))
                if top_left < hi and hi > price and (best is None or lo < best[0]):
                    best = (max(lo, price), hi)
        return best

    def signals(self):
        """Yield plans: alert -> first engulfing (3m, or 15m when a 15m bar closes)."""
        armed = False
        alert_at = None
        for j in range(1, self.n):
            if np.isnan(self.R[j]) or np.isnan(self.e200[j]):
                continue
            if self.R[j] < self.thr[j]:
                if not armed:
                    alert_at = j
                armed = True
            elif self.R[j] >= RESET:
                armed = False
            if not armed:
                continue
            on15 = self.end15[j] and self.i15[j] >= 1 and engulf_up(self.O15, self.C15, self.i15[j])
            if not (engulf_up(self.O, self.C, j) or on15):
                continue
            armed = False
            if on15:
                k = self.i15[j]
                cons_o, cons_c, frame = self.O15[k - 1], self.C15[k - 1], "15m"
            else:
                cons_o, cons_c, frame = self.O[j - 1], self.C[j - 1], "3m"
            entry = (cons_o + cons_c) / 2
            stop = self.day_low[j] if self.day_low[j] < entry else self.prev_low[j]
            zone = self.imbalance(self.i15[j], entry)
            yield dict(j=j, alert=alert_at, frame=frame, entry=entry, stop=stop,
                       target=zone[1] if zone else None, partial=zone[0] if zone else None)

    def follow(self, p, end):
        j = p["j"]
        fill = None
        for i in range(j + 1, end + 1):
            if self.L[i] <= p["entry"]:
                fill = i
                break
            if p["target"] and self.H[i] >= p["target"]:
                return "ушла без налива", i, None
        if fill is None:
            return "ждёт налива", end, None
        if self.L[fill] <= p["stop"]:
            return "стоп", fill, fill
        for i in range(fill + 1, end + 1):
            if self.L[i] <= p["stop"]:
                return "стоп", i, fill
            if self.H[i] >= p["target"]:
                return "цель", i, fill
        return "открыта", end, fill


def sides(m3, m15):
    k = float(round(2 * m15.high.max()))
    return k, {"long": (1, Market(m3, m15)), "short": (-1, Market(mirror(m3, k), mirror(m15, k)))}


def backtest(m, k, sign):
    real = (lambda x: x) if sign == 1 else (lambda x: k - x)
    busy, rows, signals, tradable = -1, [], 0, 0
    for p in m.signals():
        signals += 1
        if p["j"] <= busy or p["target"] is None or p["stop"] >= p["entry"]:
            continue
        e, s, t = real(p["entry"]), real(p["stop"]), real(p["target"])
        r = net_r(e, s, t)
        if r < MIN_R:
            continue
        tradable += 1
        status, end, fill = m.follow(p, m.n - 1)
        if status in ("ждёт налива", "открыта"):
            continue
        busy = end
        if fill is None:
            continue
        ex = t if status == "цель" else s
        fee = FEE_LIMIT if status == "цель" else FEE_MARKET
        risk = abs(s - e) + FEE_LIMIT * e + FEE_MARKET * s
        pnl = (ex - e) * sign - FEE_LIMIT * e - fee * ex
        rows.append(dict(r=r, hit=status == "цель", net=pnl / risk, rw=abs(e - s) / abs(t - s),
                         hours=(end - fill) * 3 / 60))
    if not rows:
        return dict(signals=signals, tradable=tradable, n=0)
    net = np.array([x["net"] for x in rows])
    h = len(net) // 2
    return dict(signals=signals, tradable=tradable, n=len(rows),
                target_pct=round(100 * float(np.mean([x["hit"] for x in rows]))),
                random_walk=round(100 * float(np.mean([x["rw"] for x in rows]))),
                avg_r_planned=round(float(np.mean([x["r"] for x in rows])), 1),
                avg_net_r=round(float(net.mean()), 2), halves=[round(float(net[:h].mean()), 2), round(float(net[h:].mean()), 2)],
                hours_p25_50_75=[round(float(x), 1) for x in np.percentile([x["hours"] for x in rows], [25, 50, 75])])


def scan(m, k, sign):
    real = (lambda x: x) if sign == 1 else (lambda x: k - x)
    rr = lambda x: round(float(real(x)), 1)
    rv = lambda v: round(float(v if sign == 1 else 100 - v), 1)
    when = lambda j: m.t3.iloc[j].tz_convert(TZ).strftime("%d.%m %H:%M")
    end = m.n - 1
    out = dict(trend="по тренду" if m.up[end] else "против тренда", rsi15_live=rv(m.R[end]),
               threshold=int(m.thr[end] if sign == 1 else 100 - m.thr[end]))
    plans = [p for p in m.signals() if p["j"] >= end - 200]
    if not plans:
        out["signal"] = None
        return out
    p = plans[-1]
    status, i, fill = m.follow(p, end)
    sig = dict(alert=when(p["alert"]), candle=when(p["j"]), frame=p["frame"], entry=rr(p["entry"]),
               stop=rr(p["stop"]), status=status, filled_at=when(fill) if fill is not None else None)
    if p["target"] and p["stop"] < p["entry"]:
        sig.update(target=rr(p["target"]), partial=rr(p["partial"]),
                   net_r=round(net_r(real(p["entry"]), real(p["stop"]), real(p["target"])), 1))
        sig["tradable"] = bool(sig["net_r"] >= MIN_R)
    out["signal"] = sig
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "backtest"])
    ap.add_argument("--asof", help="Berlin time, for replay; default now")
    args = ap.parse_args()
    asof = pd.Timestamp(args.asof, tz=TZ).tz_convert("UTC") if args.asof else pd.Timestamp.now(tz="UTC")
    m3, m15 = history3(asof), history15(asof)
    if args.cmd == "backtest":
        k, s = sides(m3, m15)
        for name, (sign, m) in s.items():
            print(name, json.dumps(backtest(m, k, sign), ensure_ascii=False))
        return
    m3, m15 = m3.iloc[-20000:].reset_index(drop=True), m15[m15.datetime >= m3.datetime.iloc[-20000]].reset_index(drop=True)
    k, s = sides(m3, m15)
    out = dict(asof=(m3.datetime.iloc[-1] + pd.Timedelta(minutes=3)).tz_convert(TZ).strftime("%d.%m %H:%M"),
               price=float(m3.close.iloc[-1]))
    for name, (sign, m) in s.items():
        out[name] = scan(m, k, sign)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
