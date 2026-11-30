"""Cleaning tab: one form per operation and the audit log of the session.

Lists offer only the columns an operation accepts (e.g. numeric columns for
range rules). "Sprawdź" only counts the affected rows; the data changes only
after "Zastosuj", so a rule never changes anything without the user's decision.
"""

import tkinter as tk
from tkinter import ttk

from datastudio import cleaning, profile
from datastudio.gui.tables import DataTable
from datastudio.gui.widgets import Controller, parse_count, parse_number, selected, set_choices
from datastudio.session import DataSession

FILL_CHOICES = {"mediana": "median", "średnia": "mean", "dominanta": "mode", "usuń rekordy z brakiem": "drop"}
ACTION_CHOICES = {
    "zamień na brak": "missing",
    "oznacz w nowej kolumnie": "flag",
    "przytnij do granicy": "clip",
    "usuń rekord": "remove",
}
AUDIT_HEADINGS = {
    "time": "czas",
    "operation": "operacja",
    "parameters": "parametry",
    "rows_before": "rekordy przed",
    "rows_after": "rekordy po",
    "affected": "dotknięte",
}


def combo(master: tk.Misc, values: list[str] | None = None, width: int = 18) -> ttk.Combobox:
    box = ttk.Combobox(master, state="readonly", width=width, values=values or [])
    if values:
        box.set(values[0])
    return box


def row(master: tk.Misc, label: str, widget: tk.Widget, index: int) -> None:
    ttk.Label(master, text=label).grid(row=index, column=0, sticky="w", padx=(0, 4), pady=1)
    widget.grid(row=index, column=1, sticky="ew", pady=1)


