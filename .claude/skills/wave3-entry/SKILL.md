---
name: wave3-entry
description: Find the start of a 3rd Elliott wave (wave 1, then wave 2 as a flat or pullback, entry on the exit from that flat with a retest of its edge on 3m), long or mirrored short, and mark the count hypothesis on the chart. Use when the user asks where wave 3 starts, how to get into wave 3, or runs /wave3-entry.
argument-hint: "[long|short] [asof Berlin time]"
---
# Start of a 3rd wave

User arguments: $ARGUMENTS (a Berlin time means replay: use only candles up to it and mention nothing later).

**Status: not tested yet.** Built from one example (09.12); the user wants an independent test later, on other days. Until then, say in the output that the skill is untested.

The method is the user's (2026-12-09): hunt the start of wave 3, treat the entry as the exit from the flat (wave 2) with a retest of its upper edge, timed on 3m. A short mirrors everything. Ends of 5th waves stay in `/wave5-end`.

Speak Russian, plain words. Give a decision framework: the count, levels, what confirms or kills it, probabilities. The user decides. Never touch orders. The count is a hypothesis, never a fact.

## 1. Data
`.venv/bin/python fetch.py` (1h, 15m, 5m) and 3m via `data/bybit.py` (`get_bybit_data("BTCUSDT", interval="3", bars=200)`). Replay: the cached `data/hist_BTCUSDT_*.csv`, cut at the replay time. Closed candles only, Berlin time. RSI, ATR, ADX/DI, EMAs from `ta/indicators.py`; profiles from `ta/profile.py` (computed estimates).

## 2. The count
1. **User's drawings first.** Read their Elliott waves on both panes (`getAllShapes()` / `getPoints()` / `getProperties().degree`), snap each point to the nearest candle extreme, and note in one line any point that lags the candles. Never edit them.
2. **Big degree** (1h/4h): where the move sits in the larger count (the user's green i-v, or the `ta.wave5` big count run with `--no-analogs --state` pointing to a scratch file, so its own state stays untouched).
3. **Inner degree** (15m, refine on 3m):
   - point 0: the extreme the move starts from;
   - wave 1: the first leg that breaks the structure. Say whether it shows five subwaves or only three; three legs can be an A, and wave 1 is often clear only in hindsight;
   - wave 2: the pullback or flat after wave 1. Mandatory: it does not pass point 0. It gives back at least 20% of wave 1 (the same rule as `/wave5-end`).
   Check the numbers with `zigzag` and `check_rules` from `ta/wave5.py`; if you disagree with them, say so and show the numbers.
4. **Alternative reading**, always one: ABC instead of 1-2, wave 3 already running, or a smaller-degree 4-5.

## 3. Flat, exit, retest (the user's entry)
- **Flat** = wave 2 range: upper edge (the wave 1 high or the flat's repeated highs) and lower edge (the wave 2 low), with prices and times.
- **Exit**: a closed 3m candle beyond the upper edge. A wick alone is not an exit. Report its volume against the 20-bar average (a grade, not a filter).
- **Entry zone**: the retest of the upper edge on 3m. Say whether the retest happened, its low, and how far it went back inside the flat.
- **Stop**: beyond the wave 2 extreme, which is the count's invalidation. Flag a stop that sits inside the extreme or only a few points beyond it.
- **Targets**: wave 3 = 1.0 and 1.618 of wave 1 measured from the end of wave 2 (CLAUDE.md extensions), plus resistance on the way (swing highs, VAH, the big-degree levels). Net R with fees (0.036% resting limit, 0.1% market); flag anything under 2R.
- **RSI** (user, 2026-12-09): the entry into wave 3 usually has RSI 40-60, not an extreme. The RSI alert extremes belong to the start of wave 1 and the end of wave 5, so the 15m alert is not required here. Report the 15m and 3m RSI at the exit and the retest; an extreme there argues against a wave 3 start (more likely the end of a move or a wave 1).

Stages: **setup** (wave 1 and wave 2 visible, flat defined) -> **exit** (closed 3m beyond the edge) -> **retest** (entry zone touched) -> **running** (wave 3 longer than wave 1) or **failed** (wave 2 extreme broken). Say the stage first.

## 4. Scenarios and clues
Long, short and flat on the parent frame, with numbers that confirm each, probabilities adding to 100% (judgement unless counted, and say so) and rough durations. Clues as in `/stress-test`: volume of wave 1 against wave 2, ADX/DI on 15m, EMAs, the big-degree position, calendar (FOMC, CPI). Fixed range profiles: wave 1, the flat, and the base before point 0, each with a `[CC]` note (range, why, POC/VAH/VAL, which scenario it supports). The flat's POC is the deeper limit if the retest overshoots.

## 5. Draw the hypothesis
1. Delete only your own ids from `charts/drawn_ids.json`.
2. **Mark the count the way the user does**: a native `elliott_impulse_wave` with all six points, the future ones projected (wave 3 at the 1.0 extension, wave 4 at 0.382 of wave 3, wave 5 = wave 1 from wave 4), set with `overrides:{color, degree}`. Use the user's degree convention: big count `degree:5` (i-v), inner count `degree:6` (1-5). Your colors: purple `#ab47bc` for the inner count, violet `#7e57c2` for the big one. Never the user's teal or yellow. If your count matches theirs, do not draw over it.
3. A `[CC] Гипотеза CC:` note next to the last real point: the count, which points are projected, and the invalidation.
4. The flat (rectangle), its upper edge, the entry zone, stop and targets with `[CC]` labels, one path arrow per scenario, one `[CC] СЕЙЧАС:` note.
5. Save the ids in `charts/drawn_ids.json`, take a screenshot, fix overlaps.

## Output
Stage and picture in the first line. Then the count (user's vs yours, the rules check), flat/exit/retest with prices and times, scenario table, levels with net R, what confirms and what kills it. At most 30 lines. End with one line that this is analysis, not financial advice.

## Example (09.12, 15m/3m)
Point 0 = 46 815 (04:15), wave 1 = 47 654 (06:24), wave 2 = 47 417 (07:45). Flat 05:00-07:45, 47 320-47 654. Exit: 3m close 08:00 at 47 694 (volume 2.2x, 3m RSI 63, 15m RSI 55); 07:54 was only a wick. Retest 08:03, low 47 618. Wave 3 high 48 587 (08:06), longer than wave 1. A limit at 47 621 filled by 3 USD: retest limits can miss by a few points.
