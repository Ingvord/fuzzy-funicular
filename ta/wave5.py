"""Find the end of a 5th wave and keep revising the hypothesis, bar by bar.

All logic assumes a rising impulse (we look for a short). A falling impulse (we look for a long)
is handled by mirroring prices: p' = K - p, with high and low swapped.

    .venv/bin/python -m ta.wave5 new      [--direction up|down] [--asof "2026-12-07 11:45"]
    .venv/bin/python -m ta.wave5 update   [--asof ...]
    .venv/bin/python -m ta.wave5 reset
"""
import argparse
import datetime as dt
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "data"))
from bybit import get_bybit_data  # noqa: E402
from ta.indicators import atr, ema  # noqa: E402

TZ = "Europe/Berlin"
STATE = "charts/wave5_state.json"
HIST = "data/hist_BTCUSDT_1h.csv"
FEE_LIMIT, FEE_MARKET = 0.00036, 0.001
LOOKBACK_H = 120            # the impulse starts at the extreme of the last 5 days
STOP_ATR = 0.45             # stop of option B beyond the extreme, in 15m ATR
MAX_MOVES = 3
MIN_RETR = 0.2              # waves 2 and 4 must give back at least this share of the wave before
BAR = pd.Timedelta(minutes=15)


# ---------------------------------------------------------------- data helpers
def mirror(df, k):
    out = df.copy()
    out["open"], out["close"] = k - df.open, k - df.close
    out["high"], out["low"] = k - df.low, k - df.high
    return out


def hourly(m15):
    g = m15.set_index("datetime").resample("1h")
    return g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index()


def zigzag(df, threshold):
    """Confirmed pivots after the first bar (assumed a low) plus the running extreme."""
    h, l = df.high.values, df.low.values
    piv, up, ext = [], True, 0
    for i in range(1, len(df)):
        if up:
            if h[i] > h[ext]:
                ext = i
            elif h[ext] - l[i] > threshold:
                piv.append((ext, h[ext], "H"))
                up, ext = False, i
        else:
            if l[i] < l[ext]:
                ext = i
            elif h[i] - l[ext] > threshold:
                piv.append((ext, l[ext], "L"))
                up, ext = True, i
    return piv, (ext, h[ext] if up else l[ext], "H" if up else "L")


def ts(t):
    return int(pd.Timestamp(t).timestamp())


# ---------------------------------------------------------------- wave counting
def check_rules(p):
    """Mandatory rules for points p0..p5 (prices, rising impulse). Returns the broken ones."""
    w1, w3, w5 = p[1] - p[0], p[3] - p[2], p[5] - p[4]
    bad = []
    if p[2] <= p[0]:
        bad.append("волна 2 зашла за начало волны 1")
    if p[4] <= p[1]:
        bad.append("волна 4 зашла на территорию волны 1")
    if p[5] <= p[3]:
        bad.append("волна 5 не обновила экстремум волны 3")
    if w3 < min(w1, w5):
        bad.append("волна 3 самая короткая")
    return bad


def quality(p):
    w1, w3, w5 = p[1] - p[0], p[3] - p[2], p[5] - p[4]
    r2, r4 = (p[1] - p[2]) / w1, (p[3] - p[4]) / w3
    return dict(retr2=round(r2, 2), retr4=round(r4, 2), alternation=abs(r2 - r4) >= 0.15,
                w5_to_w1=round(w5 / w1, 2), w5_zone=0.55 <= w5 / w1 <= 1.1)


