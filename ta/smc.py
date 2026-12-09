"""Smart-money setups from the user's videos (2026-12-08). Each detector is written for one side;
the other side runs on mirrored prices. Detectors only read bars up to the decision bar.

  staircase  long (the videos' short, mirrored): falling staircase of STEPS step highs (swing
             highs of alternating 3-bar pivots), each below the previous one and below the low of the
             step before it (no overlap, user 2026-12-09: overlap = diagonal or range, not a staircase),
             body close above the last one, limit at the near edge of the breaking leg's FVG, stop
             beyond the extreme, target today's high (else yesterday's high).
  orderblock long: close above the last pivot high after an impulsive rally; the order block is the
             last red candle before the rally; limit at its high, stop under its low, target the
             rally high reached before the fill.
  amd_poc    long: a tight range (accumulation), a sweep below it and a close back inside
             (manipulation), a close above the range POC, then a bullish close after a test of the
             POC from above: enter at that close, stop under the sweep low, target the range high.

    .venv/bin/python -m ta.smc scan     [--tf 15|3] [--asof "YYYY-MM-DD HH:MM"] [--setup NAME]
    .venv/bin/python -m ta.smc backtest [--tf 15|3] [--setup NAME]
"""
import argparse
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "data")

from ta.amd import history as history15, net_r  # noqa: E402
from ta.entry3 import history3  # noqa: E402
from ta.indicators import atr  # noqa: E402
from ta.profile import volume_profile  # noqa: E402
from ta.wave5 import mirror  # noqa: E402

TZ = "Europe/Berlin"
FEE_LIMIT, FEE_MARKET = 0.00036, 0.001
PIVOT = 3
BUF = 0.1           # stop buffer in ATR
HOLD = 96           # bars a filled trade may live
MIN_R = 2.0


class Bars:
    def __init__(self, df):
        self.df = df
        self.t = df.datetime
        self.O, self.H, self.L, self.C, self.V = (df[c].values.astype(float)
                                                 for c in ("open", "high", "low", "close", "volume"))
        self.A = atr(df).values
        self.n = len(df)
        day = df.datetime.dt.floor("D")
        self.day_high = df.groupby(day).high.cummax().values        # high of today up to this bar
        self.prev_high = day.map(df.groupby(day).high.max().shift()).values
        # pivots and the bar at which each becomes known
        H, L, k = self.H, self.L, PIVOT
        self.ph = [p for p in range(k, self.n - k)
                   if H[p] > H[p - k:p].max() and H[p] >= H[p + 1:p + k + 1].max()]
        self.pl = [p for p in range(k, self.n - k)
                   if L[p] < L[p - k:p].min() and L[p] <= L[p + 1:p + k + 1].min()]


def gap_above(b, lo, hi):
    """Latest bullish gap with its middle bar in [lo, hi): (bottom, top). Price falling back meets the top."""
    for x in range(hi - 1, max(lo, 1) - 1, -1):
        if b.H[x - 1] < b.L[x + 1]:
            return float(b.H[x - 1]), float(b.L[x + 1])
    return None


