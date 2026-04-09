import sys
import os
import polars as pl
import time
import argparse
from datetime import datetime

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    os.system("")

RED = "\033[91m"
GREEN = "\033[92m"
DIM = "\033[90m"
BOLD = "\033[1m"
RESET = "\033[0m"


def load_data(file_path, symbol, start_time):
    df = pl.read_csv(file_path)
    df = df.filter(pl.col("symbol") == symbol)
    if start_time:
        df = df.filter(pl.col("ts_event").str.slice(11, 8) > start_time)
    return df


def get_delay(df, row, speed):
    if row >= len(df) - 1:
        return 0
    current = df[row, "ts_event"]
    next_ts = df[row + 1, "ts_event"]
    fmt = "%Y-%m-%dT%H:%M:%S.%fZ"
    try:
        dt_current = datetime.strptime(current[:26] + "Z", fmt)
        dt_next = datetime.strptime(next_ts[:26] + "Z", fmt)
        delay = (dt_next - dt_current).total_seconds()
        return min(delay / speed, 2) if delay > 0 else 0
    except ValueError:
        return 0


def main():
    parser = argparse.ArgumentParser(description="Historical DOM Replay")
    parser.add_argument("--speed", type=float, default=1, help="Playback speed multiplier (default: 1)")
    parser.add_argument("--file", required=True, help="Path to Databento MBP-10 CSV file")
    parser.add_argument("--symbol", required=True, help="Instrument symbol to filter (e.g. ESM6)")
    parser.add_argument("--start", default=None, help="Start time UTC filter, HH:MM:SS (e.g. 14:30:00 for 9:30 ET)")
    parser.add_argument("--tick-size", type=float, default=0.25, help="Tick size for the instrument (default: 0.25)")
    args = parser.parse_args()

    df = load_data(args.file, args.symbol, args.start)
    print(f"Loaded {len(df):,} book updates for {args.symbol}")
    print(f"Speed: {args.speed}x | Press Ctrl+C to stop\n")
    time.sleep(1)

    tick_size = args.tick_size

    for row in range(len(df)):
        print("\033[H")

        mid = (df[row, "ask_px_00"] + df[row, "bid_px_00"]) / 2
        date = df[row, "ts_event"][:10]
        timestamp = df[row, "ts_event"][11:19]
        print(f"{BOLD}  {args.symbol}  |  {date}  |  Mid: {mid:.2f}  |  {timestamp}  |  {args.speed}x{RESET}\033[K")
        print(f"\033[K")

        for i in range(9, -1, -1):
            px = df[row, f"ask_px_{i:02d}"]
            size = df[row, f"ask_sz_{i:02d}"]
            bar = "█" * min(size, 60)
            print(f"{RED}  ask {px:>8.2f}  {bar:60s}  ({size})\033[K{RESET}")

        spread = df[row, "ask_px_00"] - df[row, "bid_px_00"]
        total_bid = sum(df[row, f"bid_sz_{i:02d}"] for i in range(10))
        total_ask = sum(df[row, f"ask_sz_{i:02d}"] for i in range(10))
        imbalance = total_bid / (total_bid + total_ask) * 100 if (total_bid + total_ask) > 0 else 50

        print(f"{DIM}  {'─' * 72}\033[K{RESET}")
        print(f"  Spread: {spread:.2f} ({int(spread / tick_size)} ticks)  |  Bid depth: {total_bid}  Ask depth: {total_ask}  |  Imbalance: {imbalance:.0f}% bid\033[K")
        print(f"{DIM}  {'─' * 72}\033[K{RESET}")

        for i in range(10):
            px = df[row, f"bid_px_{i:02d}"]
            size = df[row, f"bid_sz_{i:02d}"]
            bar = "█" * min(size, 60)
            print(f"{GREEN}  bid {px:>8.2f}  {bar:60s}  ({size})\033[K{RESET}")

        delay = get_delay(df, row, args.speed)
        if delay > 0:
            time.sleep(delay)


if __name__ == "__main__":
    main()
