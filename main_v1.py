"""Meraki Config Tool — entry point."""
from __future__ import annotations

import faulthandler
import sys
import traceback
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from config.settings import Settings, user_data_dir
from gui.v1.main_window_v1 import MainWindowV1

_LOG_DIR   = user_data_dir() / "logs"
_CRASH_LOG = _LOG_DIR / "crash.log"
_FAULT_LOG = _LOG_DIR / "faulthandler.log"


class _App(QApplication):
    """QApplication subclass that catches exceptions in Qt event dispatch."""

    def notify(self, receiver, event):
        try:
            return super().notify(receiver, event)
        except Exception:
            _log_crash(traceback.format_exc())
            return False


def _log_crash(msg: str) -> None:
    try:
        _CRASH_LOG.parent.mkdir(parents=True, exist_ok=True)
        with _CRASH_LOG.open("a") as f:
            f.write(f"\n{'─'*60}\n{msg}\n")
    except Exception:
        pass
    try:
        QMessageBox.critical(None, "Unexpected Error", msg[:2000])
    except Exception:
        print(msg, file=sys.stderr)


def _install_exception_hook() -> None:
    def hook(exc_type, exc_value, exc_tb):
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        _log_crash(msg)
    sys.excepthook = hook


def main() -> int:
    # faulthandler writes a C-level stack trace on SIGSEGV / SIGABRT
    _FAULT_LOG.parent.mkdir(parents=True, exist_ok=True)
    _fault_file = _FAULT_LOG.open("w")
    faulthandler.enable(file=_fault_file)

    _install_exception_hook()
    app = _App(sys.argv)
    app.setApplicationName("Meraki Config Tool")
    app.setOrganizationName("Local")
    window = MainWindowV1(Settings.load())
    window.show()
    result = app.exec()
    faulthandler.disable()
    _fault_file.close()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