# ---------------------------------------------------------------- detectors (decision bar = d), all long-side
def staircase(b, steps=4):
    """Long after a falling staircase breaks up; the real-chart short of the videos is this run on
    mirrored prices. Steps are the swing highs of the alternating pivot sequence. Each step is lower
    than the one before and lower than the swing low between the two steps before it, so no step
    overlaps the previous one (user, 2026-12-09)."""
    known = {}
    for p in b.ph:
        known.setdefault(p + PIVOT, []).append((p, "H"))
    for p in b.pl:
        known.setdefault(p + PIVOT, []).append((p, "L"))
    sw, used, pending, watch = [], set(), None, None

    def add(p, kind):
        if sw and sw[-1][1] == kind:
            q = sw[-1][0]
            if (kind == "H" and b.H[p] > b.H[q]) or (kind == "L" and b.L[p] < b.L[q]):
                sw[-1] = (p, kind)
            return
        sw.append((p, kind))

    def steps_run():
        """Positions of the current staircase steps, oldest first."""
        hs = [i for i, (_, kind) in enumerate(sw) if kind == "H"]
        i = len(hs) - 1
        while i >= 1:
            if b.H[sw[hs[i]][0]] >= b.H[sw[hs[i - 1]][0]]:
                break
            # adding step i-1: step i+1 must stay below the swing low between steps i-1 and i
            if i + 1 < len(hs) and b.H[sw[hs[i + 1]][0]] >= b.L[sw[hs[i] - 1][0]]:
                break
            i -= 1
        return [sw[h][0] for h in hs[max(i, 0):]]

    def plan(j, g, bottom, level, n):
        target = b.day_high[j] if b.day_high[j] > g[1] else b.prev_high[j]
        if target <= g[1] or b.L[j] < bottom:
            return None
        return dict(setup="staircase", d=j, entry=g[1], stop=bottom - BUF * b.A[j], target=float(target),
                    kind="limit", expire=24, zone=g, level=float(level), top=float(bottom), steps=n,
                    cancel_below=float(bottom))

    for j in range(PIVOT + 1, b.n):
        for p, kind in sorted(known.get(j, [])):
            add(p, kind)
        if pending:
            g = gap_above(b, pending["bot_i"] + 1, j) if j <= pending["until"] else None
            if g and b.L[j] > g[1]:
                p = plan(j, g, pending["bottom"], pending["level"], pending["steps"])
                if p:
                    yield p
                pending = None
            elif j > pending["until"]:
                pending = None
        run = steps_run()
        if len(run) < steps:
            watch = None
            continue
        level_i = run[-1]
        level = b.H[level_i]
        bot_i = level_i + int(np.argmin(b.L[level_i:j + 1]))
        bottom = b.L[bot_i]
        if b.H[run[0]] - bottom < 3 * b.A[j]:
            watch = None
            continue
        watch = dict(level=level, steps=len(run), top=bottom)
        if level_i in used or not (b.C[j] > level >= b.C[j - 1]):
            continue
        used.add(level_i)
        g = gap_above(b, bot_i + 1, j)
        p = plan(j, g, bottom, level, len(run)) if g and b.L[j] > g[1] else None
        if p:
            yield p
        else:
            pending = dict(level=level, bottom=bottom, bot_i=bot_i, until=j + 3, steps=len(run))
    staircase.watch = watch


def orderblock(b, max_bars=10, min_atr=2.0):
    """Long from the order block of an impulsive rally that broke the last pivot high."""
    known = {}
    for p in b.ph:
        known.setdefault(p + PIVOT, []).append(p)
    highs, used, watch = [], set(), None
    for j in range(PIVOT + 1, b.n):
        highs += known.get(j, [])
        if not highs:
            continue
        ph = highs[-1]
        if ph in used or not (b.C[j] > b.H[ph] >= b.C[j - 1]):
            continue
        used.add(ph)
        s = ph + int(np.argmin(b.L[ph:j + 1]))
        if j - s > max_bars:
            continue
        ob = next((x for x in range(s, max(s - 4, 0), -1) if b.C[x] < b.O[x]), None)
        if ob is None:
            continue
        hi_now = b.H[s:j + 1].max()
        if hi_now - b.L[ob] < min_atr * b.A[j]:
            continue
        swept = bool(b.L[s] < b.L[max(0, s - 40):max(1, s - 3)].min())
        plan = dict(setup="orderblock", d=j, entry=float(b.H[ob]), stop=float(b.L[ob] - BUF * b.A[j]),
                    target=float(hi_now), target_from=s, kind="limit", expire=96, zone=(float(b.L[ob]), float(b.H[ob])),
                    ob=ob, swept_low=swept, broke=float(b.H[ph]), cancel_below=float(b.L[ob]))
        watch = plan
        yield plan
    orderblock.watch = watch


