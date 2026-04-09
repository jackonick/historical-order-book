# historical order book

terminal based tools for replaying historical order book data from [databento](https://databento.com/) mbp-10 (market by price, 10 levels) csv exports.

two tools included:

**book.py** replays a depth of market (dom) display directly in your terminal. shows 10 levels of bid and ask depth updating tick by tick with color coded sides, spread, total depth, and book imbalance.

**heatmap.py** renders a scrolling liquidity heatmap using curses. price levels run along the y axis, time scrolls along the x axis, and color intensity represents the size resting at each level. you can watch liquidity build up, get pulled, and shift in real time.

both tools replay at actual market speed using the event timestamps from the data, with adjustable playback speed.

## why this is useful

most retail traders only see price and volume. the order book contains a lot more information about market microstructure, specifically how liquidity is distributed across price levels and how that distribution changes over time. replaying historical book data lets you study things like depth imbalance, liquidity absorption, and spoofing patterns after the fact at any speed.

## data format

these tools expect databento mbp-10 schema exported as csv. the csv must contain columns for 10 levels of bid and ask prices, sizes, and counts (`bid_px_00` through `bid_px_09`, `ask_px_00` through `ask_px_09`, etc.), plus `ts_event` and `symbol`.

you can get this data from [databento](https://databento.com/) by requesting the `mbp-10` schema for any cme/glbx instrument.

## install

```
pip install -r requirements.txt
```

on linux and macos, `curses` is built in. on windows, `windows-curses` is installed automatically via the requirements file.

## usage

### dom replay

```
python book.py --file path/to/data.mbp-10.csv --symbol ESM6
```

options:
| flag | description |
|------|-------------|
| `--file` | path to databento mbp-10 csv (required) |
| `--symbol` | instrument symbol to filter, e.g. `ESM6`, `NQM6`, `CLN6` (required) |
| `--speed` | playback speed multiplier, default `1` (real time) |
| `--start` | start time filter in utc `HH:MM:SS` format |
| `--tick-size` | tick size for the instrument, default `0.25` |

stop with `ctrl+c`.

### liquidity heatmap

```
python heatmap.py --file path/to/data.mbp-10.csv --symbol ESM6
```

same options as above, plus keyboard controls during playback:

| key | action |
|-----|--------|
| `space` | pause / resume |
| `q` | quit |
| `+` | increase playback speed |
| `-` | decrease playback speed |

color scale:

| color | size at level |
|-------|---------------|
| blue | 1 to 4 |
| green | 5 to 14 |
| yellow | 15 to 29 |
| red | 30 to 49 |
| bright red | 50+ |

## examples

replay es front month at 50x speed, starting at rth open:

```
python book.py --file glbx-mdp3-20260311.mbp-10.csv --symbol ESM6 --speed 50 --start 14:30:00
```

heatmap for cl with appropriate tick size:

```
python heatmap.py --file glbx-mdp3-20260311.mbp-10.csv --symbol CLM6 --tick-size 0.01 --speed 10
```
