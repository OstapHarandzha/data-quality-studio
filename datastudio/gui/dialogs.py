"""File dialogs of the main window, behind a small interface.

The window asks a Dialogs object for paths and confirmations instead of calling
tkinter.filedialog directly, so tests can answer the dialogs without showing them.
Save dialogs start in the output folder (when it exists) and ask before replacing
an existing file.
"""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Protocol

OUTPUT_DIR = Path("output")

FileTypes = list[tuple[str, str]]
CSV_TYPES: FileTypes = [("Pliki CSV", "*.csv"), ("Pliki tekstowe", "*.txt"), ("Wszystkie pliki", "*.*")]
CHART_TYPES: FileTypes = [("Obraz PNG", "*.png"), ("Dokument PDF", "*.pdf"), ("Grafika SVG", "*.svg")]


class Dialogs(Protocol):
    def open_path(self, title: str, types: FileTypes) -> Path | None:
        """A file to read, or None when the user cancels."""
        ...

    def save_path(self, title: str, initial_name: str, types: FileTypes) -> Path | None:
        """A file to write (replacing it already confirmed), or None when the user cancels."""
        ...

    def folder(self, title: str) -> Path | None:
        """A folder to write to, or None when the user cancels."""
        ...

    def confirm(self, title: str, text: str) -> bool: ...


def start_folder() -> str:
    return str(OUTPUT_DIR.resolve()) if OUTPUT_DIR.is_dir() else str(Path.cwd())


class TkDialogs:
    """The standard Tk dialogs, shown over `parent`."""

    def __init__(self, parent: tk.Misc) -> None:
        self.parent = parent

    def open_path(self, title: str, types: FileTypes) -> Path | None:
        name = filedialog.askopenfilename(parent=self.parent, title=title, filetypes=types)
        return Path(name) if name else None

    def save_path(self, title: str, initial_name: str, types: FileTypes) -> Path | None:
        name = filedialog.asksaveasfilename(
            parent=self.parent,
            title=title,
            initialdir=start_folder(),
            initialfile=initial_name,
            defaultextension=Path(initial_name).suffix,
            filetypes=types,
        )
        return Path(name) if name else None

    def folder(self, title: str) -> Path | None:
        name = filedialog.askdirectory(parent=self.parent, title=title, initialdir=start_folder(), mustexist=True)
        return Path(name) if name else None

    def confirm(self, title: str, text: str) -> bool:
        return messagebox.askyesno(title, text, parent=self.parent)
