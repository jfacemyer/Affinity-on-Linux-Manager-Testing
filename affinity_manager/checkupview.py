"""The Checkup window: checkup.py's answer, with the way to act on it.

The verdict on top, then a card for each thing that needs attention, worst
first: what was found, what it does to Affinity, and either a button that
puts it right or the command to copy. What is fine, or cannot be told, is one
quiet list below, folded away while there is something to act on.

The window changes nothing itself. A card's button closes it and asks the
main window (fix_requested, start_requested), which does the work under its
usual lock and with its usual questions.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import checkup, ui
from .checkup import BAD, GOOD, NOTE, UNSURE
from .report import redact

COLOR_KEYS = {GOOD: "ok", NOTE: "warn", BAD: "bad", UNSURE: "dim"}
# For the System theme, which has no table: readable on light and dark.
SYSTEM_COLORS = {"ok": "#2E9D5B", "warn": "#B07800", "bad": "#D0342C", "dim": "#808080"}

_running: set[QThread] = set()          # kept until finished, whatever became of the window


class MakeThread(QThread):
    done = pyqtSignal(object, str)      # ty: ignore[missing-argument] -- the stub's quirk

    def __init__(self, name: str, path: Path | None, options: dict):
        super().__init__()
        self.name, self.path, self.options = name, path, options

    def run(self):
        try:
            self.done.emit(checkup.make(self.name, self.path, self.options), "")
        except Exception as exc:  # noqa: BLE001 -- shown in the window
            self.done.emit(None, str(exc) or type(exc).__name__)


def _label(text: str, name: str = "", *, select: bool = False) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)    # paths and logs are not HTML
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    if select:
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class CheckupDialog(QDialog):
    fix_requested = pyqtSignal(str, str)    # ty: ignore[missing-argument] -- prefix name, component key
    start_requested = pyqtSignal(str)       # ty: ignore[missing-argument] -- prefix name

    def __init__(self, parent, entries: Sequence[dict], selected: str = "",
                 options: Callable[[], dict] = checkup.options_now, *, busy: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Checkup")
        ui.apply(self)
        self.entries = {e["name"]: Path(e["path"]).expanduser() for e in entries}
        self.options, self.busy = options, busy
        self.result_shown: checkup.Checkup | None = None
        self._thread: MakeThread | None = None

        lay = QVBoxLayout(self)
        lay.setSpacing(12)
        lay.setContentsMargins(20, 16, 20, 16)

        top = QHBoxLayout()
        self.mark = QLabel()
        top.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignTop)
        words = QVBoxLayout()
        words.setSpacing(2)
        self.verdict = QLabel()
        self.verdict.setObjectName("titleLabel")
        self.verdict.setWordWrap(True)
        self.when = _label("", "descriptionLabel")
        words.addWidget(self.verdict)
        words.addWidget(self.when)
        top.addLayout(words, 1)
        self.which = QComboBox()
        self.which.setToolTip("The prefix to check, together with this computer")
        self.which.addItems(list(self.entries))
        if selected in self.entries:
            self.which.setCurrentText(selected)
        self.which.setVisible(bool(self.entries))
        self.which.currentTextChanged.connect(lambda _name: self.check())
        top.addWidget(self.which, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(top)

        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lay.addWidget(self.area, 1)

        bottom = QHBoxLayout()
        self.again = QPushButton("Check again")
        self.again.setToolTip("Read everything again, after putting something right")
        self.again.clicked.connect(self.check)
        self.start = QPushButton("Start and check…")
        self.start.setToolTip("Start Affinity in this prefix and report what it really uses: "
                              "the part of a checkup that cannot be read from files")
        self.start.clicked.connect(self._start)
        self.copy = QPushButton("Copy as text")
        self.copy.setToolTip("The whole checkup, to paste into a message or an issue. Your home "
                             "folder, user name and computer name are taken out.")
        self.copy.clicked.connect(self._copy)
        close = QPushButton("Close")
        close.setDefault(True)
        close.clicked.connect(self.accept)
        for button in (self.again, self.start, self.copy):
            button.setAutoDefault(False)
            bottom.addWidget(button)
        bottom.addStretch(1)
        bottom.addWidget(close)
        lay.addLayout(bottom)
        self.resize(760, 640)
        self.check()

    # ── checking ─────────────────────────────────────────────────────────────

    @property
    def name(self) -> str:
        return self.which.currentText()

    def check(self) -> None:
        self.verdict.setText("Checking…")
        self.when.setText("")
        self.mark.setText("")
        for button in (self.again, self.start, self.copy):
            button.setEnabled(False)
        thread = MakeThread(self.name, self.entries.get(self.name), self.options())
        self._thread = thread
        # Only the newest check is shown: another prefix may have been
        # chosen while this one was read.
        thread.done.connect(lambda made, error, t=thread: self._made(made, error)
                            if t is self._thread else None)
        _running.add(thread)
        thread.finished.connect(lambda: _running.discard(thread))
        thread.start()

    def _made(self, made, error: str) -> None:
        self.again.setEnabled(True)
        if made is None:
            self.verdict.setText("The checkup could not be done")
            self.when.setText(error)
            self.area.setWidget(QWidget())
            return
        self.show_result(made)

    # ── showing ──────────────────────────────────────────────────────────────

    def _color(self, level: str) -> str:
        key = COLOR_KEYS[level]
        return (ui.colors() or SYSTEM_COLORS).get(key) or SYSTEM_COLORS[key]

    def show_result(self, made: checkup.Checkup) -> None:
        self.result_shown = made
        self.copy.setEnabled(True)
        self.start.setEnabled(bool(made.prefix) and not self.busy)
        self.verdict.setText(made.verdict)
        self.when.setText((f"{made.prefix} and this computer" if made.prefix else "This computer")
                          + f", checked {made.made}. Checking changes nothing.")
        self.mark.setText(checkup.MARKS[made.level])
        self.mark.setStyleSheet(f"color: {self._color(made.level)}; font-size: 26px; "
                                "background: transparent; padding-right: 6px;")
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(12)
        lay.setContentsMargins(0, 0, 8, 0)
        cards = [(s, i) for level in (BAD, NOTE) for s in made.sections
                 for i in s.items if i.level == level]
        for section, item in cards:
            lay.addWidget(self._card(section.title, item))
        lay.addWidget(self._rest(made, folded=bool(cards)))
        lay.addStretch(1)
        self.area.setWidget(page)

    def _card(self, where: str, item: checkup.Item) -> QFrame:
        card = QFrame()
        card.setObjectName("checkupCard")
        c = ui.colors()
        colors = f"background-color: {c['surface']};" if c else ""
        card.setStyleSheet(
            f"QFrame#checkupCard {{ {colors} border: none; border-radius: 6px; "
            f"border-left: 4px solid {self._color(item.level)}; }}"
            "QFrame#checkupCard QLabel { background: transparent; }")
        lay = QVBoxLayout(card)
        lay.setSpacing(6)
        lay.setContentsMargins(16, 12, 14, 12)
        head = QHBoxLayout()
        title = _label(item.title, "sectionTitle")
        head.addWidget(title, 1)
        head.addWidget(_label(where, "cardCaption"), 0, Qt.AlignmentFlag.AlignRight)
        lay.addLayout(head)
        if item.effect:
            lay.addWidget(_label(item.effect))
        lay.addWidget(_label("Found: " + item.found, "descriptionLabel", select=True))
        if item.then_also:
            lay.addWidget(_label("Then also: " + ", ".join(item.then_also)
                                 + ". They need this first.", "descriptionLabel"))
        if item.remedy:
            lay.addWidget(_label(item.remedy))
        if item.command:
            row = QHBoxLayout()
            line = QLineEdit(item.command)
            line.setReadOnly(True)
            line.setCursorPosition(0)
            copy = QPushButton("Copy")
            copy.setAutoDefault(False)
            copy.setToolTip("Copy the command, to paste into a terminal")
            copy.clicked.connect(lambda: self._to_clipboard(item.command, copy, "Copy"))
            row.addWidget(line, 1)
            row.addWidget(copy)
            lay.addLayout(row)
        if item.fix:
            row = QHBoxLayout()
            button = QPushButton(f"{item.button} {item.title}")
            button.setAutoDefault(False)
            button.setProperty("class", "primary")
            button.setEnabled(not self.busy)
            button.setToolTip("The manager is busy with something else" if self.busy else
                              "The same as the button on its row in the state panel")
            button.clicked.connect(lambda: self._fix(item.fix))
            row.addWidget(button)
            row.addStretch(1)
            lay.addLayout(row)
        return card

    def _rest(self, made: checkup.Checkup, folded: bool) -> QWidget:
        """Everything with nothing to do about it, a line each."""
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        rest = [(s.title, [i for i in s.items if i.level in (GOOD, UNSURE)]) for s in made.sections]
        rest = [(title, items) for title, items in rest if items]
        good = len(made.at(GOOD))
        unsure = len(made.at(UNSURE))
        text = f"{good} fine" + (f", {unsure} not known" if unsure else "")
        toggle = QPushButton()
        toggle.setToolTip("Show or hide what needs nothing done")
        toggle.setAutoDefault(False)
        toggle.setCheckable(True)
        toggle.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        lines = QWidget()
        grid = QGridLayout(lines)
        grid.setContentsMargins(4, 4, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(5)
        grid.setColumnStretch(2, 1)
        row = 0
        for title, items in rest:
            grid.addWidget(_label(title, "sectionTitle"), row, 0, 1, 3)
            row += 1
            for item in items:
                mark = QLabel(checkup.MARKS[item.level])
                mark.setStyleSheet(f"color: {self._color(item.level)}; background: transparent;")
                name = QLabel(item.title)
                top = Qt.AlignmentFlag.AlignTop
                grid.addWidget(mark, row, 0, top)
                grid.addWidget(name, row, 1, top)
                grid.addWidget(_label(item.found, "descriptionLabel", select=True), row, 2, top)
                row += 1

        def show(on: bool) -> None:
            lines.setVisible(on)
            toggle.setText(f"{'▾' if on else '▸'} {text}")
        toggle.toggled.connect(show)
        toggle.setChecked(not folded)
        show(not folded)
        lay.addWidget(toggle)
        lay.addWidget(lines)
        return box

    # ── acting ───────────────────────────────────────────────────────────────

    def _to_clipboard(self, text: str, button: QPushButton, word: str) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
            button.setText("Copied")
            timer = QTimer(button)          # the button's own, so it goes with it
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: button.setText(word))
            timer.start(1500)

    def _copy(self) -> None:
        if self.result_shown is not None:
            self._to_clipboard(redact(checkup.as_text(self.result_shown)), self.copy, "Copy as text")

    def _fix(self, key: str) -> None:
        name = self.name
        self.accept()
        self.fix_requested.emit(name, key)

    def _start(self) -> None:
        name = self.name
        self.accept()
        self.start_requested.emit(name)
