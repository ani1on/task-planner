"""Direct selection for short sets and keyboard search for large collections."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from client.core.constants import PROJECT_COLORS
from client.ui.icons import make_icon


class SearchDialog(QDialog):
    def __init__(self, title, labels, selected=-1, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setObjectName("SearchDialog")
        self.resize(450, 420)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(12)
        heading = QLabel(title)
        heading.setProperty("role", "section-title")
        root.addWidget(heading)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Начните вводить название…")
        self.search.addAction(make_icon("search"), QLineEdit.LeadingPosition)
        root.addWidget(self.search)
        self.results = QListWidget()
        self.results.setObjectName("Results")
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for i, label in enumerate(labels):
            item = QListWidgetItem(label)
            item.setToolTip(label)
            if i == selected:
                item.setIcon(make_icon("star", "#8b83e9"))
            self.results.addItem(item)
        root.addWidget(self.results, 1)
        self.hint = QLabel()
        self.hint.setProperty("role", "muted")
        root.addWidget(self.hint)
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.choose)
        self.results.itemClicked.connect(self.choose)
        self.results.itemActivated.connect(self.choose)
        for key, step in (("Down", 1), ("Up", -1)):
            shortcut = QShortcut(QKeySequence(key), self.search)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(lambda delta=step: self.move_cursor(delta))
        self.filter("")
        if selected >= 0:
            self.results.setCurrentRow(selected)
        self.search.setFocus()

    def filter(self, text):
        words = text.casefold().split()
        self.visible_rows = []
        for i in range(self.results.count()):
            item = self.results.item(i)
            match = all(word in item.text().casefold() for word in words)
            item.setHidden(not match)
            if match:
                self.visible_rows.append(i)
        self.results.setCurrentRow(self.visible_rows[0] if self.visible_rows else -1)
        self.hint.setText(
            "↑ ↓   Выбор     Enter   Открыть     Esc   Отмена"
            if self.visible_rows
            else "Ничего не найдено. Измените запрос."
        )

    def move_cursor(self, step):
        if self.results.currentRow() in self.visible_rows:
            index = self.visible_rows.index(self.results.currentRow())
            self.results.setCurrentRow(
                self.visible_rows[(index + step) % len(self.visible_rows)]
            )

    def choose(self, *_):
        if self.results.currentRow() in self.visible_rows:
            self.accept()


class Choice(QWidget):
    currentIndexChanged = Signal(int)
    activated = Signal(int)

    def __init__(self, columns=4, *, mode="text", search=None):
        super().__init__()
        self.options = []
        self.index = -1
        self.mode = mode
        self.columns = columns
        self.group = QButtonGroup(self)
        self.group.idClicked.connect(self._activate)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(5)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search = search
        if search:
            self.trigger = QPushButton("Выбрать…")
            self.trigger.setIcon(make_icon("search"))
            self.trigger.setProperty("choice", "true")
            self.trigger.setAccessibleName(search)
            self.trigger.setCursor(Qt.PointingHandCursor)
            self.trigger.setAutoDefault(False)
            self.trigger.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            self.trigger.setMinimumWidth(128)
            self.trigger.clicked.connect(self.open_search)
            self.grid.addWidget(self.trigger, 0, 0)
            self.setFocusProxy(self.trigger)

    def open_search(self):
        if not self.options:
            return
        dialog = SearchDialog(
            self.search, [option[0] for option in self.options], self.index, self
        )
        if dialog.exec():
            self._activate(dialog.results.currentRow())
        dialog.deleteLater()

    def _activate(self, index):
        self.setCurrentIndex(index)
        self.activated.emit(index)

    def addItem(self, *args):
        icon, label, value = args if len(args) == 3 else (QIcon(), *args)
        i = len(self.options)
        label = label or "Без названия"
        self.options.append((label, value))
        if not self.search:
            button = QPushButton(label)
            button.setAccessibleName(label)
            button.setToolTip(label)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setAutoDefault(False)
            button.setProperty("choice", "true")
            if self.mode == "color":
                button.setText("")
                button.setStyleSheet(
                    f"QPushButton {{background:{PROJECT_COLORS[value]};color:white;padding:0;border:3px solid transparent;border-radius:14px;}} QPushButton:checked {{border:3px solid #acb6cd;}}"
                )
                button.setFixedSize(30, 30)
                button.toggled.connect(
                    lambda on, b=button: b.setText("✓" if on else "")
                )
            elif self.mode == "icon":
                button.setText("")
                button.setIconSize(QSize(20, 20))
                button.setFixedSize(34, 34)
            elif self.mode == "stage":
                button.setText(["План", "В работе", "Проверка", "Готово"][i])
                button.setProperty("stage", "true")
            if not icon.isNull():
                button.setIcon(icon)
            self.group.addButton(button, i)
            self.grid.addWidget(button, i // self.columns, i % self.columns)
        if i == 0:
            self.setCurrentIndex(0)

    def clear(self):
        for button in self.group.buttons():
            self.grid.removeWidget(button)
            self.group.removeButton(button)
            button.hide()
            button.deleteLater()
        self.options.clear()
        self.setCurrentIndex(-1)

    def model(self):
        return self

    def item(self, index):
        return self.group.button(index)

    def findData(self, data):
        return next(
            (i for i, (_, value) in enumerate(self.options) if data == value), -1
        )

    def currentIndex(self):
        return self.index

    def currentData(self):
        return self.options[self.index][1] if self.index >= 0 else None

    def currentText(self):
        return self.options[self.index][0] if self.index >= 0 else ""

    def setCurrentIndex(self, index):
        index = index if 0 <= index < len(self.options) else -1
        changed = index != self.index
        self.index = index
        if self.search:
            self.trigger.setToolTip(f"{self.search} · {self.currentText()}")
            self._caption()
        elif index >= 0:
            self.group.button(index).setChecked(True)
        elif self.group.checkedButton():
            self.group.setExclusive(False)
            self.group.checkedButton().setChecked(False)
            self.group.setExclusive(True)
        if changed:
            self.currentIndexChanged.emit(index)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.search:
            self._caption()

    def _caption(self):
        text = self.currentText() or "Выбрать…"
        self.trigger.setText(
            self.trigger.fontMetrics().elidedText(
                text, Qt.ElideRight, max(80, self.width() - 44)
            )
        )
