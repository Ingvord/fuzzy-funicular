---
name: staircase
description: Break of a staircase trend (rising lows broken by a body close: short; falling highs broken: long), entry on the FVG retest, target the day extreme. Use when the user runs /staircase or asks whether a "лесенка" / step trend is broken.
argument-hint: "[long|short] [3|15] [replay time]"
---
# /staircase: слом лесенки

User arguments: $ARGUMENTS. Speak Russian, plain words. Never touch orders.

Source: the user's videos "Хороший сетап для работы" and "Делюсь опытом за 11 лет" (2026-12-08). Short on a real chart:
1. A rise in steps: at least 4 step lows, each higher than the last **and above the top of the step before it** (user, 2026-12-09: the next low must not go below the previous step's high; if it does, the steps overlap and it is a diagonal or a range, not a staircase). Step lows and tops are the swing lows and highs of the pullbacks (alternating 3-bar pivots; on 15m they match the user's wave points). While the steps hold, do not short.
2. The last higher low is the level. Wait for a candle that **closes with its body** below it; a wick does not count.
3. The breaking leg leaves an FVG. Do not chase: the whole trade is whether price comes back into it. Limit at its near edge.
4. Stop above the last top. Target today's low (else yesterday's low): buyers' stops sit there.
Long is the mirror (falling steps, close above the last lower high).

## Engine
```
.venv/bin/python -m ta.smc scan --setup staircase [--tf 15|3] [--asof "YYYY-MM-DD HH:MM"]
.venv/bin/python -m ta.smc backtest --setup staircase [--tf 15|3]
```
Default 15m. `watch` = the steps are intact (level and extreme), `recent_plans` = setups of the last day with status (ждёт налива, открыта, цель, стоп, не налилась, ушла без налива, отменена). Pivots need 3 bars on each side, so a step is known 3 bars late; say so when it matters. The thresholds (4 steps, at least 3 ATR of travel, 3 bars to find the gap, 24 bars to fill) are the assistant's.

## History (2025 to 2026-12-09, net of fees, per trade; no-overlap rule)
15m: long n=6, short n=3: too few to say anything. 3m: long -0.44R (n=27, targets 7% vs 21% random walk), short -0.28R (n=31, 16% vs 17%), halves disagree. No proven edge. Rerun `backtest` and quote fresh numbers; never quote these as a promise. (The old rule without the overlap check: 15m short -0.12R n=121, 3m short -0.41R n=630.)

## Answer
First line: лесенка цела / слом есть, ждём отката / вход ждёт налива / мёртв. Then the steps (prices and Berlin times), the level, the gap, entry, stop, target, net R, the 15m RSI (the user's alert frame), and the historical line above next to the random walk. Under 2R: "не торговать". End with one line that this is analysis, not financial advice.

## Draw
Main layout `https://www.tradingview.com/chart/Ltgut0wq/` (15m pane is `TradingViewApi.chart(1)`). Delete only ids in `charts/drawn_ids.json`, then draw the step lows (or highs) as a stepped line, the level, the FVG box, entry, stop, target and one `[CC] СЕЙЧАС:` note; save the new ids there; check with a screenshot. Never touch the user's objects.
