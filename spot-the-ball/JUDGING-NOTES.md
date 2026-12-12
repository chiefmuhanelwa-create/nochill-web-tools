# How Dream Drive judges Spot the Ball

Sources:
- 20 judging videos and 3 explainer shorts from Dream Drive's YouTube channel (@dreamdrivesa)
- dreamdrive.co.za: How it works, FAQs, Terms of Play, and the result pages for competitions 1–28 (`/pages/comp-NN-result`)

## The rule that decides everything

**The winning spot (the "Judges' Position") is the plain average of five judges' picks.** It is not where the ball really was.

- Five judges each place the centre of the ball alone, in a recorded session. None sees the others' picks.
- The five X/Y coordinates are averaged. In 9 of the 10 videos where all five picks were read out clearly, the winning spot is the exact average. The odd one out was garbled in the transcript.
- The panel may drop an outlier. In every round transcribed, nobody was dropped.
- A legal representative and a Dream Drive representative oversee it (Terms, clause 7).

## The rules, from the Terms of Play

- **The game:** "using your skill to select a pixel closest to that chosen by a panel of Judges."
- **Winning:** the entry with the shortest straight-line distance to the Judges' Position wins the car it was linked to.
- **Tickets:** at most 100 paid tickets per person, per competition. Multiple accounts are banned.
- **Ties:** first, the tied players' other tickets are compared, and the one with the closer next-best ticket wins. If that doesn't settle it, the judges vote on the tied picks. If the vote is tied too, there's a new image.
- **Cash alternative:** 80% of the car's stated market value, paid within 6 months.
- **Results:** judging within 12 hours of close. Winners announced within 48 hours.
- **Not allowed:** "automated tools, bots, or scripts to submit entries." The study board submits nothing — you still place every ticket by hand — so it isn't that. Be aware the rule exists.
- **Age:** you must be 18 or older and a South African resident.

## The image

Every game image is **4416 × 3336 pixels**. The result pages say so (`SRC_W = 4416; SRC_H = 3336`).

## What the published results show (25 competitions)

| | Lowest | Highest | Average | Image centre |
|---|---|---|---|---|
| Judges' X | 1897 | 2809 | 2238 | 2208 |
| Judges' Y | 650 | 1472 | 1131 | 1668 |

- **Left–right:** the ball sits close to the middle of the image, between 43% and 64% across.
- **Height:** it's almost always in the upper half, about a third of the way down on average. Y is measured from the top.
- **Spread:** 17 of 25 Judges' Positions are within 300 pixels of the average spot.

## How close the winners were

**The winning ticket was 0 to 6 pixels from the Judges' Position in every competition. The average was 1.5 pixels. 8 of 25 winners hit the exact pixel.**

The judges themselves disagree by 120–750 pixels within one round. So:

- **Skill gets you into the zone.** Eye lines, the attacking player and the facial cues put you within a few hundred pixels of the average.
- **The zone is far bigger than the win.** To win, you have to be within about 3 pixels, and someone in the field almost always is. That last step depends on how many tickets are spread across the zone, not on reading the image better.

## How the judges read the image (their own words)

1. **Eye lines.** They draw lines from each player's eyes with the same line tool you have and look where they cross. When one player looks straight up, they use him for left–right and the other player for height.
2. **Who is winning the ball.** The ball goes closer to the attacking player: up first, arms set, aggressive. The late player counts less.
3. **How close the ball is.** A tense face, a tight mouth and narrowing eyes mean close, so they go lower. A relaxed face and wide-open eyes mean far, so they go higher. Hair hanging down means the player is still rising. "When the ball is further up, the eyeballs are a little bit bigger." (Comp 9)

## Training the board

Each result page has the game image with the Judges' Position on it, in an interactive viewer. To train the board, screenshot the whole image from a result page (not cropped), load it, draw the sight lines, and mark the Judges' Position as "Judges' ball". 25 rounds are available.

## Training results (all 25 published competitions)

I marked the point between each player's eyes on all 25 game images, then tested each competition as if it were new, using only the other 24. Competitions 1–17 had the judges' cross printed on the image, so those weren't marked blind. 18–28 were.

| Method | Median miss | Mean miss |
|---|---|---|
| Average of past Judges' Positions | 289 px | 267 px |
| Past average X, and Y = 923 px above the highest eye | **236 px** | 260 px |
| Eye positions for left–right as well | 252 px | 295 px |