def count(df, anchor, atr_unit):
    """Best count starting at bar `anchor`. Returns dict(wave=5|3, pts=[(time, price)]) or None."""
    d = df.iloc[anchor:].reset_index(drop=True)
    if len(d) < 6:
        return None
    best, best_score = None, -1.0
    for k in (1.0, 1.5, 2.0, 2.5, 3.0):
        piv, ext = zigzag(d, k * atr_unit)
        p0 = (d.datetime.iloc[0], d.low.iloc[0])
        pts = [p0] + [(d.datetime.iloc[i], p) for i, p, _ in piv]
        if len(piv) >= 4:
            # p5 is the highest high after p4, even if price already pulled back from it
            p4i = piv[3][0]
            if len(piv) > 5:
                continue
            tail = d.iloc[p4i + 1:]
            if tail.empty:
                continue
            j = tail.high.idxmax()
            six = pts[:5] + [(d.datetime.iloc[j], d.high.iloc[j])]
            prices = [p for _, p in six]
            q = quality(prices) if not check_rules(prices) else None
            if not q or min(q["retr2"], q["retr4"]) < MIN_RETR:
                continue
            score = 3 + q["alternation"] + q["w5_zone"]
            cand = dict(wave=5, pts=six, k=k)
        elif len(piv) >= 2:
            tail = d.iloc[piv[1][0] + 1:]
            if tail.empty:
                continue
            j = tail.high.idxmax()
            p1, p2, top = piv[0][1], piv[1][1], d.high.iloc[j]
            if p2 <= p0[1] or top <= p1:
                continue
            cand = dict(wave=3, pts=pts[:3] + [(d.datetime.iloc[j], top)], k=k)
            score = 1.0
        else:
            continue
        if score > best_score:
            best, best_score = cand, score
    return best


def detect(m15):
    """Main count on 1h from the lowest low of the lookback, or None."""
    h1 = hourly(m15)
    if len(h1) < 20:
        return None
    window = h1.iloc[-LOOKBACK_H:]
    anchor = int(window.low.idxmin())
    unit = float(atr(h1).iloc[-LOOKBACK_H:].median())
    c = count(h1, anchor, unit)
    if not c:
        return None
    c["unit"] = unit
    return c


def segment(m15, start_time, top_time):
    """15m bars of the last segment, from its low near start_time up to the top."""
    seg = m15[(m15.datetime >= start_time) & (m15.datetime <= top_time)]
    if len(seg) < 4:
        return None
    return seg.loc[seg.iloc[:8].low.idxmin():].reset_index(drop=True)


def trigger_level(m15, start_time, top_time, atr15):
    """Low of the last meaningful pullback before the top (subwave 4): a 15m close below confirms the end."""
    seg = segment(m15, start_time, top_time)
    if seg is None:
        return None
    start, top = float(seg.low.iloc[0]), float(seg.high.max())
    floor = top - 0.5 * (top - start)          # a low from the early part of the segment is not subwave 4
    for k in (1.5, 1.0):
        piv, _ = zigzag(seg, k * atr15)
        lows = [p for _, p, kind in piv if kind == "L" and p >= floor]
        if lows:
            return float(lows[-1])
    return float(top - 0.236 * (top - start))


def subwaves(m15, start_time, top_time, trigger, atr15):
    """Label 1-5 inside the last segment: 4 is the trigger low, 2 the deepest valid pullback before it."""
    seg = segment(m15, start_time, top_time)
    if seg is None or trigger is None:
        return None
    piv, _ = zigzag(seg, 1.0 * atr15)
    i4 = next((n for n in range(len(piv) - 1, 0, -1) if piv[n][2] == "L" and abs(piv[n][1] - trigger) < 1), None)
    if i4 is None:
        return None
    p0, p5 = seg.low.iloc[0], seg.high.iloc[-1]
    best = None
    for n in range(0, i4 - 2, 2):
        (i1, p1, _), (i2, p2, _) = piv[n], piv[n + 1]
        (i3, p3, _), (j4, p4, _) = piv[i4 - 1], piv[i4]
        pts = [p0, p1, p2, p3, p4, p5]
        distinct = p1 - p0 >= 2 * atr15 and p1 - p2 >= MIN_RETR * (p1 - p0)
        if distinct and not check_rules(pts) and (best is None or p1 - p2 > best[0]):
            best = (p1 - p2, [(0, p0), (i1, p1), (i2, p2), (i3, p3), (j4, p4), (len(seg) - 1, p5)])
    return [(seg.datetime.iloc[i], v) for i, v in best[1]] if best else None