class CleaningPanel(ttk.Frame):
    def __init__(self, master: tk.Misc, controller: Controller) -> None:
        super().__init__(master, padding=6)
        self.controller = controller
        forms = ttk.Frame(self)
        forms.grid(row=0, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        for column in range(3):
            forms.columnconfigure(column, weight=1, uniform="forms")
        self._duplicates_form(forms).grid(row=0, column=0, sticky="nsew", padx=3, pady=3)
        self._text_form(forms).grid(row=0, column=1, sticky="nsew", padx=3, pady=3)
        self._missing_form(forms).grid(row=0, column=2, sticky="nsew", padx=3, pady=3)
        self._range_form(forms).grid(row=1, column=0, sticky="nsew", padx=3, pady=3)
        self._outlier_form(forms).grid(row=1, column=1, sticky="nsew", padx=3, pady=3)
        self._bin_form(forms).grid(row=1, column=2, sticky="nsew", padx=3, pady=3)
        ttk.Label(self, text="Ślad zmian", font=("TkDefaultFont", 9, "bold")).grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.audit_table = DataTable(self, height=4)
        self.audit_table.grid(row=2, column=0, sticky="nsew")

    # --- forms ------------------------------------------------------------------------

    def _duplicates_form(self, master: tk.Misc) -> ttk.LabelFrame:
        form = ttk.LabelFrame(master, text="Duplikaty", padding=6)
        self.duplicates_info = ttk.Label(form, text="")
        self.duplicates_info.pack(anchor="w")
        ttk.Label(form, text="Usuwane są tylko pełne duplikaty\n(zostaje pierwszy rekord).").pack(anchor="w")
        ttk.Button(form, text="Usuń pełne duplikaty", command=self.drop_duplicates).pack(anchor="w", pady=(4, 0))
        return form

    def _text_form(self, master: tk.Misc) -> ttk.LabelFrame:
        form = ttk.LabelFrame(master, text="Tekst w kolumnie liczbowej", padding=6)
        form.columnconfigure(1, weight=1)
        self.text_column = combo(form)
        self.text_column.bind("<<ComboboxSelected>>", lambda _event: self.show_invalid_numbers())
        row(form, "Kolumna:", self.text_column, 0)
        self.text_info = ttk.Label(form, text="", wraplength=260)
        self.text_info.grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Button(form, text="Zamień błędne wpisy na braki", command=self.convert_to_numeric).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0)
        )
        return form

    def _missing_form(self, master: tk.Misc) -> ttk.LabelFrame:
        form = ttk.LabelFrame(master, text="Braki danych", padding=6)
        form.columnconfigure(1, weight=1)
        self.missing_column = combo(form)
        self.fill_strategy = combo(form, list(FILL_CHOICES))
        row(form, "Kolumna z brakami:", self.missing_column, 0)
        row(form, "Strategia:", self.fill_strategy, 1)
        ttk.Button(form, text="Zastosuj", command=self.handle_missing).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0)
        )
        return form

    def _range_form(self, master: tk.Misc) -> ttk.LabelFrame:
        form = ttk.LabelFrame(master, text="Reguła zakresu", padding=6)
        form.columnconfigure(1, weight=1)
        self.range_column = combo(form)
        self.range_min = ttk.Entry(form, width=10)
        self.range_max = ttk.Entry(form, width=10)
        self.range_action = combo(form, list(ACTION_CHOICES))
        row(form, "Kolumna:", self.range_column, 0)
        row(form, "Minimum:", self.range_min, 1)
        row(form, "Maksimum:", self.range_max, 2)
        row(form, "Działanie:", self.range_action, 3)
        self.range_info = ttk.Label(form, text="Puste pole = brak granicy.", wraplength=260)
        self.range_info.grid(row=4, column=0, columnspan=2, sticky="w")
        buttons = ttk.Frame(form)
        buttons.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Button(buttons, text="Sprawdź", command=self.check_range).pack(side="left")
        ttk.Button(buttons, text="Zastosuj", command=self.apply_range).pack(side="left", padx=4)
        return form

    def _outlier_form(self, master: tk.Misc) -> ttk.LabelFrame:
        form = ttk.LabelFrame(master, text="Outliery (reguła IQR)", padding=6)
        form.columnconfigure(1, weight=1)
        self.outlier_column = combo(form)
        self.iqr_factor = ttk.Entry(form, width=10)
        self.iqr_factor.insert(0, "1.5")
        self.outlier_action = combo(form, ["oznacz w nowej kolumnie", "przytnij do granicy", "zamień na brak", "usuń rekord"])
        row(form, "Kolumna:", self.outlier_column, 0)
        row(form, "Współczynnik k:", self.iqr_factor, 1)
        row(form, "Działanie:", self.outlier_action, 2)
        self.outlier_info = ttk.Label(form, text="Outlier: poniżej Q1 − k·IQR lub powyżej Q3 + k·IQR.", wraplength=260)
        self.outlier_info.grid(row=3, column=0, columnspan=2, sticky="w")
        buttons = ttk.Frame(form)
        buttons.grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Button(buttons, text="Sprawdź", command=self.check_outliers).pack(side="left")
        ttk.Button(buttons, text="Zastosuj", command=self.apply_outliers).pack(side="left", padx=4)
        return form

    def _bin_form(self, master: tk.Misc) -> ttk.LabelFrame:
        form = ttk.LabelFrame(master, text="Przedziały (dla wykresów kategorii)", padding=6)
        form.columnconfigure(1, weight=1)
        self.bin_column = combo(form)
        self.bin_count = ttk.Spinbox(form, from_=cleaning.MIN_BINS, to=cleaning.MAX_BINS, width=8)
        self.bin_count.set(4)
        row(form, "Kolumna:", self.bin_column, 0)
        row(form, "Liczba przedziałów:", self.bin_count, 1)
        ttk.Label(form, text="Przedziały kwantylowe, nowa kolumna <kolumna>_bin.", wraplength=260).grid(
            row=2, column=0, columnspan=2, sticky="w"
        )
        ttk.Button(form, text="Utwórz kolumnę", command=self.make_bins).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(4, 0)
        )
        return form

    # --- actions ----------------------------------------------------------------------

    def drop_duplicates(self) -> None:
        self.controller.apply(lambda session: session.drop_duplicates())

    def show_invalid_numbers(self) -> None:
        column = self.text_column.get()
        if column:
            message = self.controller.inspect(lambda session: f"Błędne wpisy: {', '.join(session.invalid_numbers(column))}")
            self.text_info["text"] = message or ""

    def convert_to_numeric(self) -> None:
        self.controller.apply(lambda session: session.convert_to_numeric(selected(self.text_column)))

    def handle_missing(self) -> None:
        def operation(session: DataSession) -> int:
            column = selected(self.missing_column)
            strategy = FILL_CHOICES[self.fill_strategy.get()]
            if strategy == "drop":
                return session.drop_missing([column])
            return session.fill_missing(column, strategy)

        self.controller.apply(operation)

    def _range_rule(self) -> tuple[str, float | None, float | None]:
        column = selected(self.range_column)
        return column, parse_number(self.range_min.get(), "Minimum"), parse_number(self.range_max.get(), "Maksimum")

    def check_range(self) -> None:
        def question(session: DataSession) -> str:
            column, low, high = self._range_rule()
            count = session.count_out_of_range(column, low, high)
            return f"Poza zakresem: {count} rekordów. Dane nie zostały zmienione."

        self.range_info["text"] = self.controller.inspect(question) or self.range_info["text"]

    def apply_range(self) -> None:
        def operation(session: DataSession) -> int:
            column, low, high = self._range_rule()
            return session.handle_out_of_range(column, low, high, ACTION_CHOICES[self.range_action.get()])

        self.controller.apply(operation)

    def _outlier_rule(self) -> tuple[str, float]:
        return selected(self.outlier_column), parse_number(self.iqr_factor.get(), "Współczynnik k", required=True)

    def check_outliers(self) -> None:
        def question(session: DataSession) -> str:
            column, factor = self._outlier_rule()
            low, high = cleaning.iqr_bounds(session.current, column, factor)
            count = session.count_outliers(column, factor)
            return f"Granice: [{low:.4g}, {high:.4g}], outliery: {count}. Dane nie zostały zmienione."

        self.outlier_info["text"] = self.controller.inspect(question) or self.outlier_info["text"]

    def apply_outliers(self) -> None:
        def operation(session: DataSession) -> int:
            column, factor = self._outlier_rule()
            return session.handle_outliers(column, ACTION_CHOICES[self.outlier_action.get()], factor)

        self.controller.apply(operation)

    def make_bins(self) -> None:
        self.controller.apply(
            lambda session: session.bin_column(
                selected(self.bin_column), parse_count(self.bin_count.get(), "Liczba przedziałów")
            )
        )

    # --- refreshing -------------------------------------------------------------------

    def refresh(self, session: DataSession | None) -> None:
        if session is None:
            for box in (self.text_column, self.missing_column, self.range_column, self.outlier_column, self.bin_column):
                set_choices(box, [])
            self.audit_table.clear()
            return
        frame = session.current
        numeric = profile.numeric_columns(frame)
        set_choices(self.text_column, cleaning.numeric_text_columns(frame))
        set_choices(self.missing_column, [column for column in frame.columns if frame[column].isna().any()])
        for box in (self.range_column, self.outlier_column, self.bin_column):
            set_choices(box, numeric)
        self.duplicates_info["text"] = f"Pełne duplikaty: {int(frame.duplicated().sum())}"
        self.text_info["text"] = "" if self.text_column.get() else "Brak takich kolumn."
        if self.text_column.get():
            self.show_invalid_numbers()
        self.range_info["text"] = "Puste pole = brak granicy."
        self.outlier_info["text"] = "Outlier: poniżej Q1 − k·IQR lub powyżej Q3 + k·IQR."
        self.audit_table.show(session.audit_frame().rename(columns=AUDIT_HEADINGS))
