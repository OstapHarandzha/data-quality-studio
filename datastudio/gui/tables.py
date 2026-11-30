"""A ttk.Treeview with scrollbars that shows a DataFrame."""

import tkinter as tk
from tkinter import ttk

import pandas as pd

MAX_COLUMN_WIDTH = 520


def format_value(value) -> str:
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return ""
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


class DataTable(ttk.Frame):
    def __init__(self, master: tk.Misc, height: int = 10) -> None:
        super().__init__(master)
        self.tree = ttk.Treeview(self, show="headings", height=height)
        vertical = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def clear(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = ()

    def show(self, frame: pd.DataFrame, limit: int | None = None, index_label: str | None = None) -> None:
        """Show the first `limit` rows; with `index_label` the index becomes the first column."""
        self.clear()
        if index_label is not None:
            frame = frame.rename_axis(index_label).reset_index()
        shown = frame if limit is None else frame.head(limit)
        cells = [[format_value(value) for value in row] for row in shown.itertuples(index=False)]
        headings = [str(column) for column in frame.columns]
        self.tree["columns"] = headings
        for position, heading in enumerate(headings):
            longest = max([len(heading), *(len(row[position]) for row in cells[:100])])
            self.tree.heading(heading, text=heading)
            self.tree.column(heading, width=min(MAX_COLUMN_WIDTH, max(70, 8 * longest + 16)), stretch=False, anchor="w")
        for row in cells:
            self.tree.insert("", "end", values=row)

    def rows(self) -> list[tuple]:
        """Shown rows as text (used by tests)."""
        return [tuple(self.tree.item(item, "values")) for item in self.tree.get_children()]