def amd_poc(b, width=32, max_w_atr=4.0, reclaim=4, to_break=24, to_retest=32):
    """Long: range, sweep below and reclaim, close above the POC, bullish close after a POC test."""
    j, watch = width + 1, None
    while j < b.n:
        box_l, box_h = b.L[j - width:j].min(), b.H[j - width:j].max()
        if not (b.L[j] < box_l and box_h - box_l <= max_w_atr * b.A[j]):
            j += 1
            continue
        start = j
        # manipulation: close back inside the range within `reclaim` bars
        rec = next((x for x in range(j, min(j + reclaim, b.n)) if b.C[x] > box_l), None)
        if rec is None:
            j += 1
            continue
        m_low = b.L[start:rec + 1].min()
        prof = volume_profile(b.df.iloc[start - width:start])
        poc = float(prof["poc"])
        st = dict(setup="amd_poc", box=(float(box_l), float(box_h)), poc=poc, sweep_low=float(m_low),
                  sweep_i=start, stage="M")
        watch = dict(st, known_at=rec)
        brk, x = None, rec
        while x < min(rec + to_break, b.n - 1):
            x += 1
            m_low = min(m_low, b.L[x])
            if b.C[x] < m_low or b.L[x] < m_low - 0.5 * b.A[x]:
                break
            if b.C[x] > poc:
                brk = x
                break
        if brk is None:
            j = x + 1
            continue
        st["stage"] = "break"
        watch = dict(st, known_at=brk)
        done = brk
        for y in range(brk + 1, min(brk + to_retest, b.n)):
            done = y
            if b.C[y] < m_low:
                break
            if b.L[y] <= poc + 0.1 * b.A[y] and b.C[y] > poc and b.C[y] > b.O[y]:
                # the external high above the range (the move that fell into it), else the range high
                ext = float(b.H[max(0, start - 3 * width):start - width].max())
                target = ext if ext > box_h else box_h
                if target > b.C[y]:
                    plan = dict(st, d=y, entry=float(b.C[y]), stop=float(m_low - BUF * b.A[y]), target=float(target),
                                kind="market", expire=0, zone=(poc, poc), stage="retest")
                    watch = plan
                    yield plan
                break
        j = done + 1
    amd_poc.watch = watch


DETECTORS = {"staircase": staircase, "orderblock": orderblock, "amd_poc": amd_poc}


# ---------------------------------------------------------------- simulation
def follow(b, p, end):
    """Outcome of a long-side plan using bars up to `end` (mirror for the other side)."""
    d = p["d"]
    if p["kind"] == "market":
        fill, entry = d, p["entry"]
    else:
        fill, entry = None, p["entry"]
        for i in range(d + 1, min(d + 1 + p["expire"], end + 1)):
            if b.L[i] <= entry:
                fill = i
                break
            if b.H[i] >= p["target"] and "target_from" not in p:
                return dict(status="ушла без налива", end=i)
            if "cancel_below" in p and b.C[i] < p["cancel_below"]:
                return dict(status="отменена", end=i)
        if fill is None:
            done = end >= d + p["expire"]
            return dict(status="не налилась" if done else "ждёт налива", end=min(end, d + p["expire"]))
    target = p["target"]
    if "target_from" in p:  # the rally high reached before the fill
        target = float(b.H[p["target_from"]:fill].max())
    if target <= entry:
        return dict(status="цели нет", end=fill, fill=fill, target=target)
    for i in range(fill, min(fill + HOLD, end + 1)):
        if b.L[i] <= p["stop"]:
            return dict(status="стоп", end=i, fill=fill, target=target)
        if i > fill and b.H[i] >= target:
            return dict(status="цель", end=i, fill=fill, target=target)
    done = end >= fill + HOLD - 1
    return dict(status="по времени" if done else "открыта", end=min(end, fill + HOLD - 1), fill=fill, target=target)


def views(df):
    k = float(round(2 * df.high.max()))
    return k, {1: Bars(df), -1: Bars(mirror(df, k))}


def to_real(k, sign):
    return (lambda x: float(x)) if sign == 1 else (lambda x: float(k - x))


def plan_r(p, k, sign, target=None):
    r = to_real(k, sign)
    return net_r(r(p["entry"]), r(p["stop"]), r(target if target is not None else p["target"]))


def backtest(df, setup):
    k, vs = views(df)
    out = {}
    for sign, b in vs.items():
        side = "long" if sign == 1 else "short"
        real, busy, rows, made = to_real(k, sign), -1, [], 0
        for p in DETECTORS[setup](b):
            if p["d"] + HOLD + 100 >= b.n:
                continue
            made += 1
            if p["d"] <= busy:
                continue
            f = follow(b, p, b.n - 1)
            if "fill" not in f or f["status"] == "цели нет":
                continue
            busy = f["end"]
            e, s, t = real(p["entry"]), real(p["stop"]), real(f["target"])
            r = net_r(e, s, t)
            fee_in = FEE_MARKET if p["kind"] == "market" else FEE_LIMIT
            ex = t if f["status"] == "цель" else s if f["status"] == "стоп" else real(b.C[f["end"]])
            fee_out = FEE_LIMIT if f["status"] == "цель" else FEE_MARKET
            risk = abs(e - s) + fee_in * e + FEE_MARKET * s
            pnl = (ex - e) * (1 if side == "long" else -1) - fee_in * e - fee_out * ex
            rows.append(dict(r=r, net=pnl / risk, hit=f["status"] == "цель",
                             rw=abs(e - s) / (abs(e - s) + abs(t - e))))

        def stat(sel):
            if not sel:
                return dict(n=0)
            net = np.array([x["net"] for x in sel])
            h = len(net) // 2
            return dict(n=len(sel), target_pct=round(100 * float(np.mean([x["hit"] for x in sel]))),
                        random_walk=round(100 * float(np.mean([x["rw"] for x in sel]))),
                        avg_r_planned=round(float(np.mean([x["r"] for x in sel])), 1),
                        avg_net_r=round(float(net.mean()), 2),
                        halves=[round(float(net[:h].mean()), 2), round(float(net[h:].mean()), 2)] if h else None)
        out[side] = dict(setups=made, all=stat(rows), r_2plus=stat([x for x in rows if x["r"] >= MIN_R]))
    return out


