import polars as pl
import curses
import time
import argparse
from datetime import datetime
from collections import deque


def load_data(file_path, symbol, start_time):
    df = pl.read_csv(file_path)
    df = df.filter(pl.col("symbol") == symbol)
    if start_time:
        df = df.filter(pl.col("ts_event").str.slice(11, 8) > start_time)
    return df


def get_book(df, row):
    book = {}
    for i in range(10):
        bid_px = df[row, f"bid_px_{i:02d}"]
        bid_sz = df[row, f"bid_sz_{i:02d}"]
        ask_px = df[row, f"ask_px_{i:02d}"]
        ask_sz = df[row, f"ask_sz_{i:02d}"]
        if bid_px > 0:
            book[bid_px] = ("bid", bid_sz)
        if ask_px > 0:
            book[ask_px] = ("ask", ask_sz)
    return book


def size_to_color(size):
    if size >= 50:
        return 6  # bright white on red — huge
    elif size >= 30:
        return 5  # black on red — large
    elif size >= 15:
        return 4  # black on yellow — medium
    elif size >= 5:
        return 3  # black on green — small
    elif size >= 1:
        return 2  # black on dark blue — tiny
    return 1  # empty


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


def main(stdscr, df, args):
    # curses setup
    curses.curs_set(0)
    curses.start_color()
    curses.use_default_colors()
    stdscr.nodelay(True)  # non-blocking getch for key input

    # color pairs: (foreground, background)
    curses.init_pair(1, curses.COLOR_WHITE, -1)            # empty
    curses.init_pair(2, curses.COLOR_WHITE, curses.COLOR_BLUE)     # tiny
    curses.init_pair(3, curses.COLOR_BLACK, curses.COLOR_GREEN)    # small
    curses.init_pair(4, curses.COLOR_BLACK, curses.COLOR_YELLOW)   # medium
    curses.init_pair(5, curses.COLOR_WHITE, curses.COLOR_RED)      # large
    curses.init_pair(6, curses.COLOR_YELLOW, curses.COLOR_RED)     # huge
    curses.init_pair(7, curses.COLOR_CYAN, -1)             # header
    curses.init_pair(8, curses.COLOR_WHITE, curses.COLOR_MAGENTA)  # mid marker

    height, width = stdscr.getmaxyx()
    tick_size = args.tick_size
    header_rows = 3
    levels = height - header_rows  # price rows available
    heatmap_start_col = 10  # columns 0-9 for price labels, rest for heatmap
    heatmap_width = width - heatmap_start_col - 1

    # history buffer: each entry is a book snapshot (dict of price -> (side, size))
    history = deque(maxlen=heatmap_width)

    # track the anchor price (smoothed mid) so the display doesn't jump around
    anchor_mid = (df[0, "ask_px_00"] + df[0, "bid_px_00"]) / 2

    # sample rate: skip rows to avoid overwhelming the display
    # at RTH there are thousands of updates per second — we sample every Nth
    total_rows = len(df)
    sample_interval = max(1, total_rows // (heatmap_width * 50))

    paused = False
    speed = args.speed

    for row in range(total_rows):
        # check for key input
        key = stdscr.getch()
        if key == ord("q"):
            return
        elif key == ord(" "):
            paused = not paused
        elif key == ord("+") or key == ord("="):
            speed = min(speed * 2, 1000)
        elif key == ord("-"):
            speed = max(speed / 2, 0.01)

        if paused:
            stdscr.addstr(0, 0, " PAUSED (space to resume, q to quit)".ljust(width - 1), curses.color_pair(7))
            stdscr.refresh()
            time.sleep(0.05)
            continue

        book = get_book(df, row)
        mid = (df[row, "ask_px_00"] + df[row, "bid_px_00"]) / 2

        # smooth anchor towards current mid
        anchor_mid = anchor_mid * 0.95 + mid * 0.05

        # snap anchor to tick grid
        anchor = round(anchor_mid / tick_size) * tick_size
        top_price = anchor + (levels // 2) * tick_size

        # add current book to history
        history.append(book)

        # --- draw header ---
        timestamp = df[row, "ts_event"][11:19]
        spread = df[row, "ask_px_00"] - df[row, "bid_px_00"]
        total_bid = sum(df[row, f"bid_sz_{i:02d}"] for i in range(10))
        total_ask = sum(df[row, f"ask_sz_{i:02d}"] for i in range(10))

        header1 = f" {args.symbol}  Mid: {mid:.2f}  Spread: {spread:.2f}  |  {timestamp}  |  {speed}x  [space]=pause [q]=quit [+/-]=speed"
        header2 = f" Bid depth: {total_bid:>4}  Ask depth: {total_ask:>4}  |  Row: {row + 1:,}/{total_rows:,}"

        try:
            stdscr.addstr(0, 0, header1[:width - 1].ljust(width - 1), curses.color_pair(7))
            stdscr.addstr(1, 0, header2[:width - 1].ljust(width - 1), curses.color_pair(7))
            stdscr.addstr(2, 0, ("─" * (width - 1)).ljust(width - 1), curses.color_pair(1))
        except curses.error:
            pass

       
        for y in range(levels):
            price = top_price - y * tick_size
            screen_row = y + header_rows

            if screen_row >= height:
                break

           
            label = f"{price:>8.2f} "
            try:
               
                if abs(price - mid) < tick_size / 2:
                    stdscr.addstr(screen_row, 0, label, curses.color_pair(8))
                else:
                    stdscr.addstr(screen_row, 0, label, curses.color_pair(1))

                
                col = heatmap_start_col
                empty_color = curses.color_pair(1)

                for snap_idx in range(heatmap_width):
                    if col >= width - 1:
                        break

                    if snap_idx < len(history):
                        snap = history[snap_idx]
                        if price in snap:
                            side, size = snap[price]
                            color = curses.color_pair(size_to_color(size))
                            stdscr.addstr(screen_row, col, "█", color)
                        else:
                            stdscr.addstr(screen_row, col, " ", empty_color)
                    else:
                        stdscr.addstr(screen_row, col, " ", empty_color)
                    col += 1

            except curses.error:
                pass

        stdscr.refresh()

        delay = get_delay(df, row, speed)
        if delay > 0:
            time.sleep(delay)


def run():
    parser = argparse.ArgumentParser(description="DOM Heatmap")
    parser.add_argument("--speed", type=float, default=1, help="Playback speed (default: 1)")
    parser.add_argument("--file", required=True, help="Path to Databento MBP-10 CSV file")
    parser.add_argument("--symbol", required=True, help="Instrument symbol to filter (e.g. ESM6)")
    parser.add_argument("--start", default=None, help="Start time UTC filter, HH:MM:SS (e.g. 14:30:00 for 9:30 ET)")
    parser.add_argument("--tick-size", type=float, default=0.25, help="Tick size for the instrument (default: 0.25)")
    args = parser.parse_args()

    print(f"Loading {args.file}...")
    df = load_data(args.file, args.symbol, args.start)
    print(f"Loaded {len(df):,} book updates for {args.symbol}")
    print("Starting heatmap...")
    time.sleep(1)

    curses.wrapper(lambda stdscr: main(stdscr, df, args))


if __name__ == "__main__":
    run()