- **Height:** the Judges' Position sat 923 px above the highest player's eyes on average (spread ±203 px). This is the one thing in the image that helped.
- **Left–right:** where the players stand did not help. The judges follow who is attacking the ball and where they look, not the middle of the players.
- **The gap:** the best method misses by about 236 px. Winners were within 6 px. No model built from 25 rounds closes that gap.

The images themselves are not stored in this repo. They belong to Dream Drive. Only the eye coordinates are kept, inside `index.html`.

## Checked against an outside study (Dream Drive Judging Pattern Analysis, PDF)

- **Its coordinates match.** All 27 Judges' Positions in its table match the official result pages. It added Competitions 9, 11 and 13. I checked those on the result pages and added them to the board (now 28).
- **Its accuracy claim does not hold up.** It claims a 91 px average miss on 11 photos. Those are the same photos its rules were tuned on, with per-image adjustments. Its main source is listed as "unknown_url".
- **The one real test failed.** It wrote a Competition 28 pick before the result: X 2231, Y 1035 to 1135. The judges' spot was X 2112, Y 1288. That's a miss of 194 to 280 px. The judges went 2.9 head-heights above the eyes. The study's range was 3.44 to 4.31.
- **Its rule on my eye marks:** I let it pick the better player every time, which flatters it. It still missed by 197 px median across 25 rounds. My eye model missed by 226. The past average missed by 277.
- **Where we agree:** height above the players' eyes is the only signal. Sight lines crossing in the sky mislead. Hands and arms mean nothing. In Competition 10, each judge was 94 to 220 px from the final average.
- **Conclusion:** any method misses by about 200 px, and the winners land within 6 px. Neither study closes that gap.

## Full image study (28 competitions)

For every game image I measured each player's eye point, the head size of the higher player, and how far back each head is tilted (graded 0 = looking level to 3 = head fully back). Then I tested each idea on rounds it hadn't seen. Caveat: the judges' cross is printed on comps 1–17, so the tilt grades there weren't blind.

**What holds**
- **The judges' height follows the highest player's eyes.** The judges' Y averaged 0.544 times the highest eye's Y (spread ±0.094). A fixed gap of 942 px tests about the same. The ratio is safer when players sit unusually high in the frame, because judges lift less when there is less sky.
- **The judges mostly stay between the players.** 20 of 28 spots sit between the two players left to right.
- **Recent rounds are tighter.** Comps 18–28 put X between 2031 and 2369, average 2169 (spread ±101). Comps 1–17 ranged 1897–2809.

