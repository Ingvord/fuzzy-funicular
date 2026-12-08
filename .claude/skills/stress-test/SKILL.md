---
name: stress-test
description: Stress-test the user's trade idea before agreeing with it. Use whenever the user proposes or asks to confirm an idea, level, direction or wave count ("shall we go to X?", "I think...", "correct?!", "давай лонг", "правильно?"), or runs /stress-test.
argument-hint: "[idea]"
---
# Stress test: try to break the idea before agreeing

User arguments: $ARGUMENTS (if empty, take the last idea the user proposed).

Speak Russian, plain words. The default answer is "not proven". Agreement has to be earned.

## 1. State the idea in numbers
Direction, entry, stop, target, and what the user claims ("5 waves done", "we go to 56 150"). If a number is missing, propose one and mark it as yours. Judge the idea as the user stated it: do not quietly swap in a better entry or stop and then approve that.

**Time is yours to estimate.** Where a drawing places a point on the time axis is not a deadline. Never reject an idea for its drawn timing. Estimate how long each target takes from analogs (median and the 25-75% range of hours) and report it.

## 2. Look before you judge
Use candles no older than 5 minutes (closed bars only). The parent frames (1h and 4h) set the scenarios, 15m gives the RSI alert and the place, 3m gives the entry trigger (`ta.entry3`). A 3m signal without a 15m alert does not count; never use 1m. Compute your own levels first, then compare them with the user's. A level that merely matches theirs is not evidence if it is one of many Fibo ratios.

If the idea rests on a wave count (end of a 5th wave), run the `wave5-end` skill's engine and use its stages and levels. Next to every historical probability give the random-walk odds of the same distances; without a margin over it there is no edge.

## 3. Three scenarios on the parent frame
Before testing the idea, lay out all three outcomes on the parent frame (1h and 4h for a 15m idea):
- **long**: continuation or reversal up
- **short**: continuation or reversal down
- **stall**: flat, price stays inside a range

For each one: define it with numbers (range edges, the level and close condition that confirm it), give a probability and an expected duration, and list the clues for it. The three probabilities add up to 100%. Take probabilities from analogs or a backtest and say the sample size; label any judgement on top as judgement. Do not skip the scenario the user did not mention.

Look for clues in: structure on 1h/4h, volume profiles, volume of impulse against pullback legs, RSI/ADX and divergence, wave counts (the user's drawings first), open interest and funding, MA clusters, calendar and sessions. A clue that fits all three scenarios is not a clue.

Put the clues on the chart as short `[CC]` notes next to the place they come from, each marked ЛОНГ, ШОРТ or ФЛЭТ.

## 4. Fixed range volume profiles
Use them extensively: at least the current impulse, the move before it, and the base or range price came from. Draw the native ones on the chart. Next to **each** profile put a `[CC]` note that says:
- the range (start and end, Berlin time, and which swing or base it is)
- why this range and not another
- what it shows (POC, VAH/VAL, thin zones) and which scenario it supports

If a different reasonable range moves the POC enough to change the conclusion, say so. Computed values come from `ta/profile.py` and are estimates. Never move or delete the user's own profiles.

## 5. At least three counterarguments
Build them from the gathered clues: test the idea against the strongest clues of the other two scenarios.
Write them as if you held the opposite position and had money on it. Take them from at least three different groups, strongest first:
- trend: the idea fights 15m structure, DI/ADX or the EMAs
- location: entry in the middle of the range, resistance or support in front of the target
- trigger: no closed engulfing, volume under 1.5x, no divergence, bar still open
- risk: net R under 2, stop inside one ATR or just beyond obvious liquidity
- alternative reading: another count or pattern explains the same candles equally well
- time and events: news, session open (not the drawn timing of a wave point)

Straw men do not count. If a rule is broken, say it is broken; "only slightly" or "news wick" is not a refutation.

## 6. Try to refute each one
For each counterargument name the exact test (price, frame, close condition, number) and give one status:
- **снят**: data already on closed candles refutes it
- **стоит**: data supports it
- **не проверен**: needs a future close or missing data

A hope, a later trigger or "if it closes above" does not refute anything. Never move a threshold after seeing the result.

## 7. Verdict
- **Согласен**: all counterarguments are снят and net R is at least 2.
- **Условно**: none of the fatal ones стоит, some are не проверен. List what must happen. This is not an entry.
- **Не согласен**: any fatal counterargument стоит (rule violation, net R under 2, no trigger while the user wants to enter now). Say "skip".

Also give the strongest opposite scenario with its own level, and one honest line on what would change your mind.

## 8. Check yourself
- Did you call the opposite earlier in this session? If so, say it and name the new data. If there is no new data, you are following the user: change the verdict back.
- Did the price just move hard in the user's favour? A move is not confirmation without a closed bar and volume.
- Did earlier calls in this session fail? Say which, briefly, when it affects confidence.

## Output
1. Verdict in the first line.
2. Table: сценарий (лонг / шорт / флэт) | вероятность | подтверждение | срок | главные улики.
3. Table: № | контраргумент | тест | статус.
4. Entry/stop/target and net R (fees: 0.036% resting limit, 0.1% anything filling at once), only if not "Не согласен".
5. Opposite scenario, what changes the verdict.

Keep the text under about 35 lines; the detail of clues and profile ranges lives in the chart notes. Then draw as the usual rules require: scenario levels, profiles with their notes, clue notes. For "Не согласен" draw no entry for the rejected idea. Verify notes do not overlap. End with one line that this is analysis, not financial advice.