# ---------------------------------------------------------------- hypothesis state machine
def log(st, t, text):
    st["log"].append(dict(t=ts(t), text=text))


def new_hypothesis(m15, st, t, why):
    c = detect(m15)
    if not c:
        return False
    pts = [[ts(a), float(b)] for a, b in c["pts"]]
    st.update(wave=c["wave"], pts=pts, unit=c["unit"], stage="candidate", moves=0,
              trade_b=None, trigger=None, cancel=None)
    if c["wave"] == 5:
        p = [x[1] for x in pts]
        w1, w3 = p[1] - p[0], p[3] - p[2]
        cancel = p[4] + w1
        if p[5] >= cancel:
            cancel = p[4] + max(w3, 1.618 * w1)
        st["cancel"] = float(cancel)
    log(st, t, f"новая гипотеза: главный импульс на волне {c['wave']} ({why})")
    return True


def top_of(st):
    return st["pts"][-1][1]


def step(m15, st):
    """Advance the hypothesis by the last closed 15m bar of m15."""
    bar, prev = m15.iloc[-1], m15.iloc[-2]
    t = bar.datetime
    if not st.get("pts"):
        new_hypothesis(m15, st, t, "первый поиск")
        return
    a15 = float(atr(m15.iloc[-60:]).iloc[-1])
    top, wave = top_of(st), st["wave"]
    p = [x[1] for x in st["pts"]]
    hour_closed = (t + BAR).minute == 0

    # trade B bookkeeping: record a stop-out or a hit target, never rewrite it
    tb = st.get("trade_b")
    if tb and tb["status"] == "open":
        if bar.high >= tb["stop"]:
            tb["status"] = "stopped"
            log(st, t, "вариант B выбит стопом")
        elif bar.low <= tb["target"]:
            tb["status"] = "done"
            log(st, t, "вариант B дошёл до цели")

    # 1) the count dies
    if wave == 5 and st["cancel"] and hour_closed and bar.close > st["cancel"]:
        log(st, t, "счёт отменён: 1h закрылся за уровнем отмены, это растянутая волна")
        st["pts"] = None
        new_hypothesis(m15, st, t, "перемаркировка после отмены")
        return
    if st["stage"] == "abc":
        c = detect(m15) if hour_closed else None
        if bar.high > top or bar.low < p[0] or (c and c["wave"] == 5):
            st["pts"] = None
            new_hypothesis(m15, st, t, "после A-B-C появилась новая структура")
        return
    if wave == 3 and bar.low <= p[2]:
        log(st, t, "счёт отменён: цена ушла за точку 2")
        st["pts"] = None
        new_hypothesis(m15, st, t, "перемаркировка после отмены")
        return
    # overlap only means something once wave 3 has outgrown wave 1
    if wave == 3 and top - p[2] >= p[1] - p[0] and bar.low <= p[1]:
        st["stage"] = "abc"
        log(st, t, "не импульс: волна 4 зашла на волну 1, читаем как A-B-C, входов по счёту нет")
        return
    # a 1h pivot may have formed that turns the wave-3 reading into a full count
    if wave == 3 and hour_closed and st["stage"] == "candidate":
        c = detect(m15)
        if c and c["wave"] == 5 and c["pts"][-1][1] >= top and ts(c["pts"][0][0]) == st["pts"][0][0]:
            st["pts"] = None
            new_hypothesis(m15, st, t, "сформировались волны 3 и 4")
            return

    # 2) new extreme
    if bar.high > top:
        since_top = m15[m15.datetime > pd.Timestamp(st["pts"][-1][0], unit="s", tz="UTC") + pd.Timedelta(minutes=45)]
        since_top = since_top.iloc[:-1]
        depth = top - since_top.low.min() if len(since_top) else 0.0
        if wave == 3 and depth >= max(1.5 * st["unit"], MIN_RETR * (top - p[2])) and since_top.low.min() > p[1]:
            low_i = since_top.low.idxmin()
            st["pts"] = st["pts"] + [[ts(since_top.datetime.loc[low_i]), float(since_top.low.loc[low_i])],
                                     [ts(t), float(bar.high)]]
            q = [x[1] for x in st["pts"]]
            st.update(wave=5, stage="candidate", moves=0, trigger=None,
                      cancel=float(q[4] + max(q[1] - q[0], 0.618 * (q[3] - q[0]))))
            log(st, t, "коррекция была волной 4, главный импульс перешёл в волну 5")
            return
        if st["stage"] in ("signal", "confirmed"):
            # only a called end that failed counts; a correction that paid is not a failure
            failed = not st.get("trade_b") or st["trade_b"]["status"] != "done"
            st["moves"] += int(failed)
            log(st, t, f"точка {wave} перенесена " +
                (f"(ложных концов: {st['moves']})" if failed else "(после отработанной коррекции)"))
            st["log"][-1]["move"] = [top, float(bar.high)]
            st["stage"], st["trigger"] = "candidate", None
            if failed and st["moves"] == MAX_MOVES:
                log(st, t, "три ложных конца: счёт не читается, ждём")
        st["pts"][-1] = [ts(t), float(bar.high)]
        top = float(bar.high)          # the same bar may still be the reversal bar
        p[-1] = top

    # 3) signal: a closed bearish engulfing right at the extreme
    top_time = pd.Timestamp(st["pts"][-1][0], unit="s", tz="UTC")
    start = pd.Timestamp(st["pts"][-2][0], unit="s", tz="UTC")
    unreadable = st["moves"] >= MAX_MOVES
    if st["stage"] == "candidate":
        engulf = (prev.close > prev.open and bar.close < bar.open and bar.open >= prev.close - 0.5
                  and bar.close <= prev.open + 0.5 and bar.open - bar.close > prev.close - prev.open)
        near_top = m15.high.iloc[-3:].max() >= top - 1e-9
        valid_wave = wave == 5 or top - p[2] >= p[1] - p[0]
        if engulf and near_top and valid_wave:
            st["trigger"] = trigger_level(m15, start, max(top_time, t - 8 * BAR), a15)
            st["stage"] = "signal"
            entry, stop = float(bar.close), float(top + STOP_ATR * a15)
            low = st["trigger"]
            target = float(min(low if low else entry, top - 0.382 * (top - p[-2])))
            if not unreadable and (not st.get("trade_b") or st["trade_b"]["status"] != "open"):
                st["trade_b"] = dict(entry=entry, stop=stop, target=target, status="open")
            log(st, t, "сигнал: 15m свеча поглотила предыдущую у экстремума")

    # 4) confirmation
    if st["stage"] == "signal" and st["trigger"] and bar.close < st["trigger"]:
        top_time = pd.Timestamp(st["pts"][-1][0], unit="s", tz="UTC")
        # in wave 5 a break only confirms the end if five subwaves are visible inside it
        if wave == 5 and not subwaves(m15, start, top_time, st["trigger"], a15):
            if st.get("early_break") != st["pts"][-1][0]:
                st["early_break"] = st["pts"][-1][0]
                log(st, t, "пробой триггера, но пяти подволн внутри не видно: конец не подтверждён")
        else:
            st["stage"] = "confirmed"
            log(st, t, "подтверждено: 15m закрытие за подволной 4")


