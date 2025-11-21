#!/usr/bin/env python3
"""
Interactive Tk UI to plot two line series with a date x-axis and numeric y-axis.

Features:
- View two colored lines (Series 1 in blue, Series 2 in red)
- Add points via the UI using date and value inputs (default date format: %d-%m-%Y)
- Change the date format used for display/parsing
- Persist points to a local SQLite database (plot_points.db)

Run:
  python /Users/risheek/scripts/plot_two_lines_ui.py
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

import tkinter as tk
from tkinter import ttk, messagebox

import matplotlib

matplotlib.use("TkAgg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

Point = Tuple[int, datetime, float]
DEFAULT_DATE_FORMAT = "%d-%m-%Y"
DB_PATH = Path(__file__).with_name("plot_points.db")
SERIES_LABELS = ("Series 1", "Series 2")


def ensure_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS points (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                series TEXT NOT NULL,
                date_iso TEXT NOT NULL,
                value REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_points_series_date
            ON points(series, date_iso)
            """
        )


def fetch_points(series: str) -> List[Point]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, date_iso, value
            FROM points
            WHERE series = ?
            ORDER BY date_iso, id
            """,
            (series,),
        ).fetchall()
    return [
        (row["id"], datetime.fromisoformat(row["date_iso"]), float(row["value"]))
        for row in rows
    ]


def insert_point(series: str, date_value: datetime, y_value: float) -> int:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO points (series, date_iso, value)
            VALUES (?, ?, ?)
            """,
            (series, date_value.date().isoformat(), y_value),
        )
        conn.commit()
        return int(cursor.lastrowid)


