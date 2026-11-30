"""Main window: the session, loading a file, and refreshing every view.

All state lives on the DataStudioApp instance (no module-level variables): the
current DataSession and the path of the loaded file. Every user action runs
through `run_action`, so an expected error (DataStudioError) is shown as a
message with a hint and an unexpected one is logged – the window never closes.
After loading a file or changing the data, `refresh` passes the session to every
view, so column lists and tables always match the current data.
"""

import logging
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Protocol

from datastudio import profile
from datastudio.app_logging import LOGGER_NAME
from datastudio.errors import DataStudioError
from datastudio.gui.tables import DataTable
from datastudio.session import DataSession

PREVIEW_ROWS = 200

log = logging.getLogger(LOGGER_NAME)

ErrorReporter = Callable[[str, str], None]


class View(Protocol):
    def refresh(self, session: DataSession | None) -> None: ...


def show_error_box(title: str, text: str) -> None:
    messagebox.showerror(title, text)


class PreviewView(ttk.Frame):
    """The first PREVIEW_ROWS rows of the current data."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, padding=6)
        self.info = ttk.Label(self, text="Brak danych.")
        self.info.pack(anchor="w")
        self.table = DataTable(self, height=20)
        self.table.pack(fill="both", expand=True, pady=(4, 0))

    def refresh(self, session: DataSession | None) -> None:
        if session is None:
            self.table.clear()
            self.info["text"] = "Brak danych."
            return
        frame = session.current
        self.table.show(frame, limit=PREVIEW_ROWS)
        shown = min(PREVIEW_ROWS, len(frame))
        self.info["text"] = f"Pokazano {shown} z {len(frame)} rekordów, kolumny: {frame.shape[1]}."


class ProfileView(ttk.Frame):
    """Size, column profile, descriptive statistics and detected problems of the current data."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, padding=6)
        self.summary = ttk.Label(self, text="Brak danych.")
        self.summary.pack(anchor="w")
        ttk.Label(self, text="Kolumny", font=("TkDefaultFont", 9, "bold")).pack(anchor="w", pady=(6, 0))
        self.columns_table = DataTable(self, height=7)
        self.columns_table.pack(fill="both", expand=True)
        ttk.Label(self, text="Statystyki opisowe (kolumny liczbowe)", font=("TkDefaultFont", 9, "bold")).pack(
            anchor="w", pady=(6, 0)
        )
        self.stats_table = DataTable(self, height=7)
        self.stats_table.pack(fill="both", expand=True)
        ttk.Label(self, text="Wykryte problemy (dane się nie zmieniają)", font=("TkDefaultFont", 9, "bold")).pack(
            anchor="w", pady=(6, 0)
        )
        self.findings = tk.Listbox(self, height=6)
        self.findings.pack(fill="both", expand=True)

    def refresh(self, session: DataSession | None) -> None:
        self.findings.delete(0, "end")
        if session is None:
            self.summary["text"] = "Brak danych."
            self.columns_table.clear()
            self.stats_table.clear()
            return
        frame = session.current
        stats = profile.overview(frame)
        cells = max(1, stats["rows"] * stats["columns"])
        self.summary["text"] = (
            f"Rekordy: {stats['rows']}, kolumny: {stats['columns']}, pełne duplikaty: {stats['duplicates']}, "
            f"brakujące komórki: {stats['missing_cells']} ({100 * stats['missing_cells'] / cells:.2f}%)"
        )
        columns = profile.column_profile(frame).rename(
            columns={"dtype": "typ", "missing": "braki", "missing_pct": "braki %", "unique": "unikalne"}
        )
        self.columns_table.show(columns, index_label="kolumna")
        self.stats_table.show(profile.describe_numeric(frame), index_label="kolumna")
        for line in profile.quality_findings(frame) or ["Nie wykryto problemów."]:
            self.findings.insert("end", line)


class DataStudioApp:
    def __init__(self, root: tk.Tk | tk.Toplevel, show_error: ErrorReporter = show_error_box) -> None:
        self.root = root
        self.show_error = show_error
        self.session: DataSession | None = None
        self.source: Path | None = None
        self.status = tk.StringVar(value="Wczytaj plik CSV, aby rozpocząć.")

        root.title("Studio jakości i wizualizacji danych")
        root.geometry("1100x720")
        root.minsize(800, 560)

        toolbar = ttk.Frame(root, padding=(6, 6, 6, 0))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Otwórz CSV…", command=self.open_file).pack(side="left")

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=6)
        self.preview = PreviewView(self.notebook)
        self.profile = ProfileView(self.notebook)
        self.notebook.add(self.preview, text="Podgląd")
        self.notebook.add(self.profile, text="Profil")
        self.views: list[View] = [self.preview, self.profile]

        ttk.Label(root, textvariable=self.status, relief="sunken", anchor="w", padding=(6, 2)).pack(fill="x")

    # --- actions -------------------------------------------------------------------

    def run_action(self, action: Callable[[], None]) -> bool:
        """Run a user action; report errors instead of letting them close the window."""
        try:
            action()
        except DataStudioError as error:
            log.warning("%s", error.message)
            self.show_error("Błąd", f"{error.message}\n\n{error.hint}".strip())
            return False
        except Exception as error:  # the window must stay usable whatever happens
            log.exception("Nieoczekiwany błąd")
            self.show_error("Nieoczekiwany błąd", f"{type(error).__name__}: {error}\n\nSzczegóły w pliku logu.")
            return False
        return True

    def open_file(self) -> None:
        name = filedialog.askopenfilename(
            parent=self.root,
            title="Wybierz plik CSV",
            filetypes=[("Pliki CSV", "*.csv"), ("Pliki tekstowe", "*.txt"), ("Wszystkie pliki", "*.*")],
        )
        if name:
            self.load(Path(name))

    def load(self, path: Path) -> bool:
        """Load `path` into a new session. On error the previous data stays loaded."""

        def action() -> None:
            session = DataSession.from_csv(path)
            self.session, self.source = session, path
            log.info("Wczytano %s: %d rekordów, %d kolumn", path, *session.raw.shape)
            self.refresh()

        return self.run_action(action)

    # --- refreshing ----------------------------------------------------------------

    def refresh(self) -> None:
        for view in self.views:
            view.refresh(self.session)
        self.status.set(self.status_text())

    def status_text(self) -> str:
        if self.session is None or self.source is None:
            return "Wczytaj plik CSV, aby rozpocząć."
        current, raw = self.session.current, self.session.raw
        return (
            f"Plik: {self.source.name} | rekordy: {len(current)} (surowe: {len(raw)}) | "
            f"kolumny: {current.shape[1]} | operacje: {len(self.session.audit_log)}"
        )
