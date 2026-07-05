"""PDF password-recovery dialog (multi-threaded brute force / dictionary).

Intended for recovering the password of a PDF you own but have forgotten.
"""
from __future__ import annotations

import math
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QProgressBar,
    QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from pdf_editor.core import password_recovery as pr
from pdf_editor.workers.bruteforce_controller import BruteForceController


def _fmt(n) -> str:
    try:
        return f"{int(n):,}"
    except (ValueError, TypeError):
        return str(n)


def _fmt_duration(seconds: float) -> str:
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m {s}s"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


class _ThreadPanel(QFrame):
    """A compact panel showing the password a thread is currently trying.

    Samples arrive in bursts (one per completed batch); a small timer animates
    through them so the display looks continuously live.
    """

    def __init__(self, slot: int):
        super().__init__()
        self.slot = slot
        self.tries = 0
        self._queue = []
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(
            "background:#0b0f0b; border:1px solid #1f7a1f; border-radius:6px;")
        self.setMinimumSize(170, 96)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)
        self.title = QLabel(f"\u25CF thread {slot + 1}")
        self.title.setStyleSheet("color:#2ecc40; font-weight:700; border:none; font-size:11px;")
        layout.addWidget(self.title)

        mono = QFont("Consolas")
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSize(16)
        mono.setBold(True)
        self.current = QLabel("\u2013")
        self.current.setFont(mono)
        self.current.setStyleSheet("color:#39ff14; border:none;")
        self.current.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.current, 1)

        self.count_label = QLabel("0 tried")
        self.count_label.setStyleSheet("color:#1f7a1f; border:none; font-size:10px;")
        self.count_label.setAlignment(Qt.AlignRight)
        layout.addWidget(self.count_label)

        # Timer that flickers through queued samples ~14x/sec.
        self._timer = QTimer(self)
        self._timer.setInterval(70)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def push(self, samples, count: int) -> None:
        self.tries += count
        if samples:
            # Keep only the most recent handful so the display stays current.
            self._queue = list(samples)[-8:]
        self.count_label.setText(f"{_fmt(self.tries)} tried")

    def _tick(self) -> None:
        if not self._queue:
            return
        pw = self._queue.pop(0)
        shown = pw if len(pw) <= 20 else pw[:20] + "\u2026"
        self.current.setText(shown if shown else "\u2013")

    def mark_done(self, text: str) -> None:
        self._timer.stop()
        self.title.setText(f"\u25CF thread {self.slot + 1} \u2014 {text}")