def run(m15, st, since=None, snapshots=None):
    """Feed closed bars one by one. `snapshots` collects (index, state) on every new log entry."""
    st.setdefault("log", [])
    start = 60 if since is None else int((m15.datetime <= since).sum())
    for i in range(max(start, 60), len(m15)):
        n = len(st["log"])
        step(m15.iloc[max(0, i - 700): i + 1].reset_index(drop=True), st)
        if snapshots is not None and len(st["log"]) > n:
            snapshots.append((i, json.loads(json.dumps(st))))
    if len(m15):
        st["last_bar"] = ts(m15.datetime.iloc[-1])
    return st


# ---------------------------------------------------------------- options A and B
def net_r(entry, stop, target):
    risk = stop - entry + FEE_LIMIT * entry + FEE_MARKET * stop
    reward = entry - target - FEE_LIMIT * (entry + target)
    return reward / risk


def options(st, price, a15, k=0.0, sign=1):
    """Levels and net R. `k`/`sign` map mirrored prices back for the fee arithmetic."""
    real = lambda x: x if sign == 1 else k - x
    r = lambda e, s, t: round(net_r(e, s, t) if sign == 1 else
                              (real(t) - real(e) - FEE_LIMIT * (real(e) + real(t))) /
                              (real(e) - real(s) + FEE_LIMIT * real(e) + FEE_MARKET * real(s)), 1)
    out = {}
    if not st.get("pts") or st["stage"] == "abc" or st["moves"] >= MAX_MOVES:
        return out
    p = [x[1] for x in st["pts"]]
    top, seg_start = p[-1], p[-2]
    if st["wave"] == 5:
        imp = top - p[0]
        entry = max(price, st["trigger"] or price)
        out["A"] = dict(ready=st["stage"] == "confirmed", entry=entry, stop=st["cancel"],
                        targets=[top - 0.5 * imp, top - 0.618 * imp])
    tb = st.get("trade_b")
    if tb and tb["status"] != "open":
        out["B"] = dict(ready=False, status=tb["status"])
    else:
        entry = tb["entry"] if tb else price
        stop = tb["stop"] if tb else top + STOP_ATR * a15
        first = st["trigger"] or top - 0.236 * (top - seg_start)
        out["B"] = dict(ready=st["stage"] in ("signal", "confirmed"), entry=entry, stop=stop,
                        targets=[first, top - 0.382 * (top - seg_start)])
    for o in out.values():
        if "targets" in o:
            o["targets"] = sorted(set(o["targets"]), reverse=True)
            o["net_r"] = [r(o["entry"], o["stop"], t) for t in o["targets"]]
    return out


