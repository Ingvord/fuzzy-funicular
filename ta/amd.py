"""AMD / two-touches engine on 15m BTCUSDT. Written for shorts; longs run on mirrored prices.

Ceiling (pivot high, highest of 20 bars) -> A: second touch within 0.25 ATR after a pullback of
at least 1 ATR -> M: wick above the ceiling, close back below -> D: close below the neck (A low)
-> trade: retest of the FVG (else the order block), stop above the sweep wick, target the previous
UTC day low. Only closed bars up to the evaluation bar are used.

    .venv/bin/python -m ta.amd new|update|reset [--direction short|long] [--asof "YYYY-MM-DD HH:MM"]
    .venv/bin/python -m ta.amd backtest
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.request

import numpy as np
import pandas as pd

sys.path.insert(0, "data")

from ta.indicators import adx, atr, ema, rsi  # noqa: E402
from ta.patterns import engulfing  # noqa: E402
from ta.wave5 import fetch_paced, mirror  # noqa: E402

TZ = "Europe/Berlin"
BAR = pd.Timedelta(minutes=15)
HIST = "data/hist_BTCUSDT_15m.csv"
STATE = "charts/amd_state.json"
FEE_LIMIT, FEE_MARKET = 0.00036, 0.001
PIVOT, LOOKBACK, TOUCH_ATR, PULL_ATR, STOP_ATR = 3, 20, 0.25, 1.0, 0.1
EXPIRY, RETEST, HOLD = 48, 24, 96
RANK = {"ceiling": 0, "A": 1, "M": 2, "D": 3, "trade": 4}
SPAN = EXPIRY * 2 + RETEST + HOLD  # longest life of one setup


# ---------------------------------------------------------------- data
def history(asof):
    """15m bars since 2025, cached, strictly closed before `asof`."""
    now = asof.tz_convert(None).to_pydatetime()
    if os.path.exists(HIST):
        h = pd.read_csv(HIST, parse_dates=["datetime"])
        last = h.datetime.iloc[-1]
        if asof - last >= 2 * BAR:
            more = fetch_paced("15", last.tz_convert(None).to_pydatetime(), now, 9)
            # drop the last cached bar: it may have been saved while still forming
            h = pd.concat([h.iloc[:-1], more]).drop_duplicates("datetime", keep="last")
            h = h.sort_values("datetime").reset_index(drop=True)
            h.to_csv(HIST, index=False)
    else:
        h = fetch_paced("15", dt.datetime(2025, 1, 1), now, 9)
        h.to_csv(HIST, index=False)
    return h[h.datetime + BAR <= asof].reset_index(drop=True)


class Bars:
    def __init__(self, df):
        self.t = df.datetime
        self.O, self.H, self.L, self.C, self.V = (df[c].values.astype(float)
                                                 for c in ("open", "high", "low", "close", "volume"))
        self.A = atr(df).values
        day = df.datetime.dt.floor("D")
        self.PL = day.map(df.groupby(day).low.min().shift()).values  # previous UTC day low
        n = len(df)
        self.n = n
        self.ceilings = [p for p in range(LOOKBACK, n - PIVOT)
                         if self.H[p] == self.H[p - LOOKBACK:p + PIVOT + 1].max()
                         and self.H[p] > self.H[p - PIVOT:p].max()]


# ---------------------------------------------------------------- one setup
def walk(b, p, end):
    """Life of the setup started by ceiling `p`, using bars up to `end` inclusive."""
    H, L, C, O, A = b.H, b.L, b.C, b.O, b.A
    top = H[p]
    s = dict(p=p, top=top, stage="ceiling", status="alive", neck=L[p + 1:p + PIVOT + 1].min(),
             events={"ceiling": p + PIVOT}, why="")
    mark, low = p, s["neck"]

    def advance(stage, i):
        s["stage"] = stage
        s["events"].setdefault(stage, i)

    def finish(status, why, i):
        s.update(status=status, why=why, end=i)
        return s

    for i in range(p + PIVOT + 1, min(end + 1, b.n)):
        st = s["stage"]
        if st in ("ceiling", "A"):
            if H[i] > top:
                if C[i] >= top:
                    return finish("dead", "закрытие выше потолка", i)
                neck = s["neck"] if st == "A" else low
                if top - neck < PULL_ATR * A[i]:
                    return finish("dead", "откат между вершинами мельче 1 ATR", i)
                s.update(neck=neck, wick=H[i], sweep=i)
                advance("M", i)
                mark = i
                continue
            if st == "A" and C[i] < s["neck"]:
                return finish("dead", "шея пробита без прокола потолка", i)
            if st == "ceiling":
                if H[i] >= top - TOUCH_ATR * A[i] and top - low >= PULL_ATR * A[i]:
                    s.update(neck=low, touch=i)
                    advance("A", i)
                    mark = i
                low = min(low, L[i])
                s["neck"] = s["neck"] if s["stage"] == "A" else low
            if i - mark > EXPIRY:
                return finish("dead", "нет второго касания или прокола 48 свечей", i)
        elif st == "M":
            if C[i] > top:
                return finish("dead", "закрытие выше потолка после прокола", i)
            if C[i] < s["neck"]:
                s["brk"] = i
                s["stop"] = max(s["wick"], H[i]) + STOP_ATR * A[i]
                advance("D", i)
                mark = i
                continue
            s["wick"] = max(s["wick"], H[i])
            if i - mark > EXPIRY:
                return finish("dead", "после прокола нет слома 48 свечей", i)
        elif st == "D":
            brk, sweep = s["brk"], s["sweep"]
            if "entry" not in s:  # needs the bar after the break to know the gap
                gap = next((j for j in range(brk, sweep, -1)
                            if j + 1 <= i and L[j - 1] > H[j + 1]), None)
                if gap is not None:
                    s.update(entry=H[gap + 1], zone=(H[gap + 1], L[gap - 1]), zone_kind="FVG")
                else:
                    ob = next((j for j in range(brk - 1, s["p"], -1) if C[j] > O[j]), sweep)
                    s.update(entry=L[ob], zone=(L[ob], H[ob]), zone_kind="OB")
                s["target"] = b.PL[i]
                if H[i] > s["wick"]:
                    return finish("dead", "новый максимум выше прокола", i)
                continue  # the zone is known only at this close: fills start with the next bar
            if H[i] > s["wick"]:
                return finish("dead", "новый максимум выше прокола", i)
            if H[i] >= s["entry"]:
                s["fill"] = i
                advance("trade", i)
                if H[i] >= s["stop"]:
                    return finish("stop", "стоп на свече входа", i)
                mark = i
                continue
            if s["target"] < s["entry"] and L[i] <= s["target"]:
                return finish("dead", "цель достигнута без отката в зону", i)
            if i - mark > RETEST:
                return finish("dead", "нет отката в зону", i)
        else:  # trade
            if H[i] >= s["stop"]:
                return finish("stop", "выбит стоп", i)
            if s["target"] < s["entry"] and L[i] <= s["target"]:
                return finish("target", "цель взята", i)
            if i - mark > HOLD:
                return finish("time", "сутки без цели и стопа", i)
    return s


def net_r(entry, stop, target):
    """Real prices, either side. Resting limit entry and target, market stop."""
    risk = abs(stop - entry) + FEE_LIMIT * entry + FEE_MARKET * stop
    return (abs(entry - target) - FEE_LIMIT * (entry + target)) / risk


def setups(b):
    seen = set()
    for p in b.ceilings:
        s = walk(b, p, p + SPAN)
        key = (s.get("sweep"), s.get("brk"))
        if key[0] is not None and key in seen:
            continue
        seen.add(key)
        yield s


# ---------------------------------------------------------------- statistics
def stage_stats(b, k, sign):
    """What followed each stage historically, next to a random walk over the same distances."""
    real = (lambda x: x) if sign == 1 else (lambda x: k - x)
    acc = {st: dict(n=0, entered=0, tp1=[], rw1=[], tp2=[], rw2=[]) for st in ("A", "M", "D")}
    trades = []
    for s in setups(b):
        for st, row in acc.items():
            i = s["events"].get(st)
            if i is None or i + HOLD >= b.n:
                continue
            row["n"] += 1
            row["entered"] += "trade" in s["events"]
            price = b.C[i]
            if st == "A":
                stop = s["top"] + STOP_ATR * b.A[i]
            elif st == "M":
                stop = b.H[s["sweep"]] + STOP_ATR * b.A[i]
            else:
                stop = s["stop"]
            for name, rw, target in (("tp1", "rw1", s["neck"] if st != "D" else None),
                                     ("tp2", "rw2", b.PL[i])):
                if target is None or not target < price < stop:
                    continue
                hit = 0
                for j in range(i + 1, i + 1 + HOLD):
                    if b.H[j] >= stop:
                        break
                    if b.L[j] <= target:
                        hit = 1
                        break
                row[name].append(hit)
                row[rw].append((stop - price) / (stop - target))
        if s["stage"] == "trade" and s["status"] != "alive" and s["target"] < s["entry"]:
            e, stop, t = real(s["entry"]), real(s["stop"]), real(s["target"])
            r = net_r(e, stop, t)
            exit_price = {"target": t, "stop": stop}.get(s["status"], real(b.C[s["end"]]))
            fee = FEE_LIMIT if s["status"] == "target" else FEE_MARKET
            pnl = (e - exit_price) * sign - FEE_LIMIT * e - fee * exit_price
            risk = abs(stop - e) + FEE_LIMIT * e + FEE_MARKET * stop
            trades.append((r, s["status"], pnl / risk, s["fill"]))
    pct = lambda v: round(100 * float(np.mean(v))) if v else None
    out = {st: dict(n=r["n"], entered_pct=round(100 * r["entered"] / r["n"]) if r["n"] else None,
                    tp1=dict(n=len(r["tp1"]), hit=pct(r["tp1"]), random_walk=pct(r["rw1"])),
                    tp2=dict(n=len(r["tp2"]), hit=pct(r["tp2"]), random_walk=pct(r["rw2"])))
           for st, r in acc.items()}
    for name, sel in (("trades_all", trades), ("trades_2R", [t for t in trades if t[0] >= 2])):
        net = np.array([t[2] for t in sel])
        half = len(net) // 2
        out[name] = dict(n=len(sel), target_pct=pct([t[1] == "target" for t in sel]),
                         random_walk=pct([1 / (1 + t[0]) for t in sel]),
                         avg_net_r=round(float(net.mean()), 2) if len(net) else None,
                         halves=[round(float(net[:half].mean()), 2), round(float(net[half:].mean()), 2)]
                         if half else None)
    return out


# ---------------------------------------------------------------- live
def current(b):
    """The most advanced live setup at the last closed bar, and the latest one that ended."""
    last = b.n - 1
    found = [walk(b, p, last) for p in b.ceilings if p >= last - SPAN and p + PIVOT <= last]
    alive = [s for s in found if s["status"] == "alive"]
    ended = [s for s in found if s["status"] != "alive" and s["stage"] != "ceiling"]
    # the setup that moved most recently leads; a bare ceiling only if nothing else is alive
    best = max(alive, key=lambda s: (s["stage"] != "ceiling", max(s["events"].values()), s["p"]),
               default=None)
    dead = max(ended, key=lambda s: s["end"], default=None)
    return best, dead, found


def open_interest():
    url = ("https://api.bybit.com/v5/market/open-interest?category=linear&symbol=BTCUSDT"
           "&intervalTime=15min&limit=12")
    with urllib.request.urlopen(url, timeout=20) as r:
        rows = json.load(r)["result"]["list"]
    return [round(float(x["openInterest"])) for x in rows[::-1]]


def describe(s, b, df_real, k, sign):
    real = lambda x: round(float(x if sign == 1 else k - x), 1)
    when = lambda i: dict(time=int(b.t.iloc[i].timestamp()),
                          berlin=b.t.iloc[i].tz_convert(TZ).strftime("%d.%m %H:%M"))
    out = dict(direction="short" if sign == 1 else "long", stage=s["stage"], status=s["status"],
               why=s["why"], ceiling=dict(price=real(s["top"]), **when(s["p"])),
               neck=real(s["neck"]), events={n: when(i)["berlin"] for n, i in s["events"].items()})
    if "touch" in s:
        out["touch"] = dict(price=real(b.H[s["touch"]]), **when(s["touch"]))
    if "sweep" in s:
        out["sweep"] = dict(price=real(s["wick"]), **when(s["sweep"]))
    if "entry" in s:
        zone = sorted(real(x) for x in s["zone"])
        valid = bool(s["target"] < s["entry"])
        out.update(zone=zone, zone_kind=s["zone_kind"], entry=real(s["entry"]), stop=real(s["stop"]),
                   target=real(s["target"]) if valid else None)
        out["net_r"] = round(net_r(real(s["entry"]), real(s["stop"]), real(s["target"])), 1) if valid else None
        out["tradable"] = bool(valid and out["net_r"] >= 2)
    return out


def evidence(b, s, df, sign):
    """Facts for and against; the skill weighs them, the engine does not filter on them."""
    view = df if sign == 1 else mirror(df, df.attrs["k"])
    r = rsi(df.close)
    i = s.get("sweep", s.get("touch"))
    ev = {}
    if i is not None:
        p = s["p"]
        avg = pd.Series(b.V).rolling(20).mean().shift()
        ev["volume_x"] = dict(ceiling_bar=round(float(b.V[p] / avg[p]), 2), second_bar=round(float(b.V[i] / avg[i]), 2))
        ev["rsi_close"] = dict(ceiling_bar=round(float(r[p]), 1), second_bar=round(float(r[i]), 1))
        eng = [e for e in engulfing(view.iloc[:b.n]) if e["i"] >= i and e["side"] == "bear"]
        ev["engulfing_with_pattern"] = [
            dict(berlin=b.t.iloc[e["i"]].tz_convert(TZ).strftime("%H:%M"),
                 volume_x=round(float(e["vol_x"]), 2), body_atr=round(float(e["body_atr"]), 2)) for e in eng[-2:]]
    h = df.set_index("datetime").resample("1h").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    a, pdi, mdi = adx(h)
    ev["h1"] = dict(adx=round(float(a.iloc[-1])), plus_di=round(float(pdi.iloc[-1])),
                    minus_di=round(float(mdi.iloc[-1])), ema200=round(float(ema(h.close, 200).iloc[-1])),
                    close=float(h.close.iloc[-1]))
    day = df.datetime.dt.floor("D")
    daily = df.groupby(day).agg(high=("high", "max"), low=("low", "min"))
    if len(daily) > 1:
        ev["prev_day"] = dict(high=float(daily.high.iloc[-2]), low=float(daily.low.iloc[-2]))
    return ev


# ---------------------------------------------------------------- CLI
def run(args):
    asof = pd.Timestamp(args.asof, tz=TZ).tz_convert("UTC") if args.asof else pd.Timestamp.now(tz="UTC")
    df = history(asof)
    k = float(round(2 * df.high.max()))
    df.attrs["k"] = k
    saved = json.load(open(args.state)) if os.path.exists(args.state) else {}
    prev = saved.get("engine") or {}
    sides = {"short": (1, df), "long": (-1, mirror(df, k))}

    if args.cmd == "backtest":
        for name, (sign, view) in sides.items():
            print(name, json.dumps(stage_stats(Bars(view), k, sign), ensure_ascii=False))
        return

    names = [args.direction] if args.direction else (
        [prev["direction"]] if args.cmd == "update" and prev.get("direction") else ["short", "long"])
    picks = {}
    for name in names:
        sign, view = sides[name]
        b = Bars(view.iloc[-1500:].reset_index(drop=True))
        picks[name] = (current(b), b, sign)
    rank = lambda n: (-1, -1) if picks[n][0][0] is None else (
        RANK[picks[n][0][0]["stage"]], int(picks[n][1].t.iloc[picks[n][0][0]["p"]].timestamp()))
    name = max(names, key=rank)
    (best, dead, found), b, sign = picks[name]
    tail = df.iloc[-1500:].reset_index(drop=True)
    tail.attrs["k"] = k
    real = lambda x: round(float(x if sign == 1 else k - x), 1)

    out = dict(asof=(df.datetime.iloc[-1] + BAR).tz_convert(TZ).strftime("%d.%m %H:%M"),
               price=float(df.close.iloc[-1]), atr15=round(float(b.A[-1])), looking_for=name)
    shown = best if best and best["stage"] != "ceiling" else None
    out["verdict"] = ("ещё не паттерн" if shown is None else
                      "жив" if shown["status"] == "alive" else "мёртв")
    # what happened to the setup we were tracking
    old = None
    if args.cmd == "update" and prev.get("ceiling_time") and prev.get("direction") == name:
        match = [s for s in found if int(b.t.iloc[s["p"]].timestamp()) == prev["ceiling_time"]]
        if match:
            old = match[0]
            out["change"] = dict(was=prev.get("stage"), now=old["stage"], status=old["status"], why=old["why"])
    if shown:
        out["setup"] = describe(shown, b, tail, k, sign)
        out["evidence"] = evidence(b, shown, tail, sign)
        if args.asof is None:
            out["evidence"]["open_interest_15m"] = open_interest()
        if not args.no_analogs:
            hv = sides[name][1]
            stats = stage_stats(Bars(hv), k, sign)
            key = "D" if shown["stage"] == "trade" else shown["stage"]
            out["analogs"] = dict(stage=key, **stats[key], trades_2R=stats["trades_2R"])
        others = [s for s in found if s["status"] == "alive" and s["stage"] != "ceiling" and s["p"] != shown["p"]]
        out["other_alive"] = [describe(s, b, tail, k, sign) for s in others[-2:]]
    else:
        out["ceiling_watch"] = dict(price=real(best["top"]), neck=real(best["neck"])) if best else None
    if dead:
        out["last_ended"] = describe(dead, b, tail, k, sign)

    track = shown or (old if old and old["status"] == "alive" else None)
    log = prev.get("log", [])[-30:] if args.cmd == "update" else []
    stage = track["stage"] if track else None
    if stage != prev.get("stage") or args.cmd == "new":
        log.append(dict(asof=out["asof"], stage=stage, verdict=out["verdict"]))
    saved["engine"] = dict(direction=name, stage=stage, log=log,
                           ceiling_time=int(b.t.iloc[track["p"]].timestamp()) if track else None)
    json.dump(saved, open(args.state, "w"), indent=1, ensure_ascii=False)
    out["log"] = log[-5:]
    print(json.dumps(out, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["new", "update", "reset", "backtest"])
    ap.add_argument("--direction", choices=["short", "long"])
    ap.add_argument("--asof", help="Berlin time, for replay; default now")
    ap.add_argument("--state", default=STATE)
    ap.add_argument("--no-analogs", action="store_true")
    args = ap.parse_args()
    if args.cmd == "reset":
        if os.path.exists(args.state):
            st = json.load(open(args.state))
            st.pop("engine", None)
            json.dump(st, open(args.state, "w"), indent=1)
        print("reset")
        return
    run(args)


if __name__ == "__main__":
    main()
