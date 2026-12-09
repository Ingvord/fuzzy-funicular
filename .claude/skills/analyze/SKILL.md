---
name: analyze
description: Market analysis for the user's next trade - fresh data, check the running hypothesis (big wave count, where we are, what we wait for), apply the TA methods as the user's videos describe them, give long and short with rough odds, draw levels on the chart. Use when the user runs /analyze or asks for an analysis or update.
argument-hint: "[replay time \"YYYY-MM-DD HH:MM\"]"
---
# /analyze

User arguments: $ARGUMENTS (a Berlin time means replay: use only candles up to it and mention nothing later).

Speak Russian, plain words. You are an assistant, not a trading system: no backtests, analogs or new code unless the user asks. Use each rule as the user or the video states it; when a rule is silent, ask instead of inventing a threshold. Never touch orders.

## 1. Read the running hypothesis
`analyze-log/last-results.md` holds the result of the previous run: the big picture (count and levels), where we are inside it, what we wait for, and what kills it. Read it first; if it does not exist, start fresh without comment. In replay, read the newest `analyze-log/*.md` dated before the replay time instead.

Then read the user's drawings on `https://www.tradingview.com/chart/Ltgut0wq/` (pane 0 = 3m, pane 1 = 15m, `TradingViewApi.chart(i).getAllShapes()` / `getPoints()`). They come before your own count, but the user does not always update them: a drawing that lags the candles (a point that is no longer the real extreme, a wave that has moved on) is normal. Note the difference in one line with the real price and time, use the candles, and never edit their objects.

## 2. Fresh data
Replay: use the cached history instead (`data/hist_BTCUSDT_1h.csv`, `data/hist_BTCUSDT_15m.csv`, `data/hist_BTCUSDT_3m.csv`), cut at the replay time.

```
.venv/bin/python fetch.py
```
1h, 15m and 5m candles go to `data/`. For 3m use `.venv/bin/python -c` with `data/bybit.py` (`get_bybit_data("BTCUSDT", interval="3", bars=200)`). Compute RSI(14), EMAs and day levels with `ta/indicators.py`; a volume profile with `ta/profile.py` when POC matters. Closed candles only, Berlin time. Check the US calendar once a day.

## 3. Is the hypothesis still alive?
Walk the new candles through the state, top-down:
1. **Big picture** (1h/4h): is the big count still valid? Check its invalidation levels and the mandatory wave rules (wave 2 stays inside wave 1's start; wave 3 not the shortest; wave 4 does not enter wave 1; a correction's B does not pass the start of A). Broken: say so first and build the next reading.
2. **Where we are**: which wave and which inner wave. If we wait to trade a wave (for example wave 3 of C), check that the wave before it has ended (wave 2 ended: price left its extreme and broke the inner structure) and say whether we are in inner wave 1 or 2 of the new one. Name the prices and times.
3. **What changed** since the last run: было / стало / почему. Do not relabel a count without new candles that force it.

## 4. TA methods (as the sources describe them)
Apply the ones that fit the place in the count:
- **RSI alert and entry** (user): trend from 1h/4h; 15m RSI alert (downtrend: long < 30, short > 60; uptrend: long < 40, short > 70); then a body engulfing on 15m or 3m, only after a move in the alert's direction, ideally at a 5th-wave point; limit at half the body of the consumed candle; stop at the previous extreme; target the next 15m imbalance, partials at POC or levels on the way.
- **Liquidity + POC + reaction** (CLAUDE.md strategy 4).
- **Double top / bottom** (`/amd`): two touches, sweep above, body close below the neck, sell the FVG retest, stop above the sweep, target yesterday's low.
- **Range + POC** (`/amd`): range, sweep below, close above POC, buy the POC retest, stop under the sweep, target the high above.
- **Staircase break** (`/staircase`): steps of higher lows, body close below the last one, sell the FVG retest, stop above the last top, target the day low.
- **Order block** (`/order-block`): last opposite candle before a rally that broke the last high; limit at the block, stop under it, target the rally high.
- **Wave 3 start** (`/wave3-entry`): wave 1, wave 2 as a flat, a closed 3m exit beyond its upper edge, entry on the retest, stop beyond the wave 2 extreme.
- **Wave 5 end** (`/wave5-end`) and Fibo targets (CLAUDE.md).

**BTC trades 24/7** (user, 2026-12-09): the videos come from markets with a session open and close. Where they say "day low", "yesterday's low" or "morning low", use the nearest swing extremes that hold liquidity (the lows or highs of the current and previous wave legs); PDH/PDL are only one of those extremes. Tell trend from flat by the waves and their momentum (impulse legs vs overlapping three-wave legs, leg length and speed, RSI/ADX), not by the clock.

## 5. Long and short
Always both. For each: where and on what trigger, entry, stop, targets, R net of fees (0.036% resting limit, 0.1% market; flag under 2R), and a rough probability from the picture (say it is a judgement). The probabilities of up, down and flat add up to 100%. Then the strongest two or three counterarguments against the leading side (`/stress-test` style, briefly).

## 6. Draw and save
On the layout above: delete only ids in `charts/drawn_ids.json`, draw the count position, levels, entry zones, stops, targets and one path arrow per side plus one `[CC] СЕЙЧАС:` note; save the new ids there; check with a screenshot.

Save the result in two places (short, at most about 25 lines, same layout as the existing file):
- `analyze-log/last-results.md`: overwrite (live runs only; a replay never touches it). Date and time, big picture, where we are, what we wait for (each side), invalidation levels, verdict, drawing lags noted.
- `analyze-log/YYYY-MM-DD_HHMM_<tf>.md`: a copy for later review, named by the analysis time (Berlin, the last closed candle) and the frame the verdict came from (for example `2026-12-09_0915_15m.md`). Never overwrite an older log.

## Output
Verdict first (enter / wait for X / skip), then было/стало/почему, where we are in the count, long vs short table, counterarguments. At most 30 lines. End with one line that this is analysis, not financial advice.