# ---------------------------------------------------------------- analogs
def fetch_paced(interval, start, end, chunk_days):
    frames, a = [], start
    while a < end:
        b = min(a + dt.timedelta(days=chunk_days), end)
        for attempt in range(5):
            try:
                frames.append(get_bybit_data("BTCUSDT", start_date=a, end_date=b, interval=interval))
                break
            except RuntimeError:
                time.sleep(5 * (attempt + 1))
        a = b
        time.sleep(0.2)
    return pd.concat(frames).drop_duplicates("datetime").sort_values("datetime").reset_index(drop=True)


def history(asof):
    """1h history strictly before asof (cached)."""
    if os.path.exists(HIST):
        h = pd.read_csv(HIST, parse_dates=["datetime"])
    else:
        h = fetch_paced("60", dt.datetime(2020, 4, 1), asof.tz_convert(None).to_pydatetime(), 40)
        h.to_csv(HIST, index=False)
    last = h.datetime.iloc[-1]
    if asof - last > pd.Timedelta(hours=48):
        more = fetch_paced("60", last.tz_convert(None).to_pydatetime(), asof.tz_convert(None).to_pydatetime(), 40)
        h = pd.concat([h, more]).drop_duplicates("datetime").reset_index(drop=True)
        h.to_csv(HIST, index=False)
    return h[h.datetime + pd.Timedelta(hours=1) <= asof].reset_index(drop=True)


