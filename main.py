"""Meraki VPN Exclusion Manager entry point."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from config.settings import Settings
from gui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Meraki VPN Exclusion Manager")
    app.setOrganizationName("Local")
    window = MainWindow(Settings.load())
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

