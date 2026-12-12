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
streamlit run app.py
```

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

## Backtest (leave-one-out, 28 rounds)

| | Median distance to the Judges' Position |
|---|---|
| AI pick | 253 px (left–right 94, up–down 168) |
| Plain baseline (past average X, height ratio) | 251 px |
| Best of 5 tickets | 123 px |
| Best of 10 tickets | 94 px |
| Best of 16 tickets | 86 px |

Rounds with a ticket within 6 px (a winning distance): 0 of 28 at every ticket count.