def analog_events(h, k, retrace):
    """Completed 5-wave moves on 1h, taken at the first bar that pulled back `retrace` of the impulse."""
    H, L, C, A = h.high.values, h.low.values, h.close.values, atr(h).values
    piv, up, ext, used, out = [], True, 0, None, []
    for i in range(200, len(h) - 1):
        if up:
            if H[i] > H[ext]:
                ext = i
            elif H[ext] - L[i] > k * A[i]:
                piv.append((ext, H[ext]))
                up, ext = False, i
        else:
            if L[i] < L[ext]:
                ext = i
            elif H[i] - L[ext] > k * A[i]:
                piv.append((ext, L[ext]))
                up, ext = True, i
        # the top may already be a confirmed pivot by the time price has pulled back far enough
        if len(piv) < (5 if up else 6):
            continue
        base = piv[-5:] if up else piv[-6:-1]
        p = [v for _, v in base]
        i4 = base[-1][0]
        top = H[i4: i + 1].max()
        if used == i4 or check_rules(p + [top]):
            continue
        if (top - C[i]) / (top - p[0]) >= retrace and C[i] < C[i - 1]:
            used = i4
            out.append((i, p, top))
    return out


def analogs(h, retrace, stop_frac, target_fracs, horizon=168):
    """Per zigzag threshold: reversal/continuation/flat in 48h and target-before-stop odds.

    stop_frac is the distance above the top and target_fracs below it, both as a share of the impulse.
    A target_frac of None means the wave-4 low."""
    H, L, C = h.high.values, h.low.values, h.close.values
    rows = []
    for k in (1.5, 2.0, 2.5):
        ev = analog_events(h, k, retrace)
        n = len(ev)
        row = dict(zigzag=k, n=n, targets=[], scenarios=None)
        if not n:
            rows.append(row)
            continue
        sc = dict(reversal=0, continuation=0, flat=0)
        for i, p, top in ev:
            imp, key = top - p[0], "flat"
            for j in range(i + 1, min(i + 49, len(h))):
                if C[j] > top + 0.123 * imp:
                    key = "continuation"
                    break
                if C[j] < p[4]:
                    key = "reversal"
                    break
            sc[key] += 1
        row["scenarios"] = {a: round(100 * b / n) for a, b in sc.items()}
        for frac in target_fracs:
            win = lose = 0
            hours, walk = [], []
            for i, p, top in ev:
                imp = top - p[0]
                stop = top + stop_frac * imp
                target = p[4] if frac is None else top - frac * imp
                if target < C[i] < stop:
                    walk.append((stop - C[i]) / (stop - target))
                for j in range(i + 1, min(i + 1 + horizon, len(h))):
                    if H[j] >= stop:
                        lose += 1
                        break
                    if L[j] <= target:
                        win += 1
                        hours.append(j - i)
                        break
            row["targets"].append(dict(
                frac=frac, target_first=round(100 * win / n), stop_first=round(100 * lose / n),
                random_walk=round(100 * float(np.mean(walk))) if walk else None,
                hours_p25_50_75=[int(x) for x in np.percentile(hours, [25, 50, 75])] if hours else None))
        rows.append(row)
    return rows


# ---------------------------------------------------------------- CLI
def load_recent(asof):
    start = (asof - pd.Timedelta(days=9)).tz_convert(None).to_pydatetime()
    d = get_bybit_data("BTCUSDT", start_date=start, end_date=asof.tz_convert(None).to_pydatetime(), interval="15")
    return d[d.datetime + BAR <= asof].reset_index(drop=True)


def pick_direction(m15, k):
    best = None
    for name, df in (("up", m15), ("down", mirror(m15, k))):
        c = detect(df)
        if c:
            key = (c["wave"], c["pts"][-1][0])
            if not best or key > best[0]:
                best = (key, name)
    return best[1] if best else "up"


def describe(entry, real):
    """Log text with mirrored prices mapped back to the real ones."""
    if "move" not in entry:
        return entry["text"]
    old, new = (real(v) for v in entry["move"])
    head, tail = entry["text"].split(" (", 1)
    return f"{head}: {old:.0f} -> {new:.0f} ({tail}"