def describe(p, b, k, sign, now):
    real = to_real(k, sign)
    when = lambda i: b.t.iloc[i].tz_convert(TZ).strftime("%d.%m %H:%M")
    f = follow(b, p, now)
    target = f.get("target", p["target"])
    out = dict(decided=when(p["d"]), time=int(b.t.iloc[p["d"]].timestamp()), status=f["status"],
               entry=round(real(p["entry"]), 1), stop=round(real(p["stop"]), 1), target=round(real(target), 1),
               zone=sorted(round(real(z), 1) for z in p["zone"]), order=p["kind"])
    if target != p["entry"]:
        out["net_r"] = round(plan_r(p, k, sign, target), 1)
        out["tradable"] = out["net_r"] >= MIN_R
    if "fill" in f:
        out["filled"] = when(f["fill"])
    for key in ("level", "top", "broke", "poc", "sweep_low"):
        if key in p:
            out[key] = round(real(p[key]), 1)
    for key in ("steps", "swept_low"):
        if key in p:
            out[key] = p[key]
    if "box" in p:
        out["box"] = sorted(round(real(x), 1) for x in p["box"])
    return out


def watch_info(setup, w, k, sign, b):
    if not w:
        return None
    real = to_real(k, sign)
    if setup == "staircase":
        return dict(state="лесенка цела", level=round(real(w["level"]), 1), steps=w["steps"],
                    extreme=round(real(w["top"]), 1), trigger="закрытие телом за level")
    if setup == "amd_poc":
        if w.get("stage") == "retest":
            return None
        age = b.n - 1 - w["known_at"]
        if age > 40:
            return None
        return dict(state=w["stage"], box=sorted(round(real(x), 1) for x in w["box"]), poc=round(real(w["poc"]), 1),
                    sweep_low=round(real(w["sweep_low"]), 1))
    return None


def scan(df, setup, recent):
    k, vs = views(df)
    out = {}
    for sign, b in vs.items():
        side = "long" if sign == 1 else "short"
        det = DETECTORS[setup]
        plans = [p for p in det(b) if p["d"] >= b.n - recent]
        live = [describe(p, b, k, sign, b.n - 1) for p in plans[-3:]]
        out[side] = dict(recent_plans=live, watch=watch_info(setup, getattr(det, "watch", None), k, sign, b))
    return out


def load(tf, asof):
    df = history3(asof) if tf == 3 else history15(asof)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "backtest"])
    ap.add_argument("--tf", type=int, choices=[3, 15], default=15)
    ap.add_argument("--asof", help="Berlin time, for replay; default now")
    ap.add_argument("--setup", choices=list(DETECTORS))
    args = ap.parse_args()
    asof = pd.Timestamp(args.asof, tz=TZ).tz_convert("UTC") if args.asof else pd.Timestamp.now(tz="UTC")
    df = load(args.tf, asof)
    names = [args.setup] if args.setup else list(DETECTORS)
    if args.cmd == "backtest":
        for s in names:
            print(s, f"{args.tf}m", json.dumps(backtest(df, s), ensure_ascii=False))
        return
    tail = df.iloc[-3000:].reset_index(drop=True)
    recent = 96 if args.tf == 15 else 160
    out = dict(asof=(df.datetime.iloc[-1] + pd.Timedelta(minutes=args.tf)).tz_convert(TZ).strftime("%d.%m %H:%M"),
               tf=f"{args.tf}m", price=float(df.close.iloc[-1]))
    for s in names:
        out[s] = scan(tail, s, recent)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