class BruteForceDialog(QDialog):
    def __init__(self, pdf_path: str, filename: str, parent=None):
        super().__init__(parent)
        self.pdf_path = pdf_path
        self.found_password = None
        self._controller: BruteForceController | None = None

        self.setWindowTitle("Password Recovery")
        self.setModal(True)
        self.setMinimumSize(680, 720)
        self.resize(880, 860)

        root = QVBoxLayout(self)

        banner = QLabel(
            f"Recovering password for <b>{filename}</b>.<br>"
            "<span style='color:#9aa0a6'>Only use this on PDFs you own or are "
            "authorised to access.</span>"
        )
        banner.setWordWrap(True)
        root.addWidget(banner)

        # --- Attack mode ---------------------------------------------------
        mode_box = QGroupBox("Attack mode")
        mode_form = QFormLayout(mode_box)
        self.mode = QComboBox()
        self.mode.addItems([
            "Numeric PIN (digits only)",
            "Alphanumeric (letters + numbers)",
            "Custom character set",
            "Mask (prefix + characters + suffix)",
            "Wordlist / dictionary file",
        ])
        self.mode.currentIndexChanged.connect(self._on_mode_changed)
        mode_form.addRow("Mode:", self.mode)
        self.try_common = QCheckBox("Try common/weak passwords first")
        self.try_common.setChecked(True)
        self.try_common.stateChanged.connect(self._update_estimate)
        mode_form.addRow("", self.try_common)
        root.addWidget(mode_box)

        # --- Character set -------------------------------------------------
        self.charset_box = QGroupBox("Character set")
        cs = QGridLayout(self.charset_box)
        self.cb_digits = QCheckBox("Digits 0-9")
        self.cb_lower = QCheckBox("Lowercase a-z")
        self.cb_upper = QCheckBox("Uppercase A-Z")
        self.cb_symbols = QCheckBox("Symbols")
        self.cb_space = QCheckBox("Space")
        self.cb_digits.setChecked(True)
        for i, cb in enumerate((self.cb_digits, self.cb_lower, self.cb_upper,
                                self.cb_symbols, self.cb_space)):
            cb.stateChanged.connect(self._update_estimate)
            cs.addWidget(cb, i // 2, i % 2)
        cs.addWidget(QLabel("Extra characters:"), 3, 0)
        self.custom_chars = QLineEdit()
        self.custom_chars.setPlaceholderText("e.g. .-_@")
        self.custom_chars.textChanged.connect(self._update_estimate)
        cs.addWidget(self.custom_chars, 3, 1)
        root.addWidget(self.charset_box)

        # --- Length & mask -------------------------------------------------
        self.length_box = QGroupBox("Length & pattern")
        lf = QFormLayout(self.length_box)
        len_row = QHBoxLayout()
        self.min_len = QSpinBox()
        self.min_len.setRange(1, 64)
        self.min_len.setValue(1)
        self.max_len = QSpinBox()
        self.max_len.setRange(1, 64)
        self.max_len.setValue(6)
        self.min_len.valueChanged.connect(self._sync_lengths)
        self.max_len.valueChanged.connect(self._sync_lengths)
        len_row.addWidget(QLabel("min"))
        len_row.addWidget(self.min_len)
        len_row.addWidget(QLabel("max"))
        len_row.addWidget(self.max_len)
        len_row.addStretch(1)
        lf.addRow("Length range:", self._wrap(len_row))
        self.prefix = QLineEdit()
        self.suffix = QLineEdit()
        self.prefix.textChanged.connect(self._update_estimate)
        self.suffix.textChanged.connect(self._update_estimate)
        self.prefix_row = self._wrap_labeled("Prefix (mask):", self.prefix)
        self.suffix_row = self._wrap_labeled("Suffix (mask):", self.suffix)
        lf.addRow(self.prefix_row)
        lf.addRow(self.suffix_row)
        root.addWidget(self.length_box)

        # --- Wordlist ------------------------------------------------------
        self.wordlist_box = QGroupBox("Wordlist file")
        wl = QHBoxLayout(self.wordlist_box)
        self.wordlist_path = QLineEdit()
        self.wordlist_path.setPlaceholderText("Path to a .txt wordlist (one password per line)")
        self.wordlist_path.textChanged.connect(self._update_estimate)
        browse = QPushButton("Browse\u2026")
        browse.clicked.connect(self._browse_wordlist)
        wl.addWidget(self.wordlist_path)
        wl.addWidget(browse)
        root.addWidget(self.wordlist_box)

        # --- Performance ---------------------------------------------------
        perf_box = QGroupBox("Performance")
        pf = QFormLayout(perf_box)
        cpu = os.cpu_count() or 4
        self.workers = QSpinBox()
        self.workers.setRange(1, 256)
        self.workers.setValue(cpu)
        pf.addRow("Parallel processes:", self.workers)
        cpu_note = QLabel(
            f"Your CPU has <b>{cpu}</b> logical cores. Using more than "
            f"<b>{cpu}</b> processes won't speed things up (they just compete "
            "for the same cores); ~"
            f"{cpu} is the effective maximum.")
        cpu_note.setWordWrap(True)
        cpu_note.setStyleSheet("color:#9aa0a6; font-size:11px;")
        pf.addRow("", cpu_note)
        self.estimate_label = QLabel("\u2013")
        self.estimate_label.setStyleSheet("color:#9aa0a6;")
        pf.addRow("Combinations:", self.estimate_label)
        root.addWidget(perf_box)

        # --- Progress ------------------------------------------------------
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        root.addWidget(self.progress)
        self.status = QLabel("Ready.")
        root.addWidget(self.status)

        # --- Live per-thread activity (hacker-style grid) -----------------
        self.threads_box = QGroupBox("Live threads \u2014 each panel shows the combinations it is trying")
        tv = QVBoxLayout(self.threads_box)
        self.threads_scroll = QScrollArea()
        self.threads_scroll.setWidgetResizable(True)
        self.threads_scroll.setMinimumHeight(220)
        self.threads_container = QWidget()
        self.threads_grid = QGridLayout(self.threads_container)
        self.threads_grid.setSpacing(6)
        self.threads_scroll.setWidget(self.threads_container)
        tv.addWidget(self.threads_scroll)
        root.addWidget(self.threads_box, 1)
        self._thread_panels = {}

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(60)
        root.addWidget(self.log)

        # --- Buttons -------------------------------------------------------
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("Start")
        self.start_btn.setObjectName("accent")
        self.start_btn.clicked.connect(self._start)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop)
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.stop_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(self.close_btn)
        root.addLayout(btn_row)

        self._total = None
        self._on_mode_changed(0)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _wrap(layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        return w

    @staticmethod
    def _wrap_labeled(label_text: str, widget) -> QWidget:
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel(label_text))
        row.addWidget(widget, 1)
        return w

    def _sync_lengths(self) -> None:
        if self.max_len.value() < self.min_len.value():
            self.max_len.setValue(self.min_len.value())
        self._update_estimate()

    def _on_mode_changed(self, index: int) -> None:
        is_numeric = index == 0
        is_alnum = index == 1
        is_custom = index == 2
        is_mask = index == 3
        is_wordlist = index == 4
        # Character-set checkboxes only shown for custom/mask.
        self.charset_box.setVisible(is_custom or is_mask)
        self.length_box.setVisible(not is_wordlist)
        self.wordlist_box.setVisible(is_wordlist)
        self.prefix_row.setVisible(is_mask)
        self.suffix_row.setVisible(is_mask)
        self._update_estimate()

    def _browse_wordlist(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select wordlist", "", "Text files (*.txt *.lst *.dic);;All files (*.*)")
        if path:
            self.wordlist_path.setText(path)

    def _current_charset(self) -> str:
        index = self.mode.currentIndex()
        if index == 0:  # numeric
            return pr.CHARSETS["digits"]
        if index == 1:  # alphanumeric (letters + numbers)
            return (pr.CHARSETS["digits"] + pr.CHARSETS["lower"]
                    + pr.CHARSETS["upper"])
        flags = {
            "digits": self.cb_digits.isChecked(),
            "lower": self.cb_lower.isChecked(),
            "upper": self.cb_upper.isChecked(),
            "symbols": self.cb_symbols.isChecked(),
            "space": self.cb_space.isChecked(),
        }
        return pr.build_charset(flags, self.custom_chars.text())

    def build_config(self) -> dict:
        index = self.mode.currentIndex()
        cfg = {"try_common": self.try_common.isChecked()}
        if index == 4:  # wordlist
            cfg["mode"] = "wordlist"
            cfg["wordlist"] = self.wordlist_path.text().strip()
            return cfg
        cfg["mode"] = "charset"
        cfg["charset"] = self._current_charset()
        cfg["min_len"] = self.min_len.value()
        cfg["max_len"] = self.max_len.value()
        if index == 3:  # mask
            cfg["prefix"] = self.prefix.text()
            cfg["suffix"] = self.suffix.text()
        return cfg

    def _update_estimate(self) -> None:
        try:
            cfg = self.build_config()
        except Exception:
            self.estimate_label.setText("\u2013")
            return
        if cfg.get("mode") == "charset" and not cfg.get("charset"):
            self.estimate_label.setText("select at least one character type")
            self._total = None
            return
        total = pr.estimate_total(cfg)
        self._total = total
        if total is None:
            self.estimate_label.setText("very large (unbounded) \u2014 use Stop when needed")
        else:
            self.estimate_label.setText(f"{_fmt(total)} candidates")

    # ------------------------------------------------------------------ #
    def _log(self, message: str) -> None:
        self.log.appendPlainText(message)

    def _start(self) -> None:
        cfg = self.build_config()
        if cfg["mode"] == "wordlist":
            if not cfg.get("wordlist") or not os.path.isfile(cfg["wordlist"]):
                self.status.setText("Please choose a valid wordlist file.")
                return
        elif not cfg.get("charset"):
            self.status.setText("Select at least one character type.")
            return

        self.found_password = None
        self.progress.setRange(0, 0)  # busy indicator until first progress tick
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.close_btn.setEnabled(False)
        self._set_inputs_enabled(False)
        self.status.setText("Starting workers\u2026")
        n = self.workers.value()
        self._log(f"Started ({cfg['mode']}) with {n} processes.")

        # Build the live-thread grid, auto-arranged (cols = ceil(sqrt(n))).
        self._build_thread_grid(n)

        # Smaller batches -> more frequent live updates per thread.
        self._controller = BruteForceController(
            self.pdf_path, cfg, workers=n, batch_size=25)
        self._controller.progress.connect(self._on_progress)
        self._controller.workerActivity.connect(self._on_worker_activity)
        self._controller.finished.connect(self._on_finished)
        self._controller.start()

    def _build_thread_grid(self, n: int) -> None:
        # Clear any previous panels.
        while self.threads_grid.count():
            item = self.threads_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._thread_panels = {}
        cols = max(1, math.ceil(math.sqrt(n)))
        for slot in range(n):
            panel = _ThreadPanel(slot)
            self.threads_grid.addWidget(panel, slot // cols, slot % cols)
            self._thread_panels[slot] = panel

    def _on_worker_activity(self, slot: int, samples, count: int) -> None:
        panel = self._thread_panels.get(slot)
        if panel is not None:
            panel.push(samples or [], count)

    def _stop(self) -> None:
        if self._controller is not None:
            self.status.setText("Stopping\u2026")
            self._controller.cancel()
            self.stop_btn.setEnabled(False)

    def _on_progress(self, tried: int, rate: float, elapsed: float, last: str) -> None:
        if self._total:
            pct = min(100, int(tried * 100 / self._total))
            self.progress.setRange(0, 100)
            self.progress.setValue(pct)
            remaining = max(0, self._total - tried)
            eta = _fmt_duration(remaining / rate) if rate > 0 else "\u2013"
            self.status.setText(
                f"Tried {_fmt(tried)} / {_fmt(self._total)}  \u2022  "
                f"{_fmt(rate)}/s  \u2022  ETA {eta}")
        else:
            self.status.setText(
                f"Tried {_fmt(tried)}  \u2022  {_fmt(rate)}/s  \u2022  "
                f"elapsed {_fmt_duration(elapsed)}")

    def _on_finished(self, password, tried: int, status: str) -> None:
        self.progress.setRange(0, 100)
        self._set_inputs_enabled(True)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.close_btn.setEnabled(True)
        self._controller = None

        if status == "found":
            self.found_password = password
            self.progress.setValue(100)
            self.status.setText(f"\u2713 Password found: {password}")
            self.status.setStyleSheet("color:#4caf50; font-weight:600;")
            self._log(f"SUCCESS after {_fmt(tried)} attempts. Password: {password}")
            for panel in self._thread_panels.values():
                panel.mark_done("password found")
            self.close_btn.setText("Unlock & Close")
            self.close_btn.setObjectName("accent")
            self.close_btn.style().unpolish(self.close_btn)
            self.close_btn.style().polish(self.close_btn)
            self.close_btn.clicked.disconnect()
            self.close_btn.clicked.connect(self.accept)
        elif status == "cancelled":
            self.status.setText(f"Stopped after {_fmt(tried)} attempts.")
            self._log("Cancelled by user.")
        elif status == "error":
            self.status.setText(f"Error: {password}")
            self._log(f"Error: {password}")
        else:
            self.progress.setValue(100)
            self.status.setText(
                f"Exhausted all {_fmt(tried)} candidates \u2014 password not found.")
            self._log("Search space exhausted. Try a larger charset/length.")

    def _set_inputs_enabled(self, enabled: bool) -> None:
        for w in (self.mode, self.charset_box, self.length_box, self.wordlist_box,
                  self.try_common, self.workers):
            w.setEnabled(enabled)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._controller is not None:
            self._controller.cancel()
            self._controller.wait(3000)
        super().closeEvent(event)
