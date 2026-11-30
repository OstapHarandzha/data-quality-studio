"""Start the desktop application: python -m datastudio [FILE.csv]"""

import sys
import tkinter as tk
from pathlib import Path

from datastudio.app_logging import setup_logging
from datastudio.gui.app import DataStudioApp

LOG_FILE = Path("output") / "datastudio.log"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    log = setup_logging(LOG_FILE)
    log.info("Start aplikacji")
    root = tk.Tk()
    app = DataStudioApp(root)
    if args:
        app.load(Path(args[0]))
    root.mainloop()
    log.info("Koniec pracy aplikacji")
    return 0


if __name__ == "__main__":
    sys.exit(main())
