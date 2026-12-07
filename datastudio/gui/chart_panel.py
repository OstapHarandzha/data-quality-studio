"""Chart tab: chart type, columns and the chart drawn inside the window.

The lists offer only columns valid for each axis. The roles come from the chart
registry in charts.py, so the GUI uses the same rules as the validation before
drawing. Columns that do not fit are listed with the reason (e.g. a constant or
text column). An invalid choice is blocked with a message and the previous chart
stays on screen.

"Rysuj" builds a matplotlib Figure (charts.build_chart, or before_after_chart
with the raw data from session.before_view()) and embeds it with
FigureCanvasTkAgg. The previous canvas widget is destroyed first, so only one
chart exists at a time. When the data changes (operation, reset, new file) the
chart is removed, because it would no longer match the data. "Zapisz wykres…"
saves the chart on screen to PNG, PDF or SVG (chosen by the file extension).
"""

import tkinter as tk
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from datastudio import charts
from datastudio.charts import ChartSpec, Slot
from datastudio.gui.dialogs import CHART_TYPES
from datastudio.gui.widgets import NONE_CHOICE, Controller, set_choices
from datastudio.session import DataSession

ROLE_NAMES = {charts.NUMERIC: "liczbowa", charts.CATEGORY: "kategoria"}
KINDS = {chart.label: key for key, chart in charts.CHART_TYPES.items()}

NO_DATA = "Wczytaj plik CSV, aby narysować wykres."
NO_CHART = "Wybierz rodzaj wykresu i kolumny, a potem kliknij „Rysuj”."
DATA_CHANGED = "Dane zmieniły się po narysowaniu wykresu – kliknij „Rysuj”, aby narysować go dla aktualnych danych."


def slot_hint(slot: Slot | None) -> str:
    if slot is None:
        return "nie dotyczy"
    return ROLE_NAMES[slot.role] + ("" if slot.required else " (opcjonalnie)")


def make_figure(session: DataSession, spec: ChartSpec, before_after: bool) -> Figure:
    """The chart of the current data, or raw and current data side by side."""
    if before_after:
        return charts.before_after_chart(session.before_view(), session.current, spec)
    return charts.build_chart(session.current, spec)


