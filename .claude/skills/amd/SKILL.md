---
name: amd
description: AMD / two-touches (swept double top or bottom) check with an engine, historical odds and tracking, drawn on a separate TradingView layout; "/amd clean" removes the drawings and closes that tab.
disable-model-invocation: true
argument-hint: "[long|short] [replay time] | clean"
---
# AMD / two touches

User arguments: $ARGUMENTS

If the arguments are `clean`, run only section 6. Otherwise run sections 1 to 5.

Speak Russian, plain words. Only annotate; never place, modify or cancel orders, connect brokers, or touch the order panel. Invoking this skill is the user's permission to create the AMD layout copy, to delete drawings inside it (subject to the sync check) and to close the AMD tab. For `/amd`, these drawing rules replace the ones in CLAUDE.md: never draw on or clean the main layout, and never touch `charts/drawn_ids.json`.

State file: `charts/amd_state.json`, shared with the engine: `{"source_url","layout_url","tab_id","ids","drawn_at","engine"}`. Keep the `engine` key when you write the others.

## 1. Run the engines
```
.venv/bin/python -m ta.amd update [--direction short|long] [--asof "YYYY-MM-DD HH:MM"]
.venv/bin/python -m ta.amd new    [...]     # forget the tracked setup and pick again
.venv/bin/python -m ta.amd backtest         # all history, both sides
```
- No state yet: use `new`. `short` is a swept double top, `long` the mirrored double bottom. No word: `update` keeps the tracked side, `new` takes the freshest pattern of the two.
- Stages come from the engine. Do not overrule them by eye; if you disagree, say so with numbers.
- **Replay**: pass the chart's last closed bar time as `--asof` and never mention anything later.

| Stage | Meaning |
|---|---|
| ceiling | one top only: "ещё не паттерн" |
| A | second touch within 0.25 ATR after a pullback of at least 1 ATR |
| M | wick above the ceiling, close back below (sweep) |
| D | close below the neck (lowest low between the tops); entry zone is the FVG, else the order block |
| trade | zone retested; stop above the sweep wick, target the previous UTC day low |

Dead: close above the ceiling, neck broken without a sweep, new high above the sweep after the break, or no progress for 48 bars. The thresholds are the assistant's tolerances, not part of any source method.

**Second mode, range + POC** (video "Простой механизм из все того же смартмани", 2026-12-08). Long; short mirrored:
A = price stands in a range; fixed range volume profile over it gives the POC. M = a sweep below the range and a close back inside. Then price closes above the POC: do not follow it. Enter on a bullish close after price tests the POC from above; stop under the sweep low; target the external high above the range.
```
.venv/bin/python -m ta.smc scan --setup amd_poc [--tf 15|3] [--asof ...]
.venv/bin/python -m ta.smc backtest --setup amd_poc [--tf 15|3]
```
`watch.state`: `M` (swept, waiting for the POC break) or `break` (waiting for the retest). Range = 32 bars no wider than 4 ATR; the thresholds are the assistant's. History 2025 to 2026-12-08 on 15m: long -0.14R (n=171), short -0.18R (n=132), hit rate under the random walk; 3m -0.32R. Report both modes; when they disagree, show both.

Why ranges matter (video "Крупный капитал не может купить большой объем", theory only): a large player cannot buy at market without moving price, so it builds the position inside one range around an average price, often shakes out the traders who bought its edge, then reprices in an impulse. Treat this as the story behind A-M-D, not as evidence; the engine states are hypotheses about price, not proof of anyone's intent.

## 2. Tab and layout
- Call `tabs_context_mcp` (with `createIfEmpty: true` if there is no group) and work in a new tab, without asking.
- If the state has `layout_url`, open it and reuse it. Otherwise copy `source_url` (else the `chart` URL in `charts/drawn_ids.json`) with "Make a copy", name it `AMD [CC]`, confirm the URL differs, save both. If TradingView refuses, report the exact message and stop. Do not buy anything and do not fall back to the main layout.
- Default `BYBIT:BTCUSDT.P`, 15m. Before any deletion confirm the tab shows the AMD layout.

## 3. Clean the AMD layout
Sync check first: create one `[CC] AMD sync test` text, save, open the source layout in a temporary tab and look for it, then remove it and close that tab.
- Not visible in the source: remove all drawings in the AMD layout. Keep indicators.
- Visible: delete only objects tagged `[CC] AMD` or listed in state `ids`, and say the others stay.

## 4. Draw
Use `window.TradingViewApi.activeChart()` (CLAUDE.md "How to draw"). Every text starts with `[CC] AMD`. Draw only what the stage supports:
- A: ceiling and neck lines from the ceiling bar, a zigzag through ceiling, neck and second touch.
- M: marker at the sweep, `[CC] AMD M | SWEEP <price>`.
- D / trade: neck break marker, entry zone rectangle (purple FVG or green/red OB), stop, target.
- One note `[CC] AMD СЕЙЧАС: <what to do and the exact trigger>`. A projected path is dashed.
- If another setup is still alive (`other_alive`), show only its levels with one short label.
Save the ids to state `ids`, take a screenshot, fix collisions, save the layout. If the screenshot fails, say that labels are unverified.

## 5. Report
First line: **жив / мёртв / ещё не паттерн**, side and stage. Then:
1. было / стало / почему, from `change` (skip on a first run).
2. Probability from `analogs`: share reaching TP1 (neck) and TP2 (previous day extreme) before invalidation, each next to `random_walk` and n. An edge exists only if it beats the random walk by more than about 10 points; otherwise say "преимущества нет". Under 30 cases: "не показательно". Always add the `trades_2R` average net R of this setup in history, negative or not.
3. Evidence for and against: volume on the second top, RSI on it against the first, engulfing only after a move with the pattern (ideally at a 5th-wave point), previous day high/low and liquidity, open interest, 1h ADX/DI and EMA 200, FOMC/CPI from the calendar (check once).
4. Levels: entry zone, stop, target, net R. `tradable: false` means "паттерн жив, но не торговать".
5. Next step: the one event that confirms and the one that kills it.

At most 25 lines. The engine states are hypotheses about price structure, not proof of anyone's intent. End with one line that this is analysis, not financial advice. No promise to monitor: the user runs `/amd` again for an update. Leave the tab open.

## 6. `/amd clean`
1. Open the AMD tab from state; if gone, open `layout_url` in a new tab. No `layout_url`: say there is nothing to clean and stop.
2. Remove the drawings as in section 3, confirm with `getAllShapes()` and a screenshot.
3. Save the layout so closing cannot raise an "unsaved changes" dialog.
4. Close the AMD tab, and only that tab.
5. Set `ids` to `[]` and `tab_id` to `null`, run `.venv/bin/python -m ta.amd reset`. Keep `layout_url`.
6. Report in one or two sentences what was removed.