**What fails when tested**
- **Head-height multiples (the PDF's 3.9H rule).** Lift measured in head-heights varied more (1.2H to 5.5H) than lift measured in pixels.
- **Going above the steepest-tilted or highest player.** It's worse than the past-average X. The judges were within 120 px of a player's eyes in only 13 of 28 rounds.
- **Tilt and sight lines.** Head tilt barely relates to height (r = 0.29). It's not enough to beat the simple rule.
- **Winners' picks.** They tell you nothing beyond the judges' spot. They sit 0–6 px from it.

**Best tested method:** X = average of past judges' X, Y = 0.544 × highest eye's Y. It missed by 172 px (median) on comps 18–28 when predicted using only earlier rounds. Winners were within 6 px.

## Untested ideas, now tested

Scripts are in `study/`. They need `pip install mediapipe opencv-python-headless numpy pillow`, the MediaPipe `face_landmarker.task` model, and the game images in `$STB_DATA/dd/hi/cNN`. Dream Drive's images aren't stored here.

| Idea | Result |
|---|---|
| **Automatic head direction (MediaPipe face model)** | **Works for left–right.** The way the players' faces lean matches how far the judges move off the players' midpoint: r = 0.88 overall, 0.86–0.96 in every era. Predicting comps 18–28 from earlier rounds, the left–right miss fell from 117 px to 68 px. Total miss fell from 172 px to 122 px. |
| Automatic head pitch for height | Fails. r = −0.05. |
| Sight lines crossing point | Fails badly. 288–692 px median miss. Rays from upward faces run nearly parallel. |
| Edit marks (noise and recompression error) on the six full-size images (23–28) | Fails. The strongest anomaly landed 266 to 2421 px from the judges. Nothing visible around the judges' spot. |
| Even ticket spread around the best prediction | Comp 28 (15 tickets): 38 px vs your 84 px. Comp 27 (6): 98 px vs your 43 px. Comp 26 (2): 121 px vs your 199 px. It never gets near the winners' 0–2 px. |
| Deep-learning model trained on real ball photos | Not testable here. No labelled football photo set, no GPU. It would also learn where real balls are, and the judges don't pick the real ball. |

**Best method now:** X = players' midpoint + 51 + 1143 × average face lean. Y = 0.544 × highest eye's Y.

**Competition 29 with it:** the face lean is −0.13 (green bib) and −0.74 (orange). That gives X 1812, Y 799. Caution: the lean of −0.43 is past anything in rounds 12–28 (−0.39 to +0.30), and it was read from a phone screenshot, not the full image. The nearest case is Competition 28, where the judges went directly above the left player. On Competition 29, that would be X 2073.

**On the board:** tap each player's eyes, then press "Read face direction". The board loads the same MediaPipe face model in the browser, which needs internet the first time. It draws each face's lean and an orange guess. On Competition 28 it read the same leans as the study (−0.063 and −0.720). On the Competition 29 phone screenshot it read −0.12 and −0.80, which gives X 1783, Y 799. The Python study got X 1812 from the same screenshot, so small images move the answer by about 30 px.

## Replay of comps 1–28 through the board (study/backtest.py)

**Board as shipped, every round.** No round within 6 px. Closest: comp 21 (54 px), comp 12 (75), comps 6 and 25 (80).
Worst: comp 3 (615), comp 1 (474). Comps 12–28 were used to set its numbers, so their scores flatter it.

**Honest scores** (a round is never used to predict itself):

| Test | Board rule | Past-average baseline |
|---|---|---|
| Each round from the other 27 | 243 px | 250 px |
| Rounds 12–28 from earlier rounds | 239 px | 174 px |
| Rounds 18–28 from rounds 12 onward | 147 px | 199 px |

**What the replay taught.**
- The face-lean link holds in both halves: r 0.95 in comps 1–11, r 0.89 in 12–28. Same slope, roughly.
- The offset moved. In 1–11 the judges sat about 270 px left of where 12–28 would put them.
  Mix the two eras and the rule gets worse than the baseline. Fit on recent rounds only and it beats it.
- Fix tested: slope from all rounds, offset from the last 6 rounds. Rounds 18–28: 123 px (left–right 62).
  The shipped board: 147 px (left–right 68). 11 rounds, a few rounds' difference. Not a clear win, so the board is unchanged.
- Height is now the bigger error: up–down misses 120–145 px vs left–right 60–100. The judges' height ratio
  ran from 0.37 to 0.73. Nothing tested predicts it: a straight line on eye height, head pitch, recent rounds only.
- Zero rounds within 6 px under any version. Zero within 50 px under the board.

## The five judges, pick by pick (study/judges.py)

From the judging videos: all five individual picks for 13 rounds (9–16, 18–21, 23), 65 picks. Judges are letters, not names.
Garbled numbers were solved from the published average and are flagged.

**How far apart the judges are.**
- Within one round they spread a median 131 px left–right and 193 px up–down.
- So their five-pick average moves about 105 px by chance alone. No model can reliably beat that.
- A single real judge lands a median 190 px from the final average. Closest ever: 44 px.
- The board's honest miss (about 150 px) is already closer than a typical judge, and not far above the 105 px floor.

**What they say they use** (mentions across 17 videos): eyes and eye lines 235 · body and shoulders 77 · head and
forehead 62 · legs, feet and jump 41 · who is winning the ball 40 · face expression 36 · arms and hands 35 ·
experience and feel 33 · neck 4 · hair 4 · shadow 0. Hair barely features.

**Each judge's habit** (vs the final average, judges with 3+ rounds): D picks high (−226 px), E high (−160),
B low (+164). Left–right habits are small, except K (−147) and H (+102).
Knowing the panel improved height in only 7 of 13 rounds, and the panel isn't known until after entries close. Not used.

**Five cue-based judges, averaged.** Built an eye-line judge, face-lean judge, attacker judge, history judge and
recent-lean judge, then averaged them like the real panel. Rounds 18–28: 177 px, worse than the face-lean judge alone (147).
Averaging only helps when each judge is decent. The eye-line (621 px) and attacker (291 px) judges are not.

**What changed on the board.** X is now 2/3 face-lean pick + 1/3 past average X (2245). It cut the left–right miss in every test:
forward 18–28 68 → 48 px, forward 16–28 73 → 53, each-from-the-other-27 80 → 66. A strong lean over-shoots on its own.
The board now draws the sweet spot: a solid ring (150 px, half of past Judges' Positions landed inside in forward testing)
and a dashed ring (330 px, 80%). Based on 13 rounds, so treat the rings as rough.
Competition 29 with this rule: X about 1937–1956, Y 799.