class ChartPanel(ttk.Frame):
    def __init__(self, master: tk.Misc, controller: Controller) -> None:
        super().__init__(master, padding=6)
        self.controller = controller
        self.session: DataSession | None = None
        self.canvas: FigureCanvasTkAgg | None = None
        self.chart_name = ""  # file name proposed when saving the chart on screen
        self.before_after = tk.BooleanVar(value=False)

        side = ttk.Frame(self, width=330)
        side.pack(side="left", fill="y", padx=(0, 8))
        side.pack_propagate(False)  # keep the column narrow; the chart gets the rest
        form = ttk.LabelFrame(side, text="Parametry wykresu", padding=6)
        form.pack(fill="x")
        self.kind = ttk.Combobox(form, state="readonly", values=list(KINDS), width=24)
        self.kind.set(next(iter(KINDS)))
        self.kind.bind("<<ComboboxSelected>>", lambda _event: self.update_columns())
        self.x_column = ttk.Combobox(form, state="readonly", width=24)
        self.y_column = ttk.Combobox(form, state="readonly", width=24)
        self.x_hint = ttk.Label(form, foreground="gray")
        self.y_hint = ttk.Label(form, foreground="gray")
        for index, (label, widget) in enumerate([("Rodzaj:", self.kind), ("Oś X:", self.x_column), ("Oś Y:", self.y_column)]):
            ttk.Label(form, text=label).grid(row=2 * index, column=0, sticky="w", padx=(0, 4), pady=(4, 0))
            widget.grid(row=2 * index, column=1, sticky="w", pady=(4, 0))
        self.x_hint.grid(row=3, column=1, sticky="w")
        self.y_hint.grid(row=5, column=1, sticky="w")
        ttk.Checkbutton(form, text="Przed i po czyszczeniu (obok siebie)", variable=self.before_after).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )
        buttons = ttk.Frame(form)
        buttons.grid(row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(buttons, text="Sprawdź wybór", command=self.check).pack(side="left")
        ttk.Button(buttons, text="Rysuj", command=self.draw).pack(side="left", padx=6)
        self.save_button = ttk.Button(buttons, text="Zapisz wykres…", command=self.save_chart, state="disabled")
        self.save_button.pack(side="left")
        self.result = ttk.Label(form, text="", wraplength=300)
        self.result.grid(row=8, column=0, columnspan=2, sticky="w", pady=(6, 0))

        ttk.Label(side, text="Kolumny niedostępne dla wybranego wykresu", font=("TkDefaultFont", 9, "bold")).pack(
            anchor="w", pady=(8, 0)
        )
        self.rejected = tk.Listbox(side, height=8)
        scroll = ttk.Scrollbar(side, orient="horizontal", command=self.rejected.xview)
        self.rejected.configure(xscrollcommand=scroll.set)
        scroll.pack(side="bottom", fill="x")  # long reasons do not fit in the narrow column
        self.rejected.pack(fill="both", expand=True)

        self.chart_area = ttk.LabelFrame(self, text="Wykres", padding=4)
        self.chart_area.pack(side="left", fill="both", expand=True)
        self.placeholder = ttk.Label(self.chart_area, text=NO_DATA, foreground="gray", wraplength=500)
        self.placeholder.pack(expand=True)

    # --- parameters ----------------------------------------------------------------

    def chart(self) -> charts.ChartType:
        return charts.get_chart_type(KINDS[self.kind.get()])

    def spec(self) -> ChartSpec:
        def column(box: ttk.Combobox) -> str | None:
            value = box.get()
            return None if not value or value == NONE_CHOICE or box.instate(["disabled"]) else value

        return ChartSpec(KINDS[self.kind.get()], column(self.x_column), column(self.y_column))

    def describe(self, spec: ChartSpec) -> str:
        axes = ", ".join(f"{axis}={column}" for axis, column in (("X", spec.x), ("Y", spec.y)) if column)
        return f"{self.chart().label} ({axes or 'wszystkie kolumny liczbowe'})"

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
            return f"{self.describe(spec)}: parametry poprawne."

        self.result["text"] = self.controller.inspect(question) or ""

    # --- drawing -------------------------------------------------------------------

    def draw(self) -> None:
        """Build the chart from the selected parameters and show it; an invalid choice shows a message."""
        figures: list[Figure] = []
        names: list[str] = []

        def question(session: DataSession) -> str:
            spec = self.spec()
            figures.append(make_figure(session, spec, self.before_after.get()))
            names.append(charts.file_stem(spec) + ("_przed_po" if self.before_after.get() else ""))
            stage = "przed i po czyszczeniu" if self.before_after.get() else "aktualne dane"
            return f"Narysowano: {self.describe(spec)}, {stage}."

        message = self.controller.inspect(question)
        if message is None:  # the error was shown; the previous chart stays
            self.result["text"] = "Wykres nie został narysowany – popraw parametry."
            return
        self.show_figure(figures[0])
        self.chart_name = names[0]
        self.result["text"] = message

    def show_figure(self, figure: Figure) -> None:
        self.remove_chart(NO_CHART)
        figure.set_layout_engine("tight")  # labels fit again whenever the window is resized
        self.canvas = FigureCanvasTkAgg(figure, master=self.chart_area)
        widget = self.canvas.get_tk_widget()
        widget.configure(width=1, height=1)  # take the space of the chart area instead of the figure size
        self.placeholder.pack_forget()
        widget.pack(fill="both", expand=True)
        self.canvas.draw()
        self.save_button.state(["!disabled"])

    def remove_chart(self, message: str) -> None:
        """Destroy the current chart (if any) and show `message` in its place."""
        if self.canvas is not None:
            self.canvas.get_tk_widget().destroy()
            self.canvas = None
            self.save_button.state(["disabled"])
        self.placeholder["text"] = message
        if not self.placeholder.winfo_manager():
            self.placeholder.pack(expand=True)

    def save_chart(self) -> bool:
        """Save the chart on screen; the extension chosen in the dialog decides the format."""
        figure = self.figure
        if figure is None:
            return False
        path = self.controller.dialogs.save_path("Zapisz wykres", f"{self.chart_name}.png", CHART_TYPES)
        if path is None:
            return False
        return self.controller.save("wykres", lambda: charts.save_figure(figure, path))

    @property
    def figure(self) -> Figure | None:
        return None if self.canvas is None else self.canvas.figure

    def refresh(self, session: DataSession | None) -> None:
        if session is None:
            message = NO_DATA
        elif self.canvas is not None:
            message = DATA_CHANGED
        else:
            message = NO_CHART
        self.session = session
        self.remove_chart(message)
        self.update_columns()
