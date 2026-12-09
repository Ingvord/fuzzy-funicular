---
name: wave5-end
description: Find the end of a 5th Elliott wave (rising impulse -> short, falling -> long), draw the main and the last-segment counts, and re-evaluate the hypothesis on request. Use when the user asks where a wave ends, whether 5 waves are done, to update a wave count, or runs /wave5-end.
argument-hint: "[new|update|reset] [short|long] [asof Berlin time]"
---
# Find the end of a 5th wave

User arguments: $ARGUMENTS (default: `update` if `charts/wave5_state.json` exists, else `new`).

Speak Russian, plain words. The count is a hypothesis, never a fact. The engine decides the stages; do not overrule it by eye. If you disagree, say so and show the numbers.

## 1. Run the engine
```
.venv/bin/python -m ta.wave5 new    [--direction up|down] [--asof "YYYY-MM-DD HH:MM"]
.venv/bin/python -m ta.wave5 update [--asof ...]
.venv/bin/python -m ta.wave5 reset          # remove your drawings first, reset forgets their ids
```
- `short` means `--direction up` (a rising impulse ends), `long` means `--direction down`. No word: let the engine pick.
- Closed candles only. It walks every bar since the last call, so nothing is skipped.
- **Replay**: read the last bar time from the chart (`window.TradingViewApi.activeChart()` data), pass it as `--asof` (add 15 minutes if it is the open time of a closed bar). Never use candles or analogs after that time, and never mention what happened later.

## 2. Read the user's drawings
Read their Elliott waves with `getAllShapes()` / `getPoints()`; label points sit beside the candles, so snap each to the nearest extreme. Check their count with the mandatory rules. If it differs from the engine's, name the differing points and which rules each satisfies. Never edit or delete their drawings. The time position of a drawn point is not a deadline.

## 3. The rules (mirrored for a falling impulse)
- Mandatory: wave 2 stays inside the start of wave 1; wave 3 is not the shortest; wave 4 does not enter wave 1; wave 5 passes the end of wave 3. Waves 2 and 4 give back at least 20%.
- Quality, report but do not require: alternation of 2 and 4, wave 5 near 0.55-1.1 of wave 1, five subwaves inside wave 5, RSI divergence compared only between the RSI peaks of the matching waves.
- Always name one alternative reading (extended 5th, 3rd wave still running, A-B-C).

Stages: **candidate** (extreme being made) -> **signal** (closed 15m engulfing at the extreme) -> **confirmed** (15m close beyond subwave 4, with five subwaves visible). **abc** means no impulse. After three failed ends offer no entry.

## 4. On every update, lead with what changed
Three lines: **было / стало / почему**, taken from `changes`. State plainly when the earlier option was stopped out. Do not move a level after the fact.

## 5. Two options
- **A, big reversal**: only when the main impulse is in wave 5, actionable at `confirmed`, on a bounce or retest. Targets 0.5 and 0.618 of the impulse, invalidation at wave 5 = wave 1.
- **B, small correction before the turn**: on `signal`, small size. Targets subwave 4 and 0.382 of the last segment, stop just beyond the extreme.
Give both with net R. B failing does not cancel A. If no option reaches 2R, say "ждать". A stop placed beyond an obvious extreme by only a few points gets flagged.

3m is only for timing an entry the user asks for: one attempt. Do not sell or buy the breakout bar itself.

## 6. Probabilities
From `analogs` (completed five-wave moves on 1h since 2020, taken at the same retracement):
- reversal / continuation / flat in 48h, summing to 100%, as a range over the three zigzag settings, with n and typical hours
- per target: reached before the stop, and next to it **`random_walk`**, the odds of pure geometry

**An odds figure is only an edge if it beats `random_walk` by more than about 10 points. Otherwise say "преимущества нет, это просто расстояния".** Under 30 cases: "не показательно". Never carry short numbers over to the long side. Do not add filters after seeing the result. News (FOMC, CPI) is not in the analogs; check the calendar once and say so.

## 7. Clues
Volume of impulse against pullbacks, fixed range volume profiles (whole impulse, wave 5, the base; each with a note saying why that range), ADX/DI, open interest, funding, EMAs, sessions. As in the stress-test skill.

## 8. Draw
1. Delete only your own objects: `drawn_ids` in the state file and in `charts/drawn_ids.json`.
2. Mark the hypothesis the way the user does. Main count: `createMultipointShape(points, {shape:'elliott_impulse_wave', overrides:{color:'#7e57c2', degree:5}})` with the six points of `main` as `{time, price}`. Wave 3 reading has four points: add the projected 4 and 5 (wave 4 at 0.382 of wave 3, wave 5 = wave 1 from wave 4) so the full path shows. Never use the user's teal or yellow.
3. Subwaves: same with `sub`, `color:'#ab47bc'`, `degree:6`. Skip if `sub` is null.
4. A `[CC] Гипотеза CC:` note next to the last real point: the count, which points are projected, and the invalidation.
5. If the user's own count matches a layer, do not draw over it. If yours differs, draw it and add a `[CC]` note naming the difference.
6. Lines with `[CC]` labels: trigger, cancel, option targets and stops. A short `[CC]` journal note with the last change.
7. Save the new ids into `drawn_ids` of the state file and `charts/drawn_ids.json`. Take a screenshot and fix overlaps.

During Replay prefer a separate layout so the live chart stays clean.

## 9. If a position is open
Read the account panel, never click it. Check that stop and take-profit exist, match the position size and are reduce-only. Report mismatches first.

## Output
First line: verdict and stage. Then было/стало/почему, scenario table, rules check, options with R, what would change the view. At most 35 lines. End with one line that this is analysis, not financial advice.

## Limits (say them when they matter)
The engine labels differently from a human, often reads subwave 3 as a candidate end (expect one false signal even in a clean move), and in a flat it can offer option B that goes nowhere. Samples are small.
