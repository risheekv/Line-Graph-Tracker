#!/usr/bin/env python3
"""
Streamlit app: Interactive two-line plot with date x-axis and numeric y-axis.

Features:
- Add points via UI using date (e.g., 13-10-2025) and value input
- Choose target series (Series 1 blue, Series 2 red)
- Lines auto-sort by date and render with distinct colors

Run:
  streamlit run /Users/risheek/scripts/plot_two_lines_streamlit.py
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path
from typing import List, Tuple, Optional

import pandas as pd
import streamlit as st
import altair as alt


Point = Tuple[dt.datetime, float]


st.set_page_config(page_title="Two Line Plot", layout="centered")
st.title("Two Line Plot - Interactive (Browser UI)")

# SQLite persistence - use relative path to work with existing database
DB_PATH = Path(__file__).with_name("plot_points.db")


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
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
    conn.execute("CREATE INDEX IF NOT EXISTS idx_points_series_date ON points(series, date_iso)")
    return conn


def load_series(conn: sqlite3.Connection, series_name: str) -> List[Point]:
    cur = conn.execute(
        "SELECT date_iso, value FROM points WHERE series=? ORDER BY date_iso ASC",
        (series_name,),
    )
    rows = cur.fetchall()
    points: List[Point] = []
    for date_iso, value in rows:
        points.append((dt.datetime.fromisoformat(date_iso), float(value)))
    return points


def insert_point(conn: sqlite3.Connection, series_name: str, when: dt.datetime, value: float) -> None:
    conn.execute(
        "INSERT INTO points(series, date_iso, value) VALUES(?,?,?)",
        (series_name, when.date().isoformat(), float(value)),
    )
    conn.commit()


def list_points_with_ids(conn: sqlite3.Connection, series_name: str) -> List[Tuple[int, dt.datetime, float]]:
    cur = conn.execute(
        "SELECT id, date_iso, value FROM points WHERE series=? ORDER BY date_iso ASC",
        (series_name,),
    )
    out: List[Tuple[int, dt.datetime, float]] = []
    for pid, date_iso, value in cur.fetchall():
        out.append((int(pid), dt.datetime.fromisoformat(date_iso), float(value)))
    return out


def delete_point(conn: sqlite3.Connection, point_id: int) -> None:
    conn.execute("DELETE FROM points WHERE id=?", (point_id,))
    conn.commit()


def parse_date_str(date_text: str, fmt: str) -> dt.datetime:
    return dt.datetime.strptime(date_text.strip(), fmt)


def series_to_df(name: str, points: List[Point]) -> pd.DataFrame:
    if not points:
        return pd.DataFrame(columns=["date", "value", "series"])  # empty
    dates, values = zip(*points)
    return pd.DataFrame({
        "date": list(dates),
        "value": list(values),
        "series": [name] * len(points),
    })


conn = get_conn()

with st.sidebar:
    st.header("Add Point")
    date_format = st.text_input("Date format (Python strptime)", value="%d-%m-%Y")
    example = st.caption("Example: 13-10-2025 for %d-%m-%Y")
    date_text = st.text_input("Date", value="13-10-2025")
    value_text = st.text_input("Value", value="50")
    series_choice = st.radio("Series", options=["Series 1", "Series 2"], index=0, horizontal=True)
    add_clicked = st.button("Add Point")

    if add_clicked:
        try:
            x_dt = parse_date_str(date_text, date_format)
        except ValueError as e:
            st.error(f"Invalid date: {e}")
        else:
            try:
                y_val = float(value_text)
            except ValueError:
                st.error("Value must be a number.")
            else:
                insert_point(conn, series_choice, x_dt, y_val)
                st.success("Point added.")
                st.rerun()

st.subheader("Current Points")
col1, col2 = st.columns(2)
with col1:
    st.markdown("**Series 1 (blue)**")
    s1_rows = list_points_with_ids(conn, "Series 1")
    if s1_rows:
        df1 = pd.DataFrame({
            "id": [rid for rid, _, _ in s1_rows],
            "date": [when for _, when, _ in s1_rows],
            "value": [val for _, _, val in s1_rows],
        })
        st.dataframe(df1.assign(date=df1["date"].dt.strftime("%d-%m-%Y")), width="stretch")
        remove_id = st.selectbox(
            "Remove id (Series 1)", options=df1["id"].tolist(), key="rm1_id", label_visibility="collapsed"
        )
        if st.button("Remove Selected (S1)"):
            delete_point(conn, int(remove_id))
            st.rerun()
    else:
        st.info("No points yet.")
with col2:
    st.markdown("**Series 2 (red)**")
    s2_rows = list_points_with_ids(conn, "Series 2")
    if s2_rows:
        df2 = pd.DataFrame({
            "id": [rid for rid, _, _ in s2_rows],
            "date": [when for _, when, _ in s2_rows],
            "value": [val for _, _, val in s2_rows],
        })
        st.dataframe(df2.assign(date=df2["date"].dt.strftime("%d-%m-%Y")), width="stretch")
        remove_id2 = st.selectbox(
            "Remove id (Series 2)", options=df2["id"].tolist(), key="rm2_id", label_visibility="collapsed"
        )
        if st.button("Remove Selected (S2)"):
            delete_point(conn, int(remove_id2))
            st.rerun()
    else:
        st.info("No points yet.")


st.subheader("Plot")
df_candidates = [
    series_to_df("Series 1", load_series(conn, "Series 1")),
    series_to_df("Series 2", load_series(conn, "Series 2")),
]
frames = [df for df in df_candidates if not df.empty]
df_all = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["date", "value", "series"])

if df_all.empty:
    st.warning("Add some points to see the plot.")
else:
    # Altair chart with explicit colors
    color_scale = alt.Scale(domain=["Series 1", "Series 2"], range=["#1f77b4", "#d62728"])
    line_chart = alt.Chart(df_all).mark_line(point=True).encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("value:Q", title="Value"),
        color=alt.Color("series:N", scale=color_scale, legend=alt.Legend(title="Series")),
        tooltip=["series", alt.Tooltip("date:T", title="Date"), alt.Tooltip("value:Q", title="Value")],
    ).properties(width=800, height=400)
    st.altair_chart(line_chart)


