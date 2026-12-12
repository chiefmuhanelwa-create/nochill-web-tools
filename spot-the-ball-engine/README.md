# spot-the-ball-engine

Multimodal Spot-the-Ball engine for Dream Drive: ingests past rounds, mines the judging transcripts,
reads players' bodies and faces, backtests with strict leave-one-out, and predicts a new image in a local app.

## Run it

```bash
pip install -r requirements.txt
python tools/collect_raw.py --src <study scratch folder> --study ../spot-the-ball/study --names <judge_names.json>   # builds ./raw_data/
python -m src.ingest_and_mine build      # data/master_dataset.json + .csv
python -m src.vision_features            # players, gaze, maps per image (cached in data/features/)
python -m src.backtest                   # reports/backtest_results.csv + reports/backtest_plots/
python -m src.train                      # models/engine.pkl for the app
python scripts/build_judge_brain.py     # spot-the-ball/rounds_db.json, loaded by the board on start
uvicorn server:app --port 8000          # the board + engine: open http://localhost:8000
streamlit run app.py                    # optional analyst app
```

The board (`../spot-the-ball/index.html`) works on its own in browser mode. When it finds the server it switches
the engine on: automatic players, heatmap, forensic layer, 90% ellipse, spread tickets (1/3/5/10/16) with copy and
CSV, and the reasoning panel with the most similar past rounds and the judges' own lines. Tapping eyes overrides
detection and re-runs the engine on those heads. The board can also point at a server elsewhere with `?api=<url>`.

Fix a coordinate: `python -m src.ingest_and_mine edit 9 --judge 2022 1026 --winner 2021 1025` (or the form in tab 3).
Synthetic rows from your own football photos: put them in `data/pretrain_raw/`, run
`python -m src.pretrain_synthetic`, then `python -m src.train --with-synthetic`.

`raw_data/`, `reports/backtest_plots/` and `data/features/` are git-ignored: the images are Dream Drive's and the
raw transcripts name real people. Judges appear everywhere else as letters A–L.

## What's inside

| Module | Does |
|---|---|
| `src/ingest_and_mine.py` | Merges results, images, transcripts and notes. Mines action type, dominant cue, offset rule and each judge's cues. |
| `src/vision_features.py` | MediaPipe pose (33 keypoints) and face on the whole frame, overlapping crops and upscaled tiles. Head direction per player, gaze convergence map, ball size from body scale, high-pass residual map. |
| `src/model.py` | Branch A: heatmap from past judges' spots, gaze map, height band and residual map, weights picked by inner leave-one-out. Branch B: ridge + shallow gradient boosting predicting the judges' offset from the players. Fused into one probability surface; soft-argmax pick; k-means ticket spread. |
| `src/backtest.py` | Leave-one-out over every round, against the judges' and the winner's picks, for 1, 5, 10 and 16 tickets. |
| `app.py` | Upload and predict, backtest scorecard, dataset and transcript explorer. |

All coordinates use Dream Drive's 4416 × 3336 grid (the result pages' `SRC_W`/`SRC_H`), whatever size the photo is.

## Notes on the build

- No pretrained ConvNeXt, ResNet or YOLO weights can be downloaded in the environment this was built in, and 28 rounds
  cannot train a deep network from scratch. Branch A is therefore a fusion of measured maps, not a CNN.
- The player finder found every hand-marked player in 26 of 28 past images. If it misses one, type head positions in the app.

## Leak found and closed

The result-page images for comps 1–22 carry Dream Drive's green judges' cross. An early run of the forensic layer
"found" the answer by finding that cross (median 179 px, fake). `remove_reveal_marks` now paints the cross and its
outline out of every past image before analysis and restores the grain, so the forensic layer reads the cleaned
1–22 the same as the never-marked 23–28. All numbers below are after the fix.

## Backtest (leave-one-out, 28 rounds)

| | Median distance to the Judges' Position |
|---|---|
| AI pick | 221 px (left–right 103, up–down 141; mean 262, best 50) |
| Plain baseline (past average X, height ratio) | 255 px |
| Best of 3 tickets | 140 px |
| Best of 5 tickets | 118 px |
| Best of 10 tickets | 88 px |
| Best of 16 tickets | 66 px |

The forensic layer and the similar-round calibrator are wired in, with weights chosen by inner leave-one-out.
Both came out at 0 in every fold: on these 28 rounds neither helped, so neither moves the pick.

Rounds with a ticket within 6 px (a winning distance): 0 of 28 at every ticket count.
