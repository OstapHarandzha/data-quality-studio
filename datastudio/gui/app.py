"""Main window: the session, loading a file, and refreshing every view.

All state lives on the DataStudioApp instance (no module-level variables): the
current DataSession and the path of the loaded file. Every user action runs
through `run_action`, so an expected error (DataStudioError) is shown as a
message with a hint and an unexpected one is logged – the window never closes.
After loading a file or changing the data, `refresh` passes the session to every
view, so column lists and tables always match the current data. Saving (cleaned
CSV, report with audit log, chart) also runs through `run_action`, so a failed
write shows a message and the data stays as it was; file dialogs come from a
Dialogs object (dialogs.py), which tests replace.
"""

import logging
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Protocol

from datastudio import export, profile
from datastudio.app_logging import LOGGER_NAME
from datastudio.errors import DataStudioError, RuleError
from datastudio.gui.chart_panel import ChartPanel
from datastudio.gui.cleaning_panel import CleaningPanel
from datastudio.gui.dialogs import CSV_TYPES, Dialogs, TkDialogs
from datastudio.gui.tables import DataTable
from datastudio.report import build_report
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


STATS_HEADINGS = {
    "count": "liczba",
    "mean": "średnia",
    "std": "odch. std.",
    "min": "min",
    "25%": "Q1 (25%)",
    "50%": "mediana",
    "75%": "Q3 (75%)",
    "max": "max",
}
PROFILE_HEADINGS = {"dtype": "typ", "missing": "braki", "missing_pct": "braki %", "unique": "unikalne"}


def heading(master: tk.Misc, text: str) -> ttk.Label:
    return ttk.Label(master, text=text, font=("TkDefaultFont", 9, "bold"))


