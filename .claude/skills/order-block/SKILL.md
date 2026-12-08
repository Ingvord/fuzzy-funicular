---
name: order-block
description: Order block of an impulsive move (the last opposite candle before a rally that broke the last swing high, or the mirror for a drop), limit entry on the return to it, target the move's extreme. Use when the user runs /order-block or asks where to enter after a sharp move instead of chasing it.
argument-hint: "[long|short] [3|15] [replay time]"
---
# /order-block: ордерблок рывка

User arguments: $ARGUMENTS. Speak Russian, plain words. Never touch orders.

Source: the user's video "Не покупайте вдогонку на скачках" (2026-12-08). Long:
1. Find the start of the rally: the last red candle before it is the order block. If its wick swept an earlier low (for example the morning low), that is a plus.
2. Check it: the rally goes in large candles and **breaks the last high**. No break: it is just a candle.
3. Do not buy the highs. Limit on the order block and wait (hours are normal; the video's fill came at the NY open).
4. Stop under the order block low, target the high of the rally.
Short is the mirror.

## Engine
```
.venv/bin/python -m ta.smc scan --setup orderblock [--tf 15|3] [--asof "YYYY-MM-DD HH:MM"]
.venv/bin/python -m ta.smc backtest --setup orderblock [--tf 15|3]
```
Default 15m. The engine takes the move as impulsive when the close above the pivot high comes within 10 bars of the swing low and the move is at least 2 ATR; limit at the block high, stop 0.1 ATR under its low, the order lives 96 bars, a close under the block cancels it. `swept_low` reports the plus from step 1. The thresholds are the assistant's.

## History (2025 to 2026-12-08, net of fees, per trade)
15m: long -0.24R (n=869), short -0.18R (n=922); hit rate equals the random walk. 3m: -0.44 / -0.40R. Mechanically no edge. Say it every time, next to fresh `backtest` numbers.

## Answer
First line: есть живой ордерблок / ждёт налива / мёртв / нет. Then the block (prices, Berlin time), the broken high, swept low yes or no, entry, stop, target, net R, the 15m RSI, and the history line. Under 2R: "не торговать". End with one line that this is analysis, not financial advice.

## Draw
Main layout `https://www.tradingview.com/chart/Ltgut0wq/` (15m pane is `TradingViewApi.chart(1)`). Delete only ids in `charts/drawn_ids.json`, then draw the block as a box from its candle to now, the broken high, entry, stop, target and one `[CC] СЕЙЧАС:` note; save the new ids; check with a screenshot. Never touch the user's objects.