def report(m15_real, st, new_from, with_analogs=True, asof=None):
    k, sign = st["K"], 1 if st["direction"] == "up" else -1
    view = m15_real if sign == 1 else mirror(m15_real, k)
    real = lambda x: round(float(x if sign == 1 else k - x), 1)
    berlin = lambda s: pd.Timestamp(s, unit="s", tz="UTC").tz_convert(TZ).strftime("%d.%m %H:%M")
    price, a15 = float(view.close.iloc[-1]), float(atr(view.iloc[-60:]).iloc[-1])
    out = dict(asof=berlin(ts(view.datetime.iloc[-1] + BAR)), price=real(price), atr15=round(a15),
               looking_for="short" if sign == 1 else "long",
               changes=[dict(t=berlin(e["t"] + 900), text=describe(e, real)) for e in st["log"][new_from:]])
    if not st.get("pts"):
        out["stage"] = "нет читаемого импульса"
        return out
    p = [x[1] for x in st["pts"]]
    out.update(stage=st["stage"], wave=st["wave"], moves=st["moves"],
               main=[dict(time=a, berlin=berlin(a), price=real(b)) for a, b in st["pts"]],
               trigger=real(st["trigger"]) if st.get("trigger") else None,
               cancel=real(st["cancel"]) if st.get("cancel") else None)
    start = pd.Timestamp(st["pts"][-2][0], unit="s", tz="UTC")
    top_time = pd.Timestamp(st["pts"][-1][0], unit="s", tz="UTC")
    trig = st.get("trigger") or trigger_level(view, start, top_time, a15)
    sub = subwaves(view, start, top_time, trig, a15)
    out["sub"] = [dict(time=ts(a), berlin=berlin(ts(a)), price=real(b)) for a, b in sub] if sub else None
    if st["wave"] == 5:
        out["quality"] = quality(p)
    opts = options(st, price, a15, k, sign)
    for o in opts.values():
        for key in ("entry", "stop"):
            if key in o:
                o[key] = real(o[key])
        if "targets" in o:
            o["targets"] = [real(t) for t in o["targets"]]
    out["options"] = opts
    if st["wave"] == 5 and with_analogs:
        h = history(asof)
        h = h if sign == 1 else mirror(h, k)
        imp = p[-1] - p[0]
        retrace = max((p[-1] - price) / imp, 0.02)
        stop_frac = (st["cancel"] - p[-1]) / imp
        fracs = [None, 0.5, 0.618]
        out["analogs"] = dict(retrace=round(retrace, 3), rows=analogs(h, retrace, stop_frac, fracs))
        out["h1_ema200"] = real(ema(hourly(view).close, 200).iloc[-1]) if len(hourly(view)) >= 200 else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["new", "update", "reset"])
    ap.add_argument("--direction", choices=["up", "down"])
    ap.add_argument("--asof", help="Berlin time, for replay; default now")
    ap.add_argument("--state", default=STATE)
    ap.add_argument("--no-analogs", action="store_true")
    a = ap.parse_args()
    if a.cmd == "reset":
        if os.path.exists(a.state):
            os.remove(a.state)
        print("reset")
        return
    asof = pd.Timestamp(a.asof, tz=TZ).tz_convert("UTC") if a.asof else pd.Timestamp.now(tz="UTC")
    m15 = load_recent(asof)
    old = json.load(open(a.state)) if os.path.exists(a.state) else None
    # an earlier asof than the stored state would leak the future: start over
    if a.cmd == "update" and old and old.get("last_bar", 0) <= ts(m15.datetime.iloc[-1]):
        st = old
        since = pd.Timestamp(st["last_bar"], unit="s", tz="UTC")
        new_from = len(st["log"])
    else:
        k = float(round(m15.high.max() + m15.low.min()))
        direction = a.direction or pick_direction(m15, k)
        st = dict(direction=direction, K=k, log=[], drawn_ids=(old or {}).get("drawn_ids", []))
        since, new_from = None, 0
    view = m15 if st["direction"] == "up" else mirror(m15, st["K"])
    if since is None:
        # warm up so that a fresh hypothesis already reflects the last day of closes
        since = view.datetime.iloc[-96]
    run(view, st, since=since)
    json.dump(st, open(a.state, "w"), indent=1)
    print(json.dumps(report(m15, st, new_from, not a.no_analogs, asof), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
