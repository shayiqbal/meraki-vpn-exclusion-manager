"""GrayBar Meraki Manager — Client Entry Point.

Prompts for a Meraki API key on every launch (no .env, no stored credentials).
Validates the key against the Meraki API before opening the main window.
"""
from __future__ import annotations

import faulthandler
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config.settings import Settings
from gui.v1.main_window_v1 import MainWindowV1

_FAULT_LOG = Path("logs/faulthandler.log")
_APP_NAME  = "GrayBar Meraki Manager"


# ── Crash handling ─────────────────────────────────────────────────────────────

def _install_handlers() -> None:
    try:
        _FAULT_LOG.parent.mkdir(parents=True, exist_ok=True)
        _fault_file = _FAULT_LOG.open("w")
        faulthandler.enable(file=_fault_file)
    except Exception:
        pass

    def _hook(exc_type, exc_value, exc_tb):
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            with open("logs/crash.log", "a") as f:
                f.write(f"\n{'─'*60}\n{msg}\n")
        except Exception:
            pass
        QMessageBox.critical(None, "Unexpected Error", msg[:2000])

    sys.excepthook = _hook


# ── GrayBar-branded QApplication ──────────────────────────────────────────────

class _App(QApplication):
    def notify(self, receiver, event):
        try:
            return super().notify(receiver, event)
        except Exception:
            QMessageBox.critical(None, "Unexpected Error", traceback.format_exc()[:2000])
            return False


# ── API Key Dialog ─────────────────────────────────────────────────────────────

class ApiKeyDialog(QDialog):
    """Prompts for a Meraki Dashboard API key.

    Shown on every launch — the key is never written to disk.
    Validates the key before returning so the main window always
    starts with a confirmed working credential.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_APP_NAME)
        self.setFixedWidth(460)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self._validated_key: str = ""

        self.setStyleSheet("""
            QDialog {
                background-color: #f8fafc;
            }
            QLabel#app-title {
                font-size: 20px;
                font-weight: 700;
                color: #1e293b;
            }
            QLabel#app-sub {
                font-size: 12px;
                color: #64748b;
            }
            QLabel#field-label {
                font-size: 12px;
                font-weight: 600;
                color: #374151;
            }
            QLabel#notice {
                font-size: 11px;
                color: #94a3b8;
            }
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #d1d5db;
                border-radius: 6px;
                padding: 8px 10px;
                font-size: 13px;
                color: #0f172a;
            }
            QLineEdit:focus { border-color: #2563eb; }
            QPushButton#connect {
                background-color: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 9px 24px;
                font-size: 13px;
                font-weight: 600;
                min-height: 36px;
            }
            QPushButton#connect:hover { background-color: #1d4ed8; }
            QPushButton#connect:disabled { background-color: #bfdbfe; }
            QPushButton#cancel {
                background-color: #f1f5f9;
                color: #334155;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 9px 20px;
                font-size: 13px;
                min-height: 36px;
            }
            QPushButton#cancel:hover { background-color: #e2e8f0; }
            QPushButton#toggle {
                background: transparent;
                border: none;
                color: #64748b;
                font-size: 16px;
                padding: 0 6px;
            }
            QPushButton#toggle:hover { color: #2563eb; }
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 32, 36, 28)
        lay.setSpacing(0)

        # Logo / title
        title = QLabel(_APP_NAME)
        title.setObjectName("app-title")
        sub = QLabel("Cisco Meraki Network Management")
        sub.setObjectName("app-sub")
        lay.addWidget(title)
        lay.addSpacing(4)
        lay.addWidget(sub)
        lay.addSpacing(28)

        # Field label
        field_lbl = QLabel("Meraki Dashboard API Key")
        field_lbl.setObjectName("field-label")
        lay.addWidget(field_lbl)
        lay.addSpacing(6)

        # Key input row
        key_row = QHBoxLayout()
        key_row.setSpacing(4)
        self._key_edit = QLineEdit()
        self._key_edit.setPlaceholderText("Paste your API key here…")
        self._key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._key_edit.returnPressed.connect(self._connect)
        key_row.addWidget(self._key_edit)

        self._toggle_btn = QPushButton("👁")
        self._toggle_btn.setObjectName("toggle")
        self._toggle_btn.setFixedWidth(34)
        self._toggle_btn.setToolTip("Show / hide key")
        self._toggle_btn.clicked.connect(self._toggle_visibility)
        key_row.addWidget(self._toggle_btn)
        lay.addLayout(key_row)
        lay.addSpacing(8)

        # Error label (hidden until needed)
        self._error_lbl = QLabel("")
        self._error_lbl.setStyleSheet("color: #dc2626; font-size: 12px;")
        self._error_lbl.setWordWrap(True)
        self._error_lbl.setVisible(False)
        lay.addWidget(self._error_lbl)
        lay.addSpacing(20)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()
        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setObjectName("cancel")
        self._cancel_btn.clicked.connect(self.reject)
        self._connect_btn = QPushButton("Connect")
        self._connect_btn.setObjectName("connect")
        self._connect_btn.clicked.connect(self._connect)
        btn_row.addWidget(self._cancel_btn)
        btn_row.addWidget(self._connect_btn)
        lay.addLayout(btn_row)
        lay.addSpacing(16)

        # Notice
        notice = QLabel("Your API key is never saved to disk and must be re-entered each session.")
        notice.setObjectName("notice")
        notice.setWordWrap(True)
        notice.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(notice)

    # ── Slots ──────────────────────────────────────────────────────────────

    def _toggle_visibility(self) -> None:
        hidden = self._key_edit.echoMode() == QLineEdit.EchoMode.Password
        self._key_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password
        )
        self._toggle_btn.setText("🙈" if hidden else "👁")

    def _connect(self) -> None:
        key = self._key_edit.text().strip()
        if not key:
            self._show_error("Please enter your API key.")
            return

        self._connect_btn.setEnabled(False)
        self._connect_btn.setText("Connecting…")
        self._error_lbl.setVisible(False)
        QApplication.processEvents()

        # Quick validation — try listing organisations
        try:
            import logging
            import meraki
            dashboard = meraki.DashboardAPI(
                api_key=key,
                suppress_logging=True,
                print_console=False,
                wait_on_rate_limit=False,
                maximum_retries=1,
            )
            dashboard.organizations.getOrganizations()
            self._validated_key = key
            self.accept()
        except Exception as exc:
            msg = str(exc)
            if "401" in msg or "403" in msg or "API" in msg.upper():
                self._show_error(
                    "Invalid API key — please check and try again."
                )
            else:
                self._show_error(
                    f"Could not connect to Meraki Dashboard:\n{msg[:120]}"
                )
        finally:
            self._connect_btn.setEnabled(True)
            self._connect_btn.setText("Connect")

    def _show_error(self, msg: str) -> None:
        self._error_lbl.setText(msg)
        self._error_lbl.setVisible(True)

    def validated_key(self) -> str:
        return self._validated_key


# ── Entry point ────────────────────────────────────────────────────────────────

def main() -> int:
    _install_handlers()

    app = _App(sys.argv)
    app.setApplicationName(_APP_NAME)
    app.setOrganizationName("GrayBar")

    # Show API key dialog
    dlg = ApiKeyDialog()
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return 0

    # Build Settings from the validated key (no .env)
    settings = Settings(
        api_key=dlg.validated_key(),
        max_retries=4,
        retry_base_seconds=1.0,
        early_access=True,
    )

    window = MainWindowV1(settings, app_name=_APP_NAME, show_credits=False)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