def delete_point(point_id: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM points WHERE id = ?", (point_id,))
        conn.commit()


class LinePlotUI:
    def __init__(self, root: tk.Tk) -> None:
        ensure_db()

        self.root = root
        self.root.title("Two Line Plot - Interactive")

        # Data containers
        self.series1: List[Point] = fetch_points("Series 1")
        self.series2: List[Point] = fetch_points("Series 2")

        # Top controls frame
        controls = ttk.Frame(root, padding=8)
        controls.grid(row=0, column=0, sticky="ew")
        controls.columnconfigure(0, weight=1)

        # Date format
        ttk.Label(controls, text="Date format (strptime):").grid(row=0, column=0, sticky="w")
        self.date_format_var = tk.StringVar(value=DEFAULT_DATE_FORMAT)
        self.date_format_entry = ttk.Entry(controls, textvariable=self.date_format_var, width=16)
        self.date_format_entry.grid(row=0, column=1, sticky="w", padx=(6, 12))

        # Inputs: date and value
        ttk.Label(controls, text="Date:").grid(row=0, column=2, sticky="e")
        default_date = self.series1[-1][1].strftime(DEFAULT_DATE_FORMAT) if self.series1 else "13-10-2025"
        self.date_var = tk.StringVar(value=default_date)
        self.date_entry = ttk.Entry(controls, textvariable=self.date_var, width=14)
        self.date_entry.grid(row=0, column=3, sticky="w", padx=(6, 12))

        ttk.Label(controls, text="Value:").grid(row=0, column=4, sticky="e")
        self.value_var = tk.StringVar(value="50")
        self.value_entry = ttk.Entry(controls, textvariable=self.value_var, width=10)
        self.value_entry.grid(row=0, column=5, sticky="w", padx=(6, 12))

        # Series selector
        self.series_choice = tk.StringVar(value="1")
        ttk.Radiobutton(controls, text="Add to Series 1", variable=self.series_choice, value="1").grid(
            row=0, column=6, sticky="w"
        )
        ttk.Radiobutton(controls, text="Series 2", variable=self.series_choice, value="2").grid(
            row=0, column=7, sticky="w", padx=(6, 0)
        )

        # Add button
        add_btn = ttk.Button(controls, text="Add Point", command=self.add_point)
        add_btn.grid(row=0, column=8, sticky="w", padx=(12, 0))

        # Middle: listboxes for points
        lists_frame = ttk.Frame(root, padding=(8, 0))
        lists_frame.grid(row=1, column=0, sticky="nsew")
        root.rowconfigure(1, weight=0)
        root.columnconfigure(0, weight=1)

        s1_frame = ttk.LabelFrame(lists_frame, text="Series 1 (blue)", padding=8)
        s1_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        s2_frame = ttk.LabelFrame(lists_frame, text="Series 2 (red)", padding=8)
        s2_frame.grid(row=0, column=1, sticky="nsew")
        lists_frame.columnconfigure(0, weight=1)
        lists_frame.columnconfigure(1, weight=1)

        self.s1_list = tk.Listbox(s1_frame, height=8)
        self.s1_list.grid(row=0, column=0, sticky="nsew")
        self.s2_list = tk.Listbox(s2_frame, height=8)
        self.s2_list.grid(row=0, column=0, sticky="nsew")

        # Remove buttons
        ttk.Button(s1_frame, text="Remove Selected", command=lambda: self.remove_selected(self.s1_list, 1)).grid(
            row=1, column=0, pady=(6, 0), sticky="w"
        )
        ttk.Button(s2_frame, text="Remove Selected", command=lambda: self.remove_selected(self.s2_list, 2)).grid(
            row=1, column=0, pady=(6, 0), sticky="w"
        )

        # Plot area
        plot_frame = ttk.Frame(root, padding=8)
        plot_frame.grid(row=2, column=0, sticky="nsew")
        root.rowconfigure(2, weight=1)

        self.fig, self.ax = plt.subplots(figsize=(8, 4.5), constrained_layout=True)
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.refresh_lists()
        self.redraw_plot()

    def parse_date(self, date_str: str) -> datetime:
        fmt = self.date_format_var.get() or DEFAULT_DATE_FORMAT
        return datetime.strptime(date_str.strip(), fmt)

    def add_point(self) -> None:
        date_text = self.date_var.get().strip()
        value_text = self.value_var.get().strip()
        if not date_text or not value_text:
            messagebox.showerror("Invalid input", "Please provide both date and value.")
            return
        try:
            x_dt = self.parse_date(date_text)
        except ValueError as exc:
            messagebox.showerror("Invalid date", f"{exc}")
            return
        try:
            y_val = float(value_text)
        except ValueError:
            messagebox.showerror("Invalid value", "Value must be a number.")
            return

        series_label = "Series 1" if self.series_choice.get() == "1" else "Series 2"
        target = self.series1 if series_label == "Series 1" else self.series2

        point_id = insert_point(series_label, x_dt, y_val)
        target.append((point_id, x_dt, y_val))
        target.sort(key=lambda p: p[1])

        self.refresh_lists()
        self.redraw_plot()

    def remove_selected(self, listbox: tk.Listbox, series_index: int) -> None:
        try:
            sel = listbox.curselection()
            if not sel:
                return
            idx = sel[0]
        except Exception:
            return

        target = self.series1 if series_index == 1 else self.series2
        if 0 <= idx < len(target):
            point_id = target[idx][0]
            delete_point(point_id)
            target.pop(idx)
            self.refresh_lists()
            self.redraw_plot()

    def refresh_lists(self) -> None:
        fmt = self.date_format_var.get() or DEFAULT_DATE_FORMAT
        self.s1_list.delete(0, tk.END)
        for _, d, v in self.series1:
            self.s1_list.insert(tk.END, f"{d.strftime(fmt)} : {v}")
        self.s2_list.delete(0, tk.END)
        for _, d, v in self.series2:
            self.s2_list.insert(tk.END, f"{d.strftime(fmt)} : {v}")

    def redraw_plot(self) -> None:
        self.ax.clear()

        if self.series1:
            x1 = [dt for _, dt, _ in self.series1]
            y1 = [val for _, _, val in self.series1]
            self.ax.plot(x1, y1, color="#1f77b4", marker="o", label="Series 1")

        if self.series2:
            x2 = [dt for _, dt, _ in self.series2]
            y2 = [val for _, _, val in self.series2]
            self.ax.plot(x2, y2, color="#d62728", marker="s", label="Series 2")

        fmt = self.date_format_var.get() or DEFAULT_DATE_FORMAT
        self.ax.xaxis.set_major_locator(mdates.AutoDateLocator())
        self.ax.xaxis.set_major_formatter(mdates.DateFormatter(fmt))
        self.fig.autofmt_xdate()

        self.ax.set_xlabel("Date")
        self.ax.set_ylabel("Value")
        self.ax.grid(True, linestyle=":", linewidth=0.7, alpha=0.7)
        self.ax.legend(loc="best")

        self.canvas.draw_idle()


def main() -> None:
    root = tk.Tk()
    app = LinePlotUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()