class ProfileView(ttk.Frame):
    """Size, column profile, descriptive statistics and detected problems of the current data."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, padding=6)
        self.columnconfigure(0, weight=1)
        self.summary = ttk.Label(self, text="Brak danych.")
        self.summary.grid(row=0, column=0, sticky="w")
        self.columns_table = DataTable(self, height=5)
        self.stats_table = DataTable(self, height=5)
        self.findings = tk.Listbox(self, height=4)
        sections = [
            ("Kolumny", self.columns_table),
            ("Statystyki opisowe (kolumny liczbowe)", self.stats_table),
            ("Wykryte problemy (dane się nie zmieniają)", self.findings),
        ]
        for index, (title, widget) in enumerate(sections):
            heading(self, title).grid(row=1 + 2 * index, column=0, sticky="w", pady=(6, 0))
            widget.grid(row=2 + 2 * index, column=0, sticky="nsew")
            self.rowconfigure(2 + 2 * index, weight=1)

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
        self.columns_table.show(profile.column_profile(frame).rename(columns=PROFILE_HEADINGS), index_label="kolumna")
        self.stats_table.show(profile.describe_numeric(frame).rename(columns=STATS_HEADINGS), index_label="kolumna")
        for line in profile.quality_findings(frame) or ["Nie wykryto problemów."]:
            self.findings.insert("end", line)


class DataStudioApp:
    def __init__(
        self, root: tk.Tk | tk.Toplevel, show_error: ErrorReporter = show_error_box, dialogs: Dialogs | None = None
    ) -> None:
        self.root = root
        self.show_error = show_error
        self.dialogs: Dialogs = dialogs or TkDialogs(root)
        self.session: DataSession | None = None
        self.source: Path | None = None
        self.status = tk.StringVar(value="Wczytaj plik CSV, aby rozpocząć.")

        root.title("Studio jakości i wizualizacji danych")
        root.geometry("1100x720")
        root.minsize(800, 560)

        toolbar = ttk.Frame(root, padding=(6, 6, 6, 0))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Otwórz CSV…", command=self.open_file).pack(side="left")
        self.reset_button = ttk.Button(toolbar, text="Przywróć dane surowe", command=self.reset, state="disabled")
        self.reset_button.pack(side="left", padx=6)
        ttk.Separator(toolbar, orient="vertical").pack(side="left", fill="y", padx=6)
        self.save_csv_button = ttk.Button(toolbar, text="Zapisz CSV…", command=self.save_csv, state="disabled")
        self.save_csv_button.pack(side="left")
        self.save_report_button = ttk.Button(
            toolbar, text="Zapisz raport…", command=self.save_report, state="disabled"
        )
        self.save_report_button.pack(side="left", padx=6)

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=6)
        self.preview = PreviewView(self.notebook)
        self.profile = ProfileView(self.notebook)
        self.cleaning = CleaningPanel(self.notebook, self)
        self.chart = ChartPanel(self.notebook, self)
        self.notebook.add(self.preview, text="Podgląd")
        self.notebook.add(self.profile, text="Profil")
        self.notebook.add(self.cleaning, text="Czyszczenie")
        self.notebook.add(self.chart, text="Wykres")
        self.views: list[View] = [self.preview, self.profile, self.cleaning, self.chart]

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
        path = self.dialogs.open_path("Wybierz plik CSV", CSV_TYPES)
        if path is not None:
            self.load(path)

    def load(self, path: Path) -> bool:
        """Load `path` into a new session. On error the previous data stays loaded."""

        def action() -> None:
            session = DataSession.from_csv(path)
            self.session, self.source = session, path
            log.info("Wczytano %s: %d rekordów, %d kolumn", path, *session.raw.shape)
            self.refresh()

        return self.run_action(action)

    def require_session(self) -> DataSession:
        if self.session is None:
            raise RuleError("Nie wczytano danych", "Najpierw otwórz plik CSV.")
        return self.session

    def apply(self, operation: Callable[[DataSession], int | None]) -> bool:
        """Run a cleaning operation on the session and refresh every view."""

        def action() -> None:
            session = self.require_session()
            operation(session)
            entry = session.audit_log[-1]
            log.info("%s (%s): dotknięte rekordy: %d", entry.operation, entry.parameters, entry.affected)
            self.refresh()
            self.status.set(f"{self.status_text()} | ostatnio: {entry.operation}, dotknięte rekordy: {entry.affected}")

        return self.run_action(action)

    def inspect(self, question: Callable[[DataSession], str]) -> str | None:
        """Answer a question about the data without changing it; None after an error."""
        answers: list[str] = []
        ok = self.run_action(lambda: answers.append(question(self.require_session())))
        return answers[0] if ok else None

    def reset(self) -> None:
        self.apply(lambda session: session.reset())

    # --- saving --------------------------------------------------------------------

    def save(self, what: str, write: Callable[[], Path | list[Path]]) -> bool:
        """Run `write` (which saves files) and report the saved paths in the status bar."""
        saved: list[Path] = []

        def action() -> None:
            result = write()
            saved.extend(result if isinstance(result, list) else [result])

        if not self.run_action(action):
            return False
        log.info("Zapisano %s: %s", what, ", ".join(map(str, saved)))
        names = ", ".join(path.name for path in saved)
        self.status.set(f"{self.status_text()} | zapisano {what}: {names} (folder: {saved[0].parent})")
        return True

    def save_csv(self) -> bool:
        """Save the current (cleaned) data; the file can be loaded again."""
        session = self.session
        if session is None:
            return False
        path = self.dialogs.save_path("Zapisz oczyszczone dane", "cleaned.csv", CSV_TYPES)
        if path is None:
            return False
        return self.save("dane", lambda: export.save_csv(session.current, path))

    def save_report(self) -> bool:
        """Save report.txt (profile before/after, findings, operations) and audit_log.csv to a folder."""
        session, source = self.session, self.source
        if session is None or source is None:
            return False
        folder = self.dialogs.folder("Wybierz folder na raport i ślad zmian")
        if folder is None:
            return False
        existing = [name for name in (export.REPORT_NAME, export.AUDIT_NAME) if (folder / name).exists()]
        question = f"W folderze {folder} są już pliki: {', '.join(existing)}.\nZastąpić je?"
        if existing and not self.dialogs.confirm("Pliki już istnieją", question):
            return False
        findings = profile.quality_findings(session.raw)
        return self.save(
            "raport", lambda: export.save_report(folder, build_report(source, session, findings), session.audit_frame())
        )

    # --- refreshing ----------------------------------------------------------------

    def refresh(self) -> None:
        for view in self.views:
            view.refresh(self.session)
        self.status.set(self.status_text())
        for button in (self.reset_button, self.save_csv_button, self.save_report_button):
            button.state(["!disabled"] if self.session is not None else ["disabled"])

    def status_text(self) -> str:
        if self.session is None or self.source is None:
            return "Wczytaj plik CSV, aby rozpocząć."
        current, raw = self.session.current, self.session.raw
        return (
            f"Plik: {self.source.name} | rekordy: {len(current)} (surowe: {len(raw)}) | "
            f"kolumny: {current.shape[1]} | operacje: {len(self.session.audit_log)}"
        )
