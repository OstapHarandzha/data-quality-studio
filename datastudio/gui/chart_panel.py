"""Chart tab: chart type and columns. The lists offer only columns valid for each axis.

The roles come from the chart registry in charts.py, so the GUI uses the same
rules as the validation before drawing. Columns that do not fit are listed with
the reason (e.g. a constant or text column). Drawing the chart inside the window
and saving it are the next stage (Lab 9).
"""

import tkinter as tk
from tkinter import ttk

from datastudio import charts
from datastudio.charts import ChartSpec, Slot
from datastudio.gui.widgets import NONE_CHOICE, Controller, set_choices
from datastudio.session import DataSession

ROLE_NAMES = {charts.NUMERIC: "liczbowa", charts.CATEGORY: "kategoria"}
KINDS = {chart.label: key for key, chart in charts.CHART_TYPES.items()}


def slot_hint(slot: Slot | None) -> str:
    if slot is None:
        return "nie dotyczy"
    return ROLE_NAMES[slot.role] + ("" if slot.required else " (opcjonalnie)")


class ChartPanel(ttk.Frame):
    def __init__(self, master: tk.Misc, controller: Controller) -> None:
        super().__init__(master, padding=6)
        self.controller = controller
        self.session: DataSession | None = None

        form = ttk.LabelFrame(self, text="Parametry wykresu", padding=6)
        form.pack(fill="x")
        self.kind = ttk.Combobox(form, state="readonly", values=list(KINDS), width=22)
        self.kind.set(next(iter(KINDS)))
        self.kind.bind("<<ComboboxSelected>>", lambda _event: self.update_columns())
        self.x_column = ttk.Combobox(form, state="readonly", width=26)
        self.y_column = ttk.Combobox(form, state="readonly", width=26)
        self.x_hint = ttk.Label(form)
        self.y_hint = ttk.Label(form)
        for index, (label, widget, hint) in enumerate(
            [("Rodzaj:", self.kind, None), ("Oś X:", self.x_column, self.x_hint), ("Oś Y:", self.y_column, self.y_hint)]
        ):
            ttk.Label(form, text=label).grid(row=index, column=0, sticky="w", padx=(0, 4), pady=1)
            widget.grid(row=index, column=1, sticky="w", pady=1)
            if hint is not None:
                hint.grid(row=index, column=2, sticky="w", padx=6)
        ttk.Button(form, text="Sprawdź wybór", command=self.check).grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.result = ttk.Label(form, text="", wraplength=700)
        self.result.grid(row=3, column=1, columnspan=2, sticky="w", pady=(6, 0))

        ttk.Label(self, text="Kolumny niedostępne dla wybranego wykresu", font=("TkDefaultFont", 9, "bold")).pack(
            anchor="w", pady=(8, 0)
        )
        self.rejected = tk.Listbox(self, height=8)
        self.rejected.pack(fill="both", expand=True)
        ttk.Label(self, text="Podgląd wykresu w oknie i zapis do pliku – kolejny etap (Lab 9).").pack(
            anchor="w", pady=(6, 0)
        )

    def chart(self) -> charts.ChartType:
        return charts.get_chart_type(KINDS[self.kind.get()])

    def spec(self) -> ChartSpec:
        def column(box: ttk.Combobox) -> str | None:
            value = box.get()
            return None if not value or value == NONE_CHOICE or box.instate(["disabled"]) else value

        return ChartSpec(KINDS[self.kind.get()], column(self.x_column), column(self.y_column))

    def update_columns(self) -> None:
        chart = self.chart()
        self.result["text"] = ""
        self.rejected.delete(0, "end")
        for box, hint, slot, axis in ((self.x_column, self.x_hint, chart.x, "X"), (self.y_column, self.y_hint, chart.y, "Y")):
            hint["text"] = slot_hint(slot)
            if slot is None or self.session is None:
                set_choices(box, [])
                continue
            frame = self.session.current
            valid = charts.columns_for(frame, slot.role)
            set_choices(box, valid if slot.required else [NONE_CHOICE, *valid])
            for column, reason in charts.rejected_for(frame, slot.role).items():
                self.rejected.insert("end", f"Oś {axis}: {reason}")
        x = self.x_column.get()
        if x and x == self.y_column.get():  # the same column on both axes is not allowed
            others = [value for value in self.y_column["values"] if value not in (x, NONE_CHOICE)]
            if others:
                self.y_column.set(others[0])

    def check(self) -> None:
        def question(session: DataSession) -> str:
            spec = self.spec()
            charts.validate(session.current, spec)
            if spec.kind == "correlation":
                charts.correlation_matrix(session.current)
            axes = ", ".join(f"{axis}={column}" for axis, column in (("X", spec.x), ("Y", spec.y)) if column)
            return f"{self.chart().label} ({axes or 'wszystkie kolumny liczbowe'}): parametry poprawne."

        self.result["text"] = self.controller.inspect(question) or ""

    def refresh(self, session: DataSession | None) -> None:
        self.session = session
        self.update_columns()
