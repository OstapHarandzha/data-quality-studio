"""Small helpers shared by the panels: the controller interface, choice lists, input parsing."""

from collections.abc import Callable
from pathlib import Path
from tkinter import ttk
from typing import Protocol

from datastudio.errors import RuleError
from datastudio.gui.dialogs import Dialogs
from datastudio.session import DataSession

NONE_CHOICE = "(brak)"


class Controller(Protocol):
    """What a panel may ask the main window to do."""

    dialogs: Dialogs

    def apply(self, operation: Callable[[DataSession], int | None]) -> bool:
        """Change the data through the session, then refresh every view."""
        ...

    def inspect(self, question: Callable[[DataSession], str]) -> str | None:
        """Compute a message from the session without changing it (None after an error)."""
        ...

    def save(self, what: str, write: Callable[[], Path | list[Path]]) -> bool:
        """Save files through `write`; show the result in the status bar or the error as a message."""
        ...


def set_choices(combo: ttk.Combobox, values: list[str]) -> None:
    """Replace the options; keep the selection when it is still valid, else pick the first one."""
    combo["values"] = values
    if combo.get() not in values:
        combo.set(values[0] if values else "")
    combo.state(["!disabled", "readonly"] if values else ["disabled"])


def selected(combo: ttk.Combobox, what: str = "kolumny") -> str:
    value = combo.get()
    if not value or value == NONE_CHOICE:
        raise RuleError(f"Nie wybrano {what}", f"Wybierz {what} z listy.")
    return value


def parse_number(text: str, name: str, required: bool = False) -> float | None:
    """Read a number typed by the user (comma or dot); empty means None unless required."""
    text = text.strip()
    if not text:
        if required:
            raise RuleError(f"Nie podano wartości: {name}", "Wpisz liczbę, np. 1.5.")
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError as error:
        raise RuleError(
            f"{name} nie jest liczbą: {text}", "Wpisz liczbę, np. 0 albo 100 (puste pole = brak granicy)."
        ) from error


def parse_count(text: str, name: str) -> int:
    try:
        return int(text.strip())
    except ValueError as error:
        raise RuleError(f"{name} nie jest liczbą całkowitą: {text}", "Wpisz liczbę całkowitą, np. 4.") from error
