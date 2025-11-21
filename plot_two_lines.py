#!/usr/bin/env python3
"""
Plot two line series from input (x, y) points where x is a date and y is a number.

Usage examples:
  python plot_two_lines.py \
    --series1 "2025-01-01:10;2025-01-05:12;2025-01-10:9" \
    --series2 "2025-01-02:8;2025-01-06:15;2025-01-10:7" \
    --label1 "Series A" --label2 "Series B"

Date format: YYYY-MM-DD (default). You can override with --date-format.
"""

import argparse
from datetime import datetime
from typing import List, Tuple

import matplotlib.pyplot as plt
import matplotlib.dates as mdates


def parse_series(raw: str, date_format: str) -> List[Tuple[datetime, float]]:
    if not raw:
        return []
    points: List[Tuple[datetime, float]] = []
    for chunk in raw.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            x_str, y_str = chunk.split(":", 1)
        except ValueError:
            raise ValueError(f"Invalid point '{chunk}'. Expected 'DATE:Y' pairs separated by ';'.")
        try:
            x_dt = datetime.strptime(x_str.strip(), date_format)
        except ValueError as e:
            raise ValueError(f"Invalid date '{x_str}' for format '{date_format}': {e}") from e
        try:
            y_val = float(y_str.strip())
        except ValueError as e:
            raise ValueError(f"Invalid numeric y-value '{y_str}': {e}") from e
        points.append((x_dt, y_val))
    # Ensure chronological order for accurate plotting
    points.sort(key=lambda p: p[0])
    return points


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot two lines with date x-axis and numeric y-axis.")
    parser.add_argument(
        "--series1",
        required=True,
        help="First series as 'DATE:Y;DATE:Y;...'. Example: 2025-01-01:10;2025-01-05:12",
    )
    parser.add_argument(
        "--series2",
        required=True,
        help="Second series as 'DATE:Y;DATE:Y;...'. Example: 2025-01-02:8;2025-01-06:15",
    )
    parser.add_argument(
        "--label1",
        default="Series 1",
        help="Legend label for the first series.",
    )
    parser.add_argument(
        "--label2",
        default="Series 2",
        help="Legend label for the second series.",
    )
    parser.add_argument(
        "--date-format",
        default="%Y-%m-%d",
        help="Python strptime format for input dates (default: %Y-%m-%d).",
    )
    args = parser.parse_args()

    series1 = parse_series(args.series1, args.date_format)
    series2 = parse_series(args.series2, args.date_format)

    if not series1 or not series2:
        raise SystemExit("Both --series1 and --series2 must contain at least one point.")

    x1, y1 = zip(*series1)
    x2, y2 = zip(*series2)

    fig, ax = plt.subplots(figsize=(8, 4.5), constrained_layout=True)

    # Plot with distinct colors and markers for clarity
    ax.plot(x1, y1, color="#1f77b4", marker="o", label=args.label1)
    ax.plot(x2, y2, color="#d62728", marker="s", label=args.label2)

    # Format x-axis as dates accurately
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter(args.date_format))
    fig.autofmt_xdate()  # rotate and align date labels

    ax.set_xlabel("Date")
    ax.set_ylabel("Value")
    ax.grid(True, linestyle=":", linewidth=0.7, alpha=0.7)
    ax.legend()

    plt.show()


if __name__ == "__main__":
    main()


