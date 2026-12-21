"""Keyboard-editable local time with a dedicated calendar editor."""

from PySide6.QtCore import QDate, QDateTime, QLocale, Qt, QTime
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QDateTimeEdit,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTimeEdit,
    QVBoxLayout,
)

from client.ui.icons import make_icon


class DateDialog(QDialog):
    def __init__(self, value, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Дата и время")
        self.setMinimumWidth(404)
        self.selected = value.date()
        self.month = self.selected.addDays(1 - self.selected.day())
        self.ru = QLocale(QLocale.Russian)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)
        top = QHBoxLayout()
        layout.addLayout(top)
        self.heading = QLabel()
        self.heading.setAlignment(Qt.AlignCenter)
        self.heading.setProperty("role", "section-title")
        self._button(top, "←", lambda: self.shift(-1))
        top.addWidget(self.heading, 1)
        self._button(top, "→", lambda: self.shift(1))
        calendar = QGridLayout()
        calendar.setSpacing(4)
        layout.addLayout(calendar)
        for i, day in enumerate(("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")):
            label = QLabel(day)
            label.setAlignment(Qt.AlignCenter)
            label.setProperty("role", "muted")
            calendar.addWidget(label, 0, i)
        self.days = []
        for i in range(42):
            b = QPushButton()
            b.setAutoDefault(False)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setObjectName("Day")
            b.setFixedSize(46, 34)
            b.clicked.connect(lambda _, j=i: self.select(self.first.addDays(j)))
            self.days.append(b)
            calendar.addWidget(b, 1 + i // 7, i % 7)
        shortcuts = QHBoxLayout()
        layout.addLayout(shortcuts)
        self._button(shortcuts, "Сегодня", lambda: self.select(QDate.currentDate()))
        self._button(
            shortcuts, "Завтра", lambda: self.select(QDate.currentDate().addDays(1))
        )
        clock = QHBoxLayout()
        layout.addLayout(clock)
        self.time = QTimeEdit(value.time())
        self.time.setDisplayFormat("HH:mm")
        self.time.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.time.setAlignment(Qt.AlignCenter)
        clock.addWidget(self.time)
        for h in (9, 12, 18):
            self._button(
                clock, f"{h:02d}:00", lambda hour=h: self.time.setTime(QTime(hour, 0))
            )
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self._button(actions, "Отмена", self.reject)
        self.confirm = self._button(actions, "", self.accept)
        self.confirm.setProperty("variant", "primary")
        self.confirm.setDefault(True)
        self.render()

    def _button(self, layout, text, action):
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.setCursor(Qt.PointingHandCursor)
        button.setProperty("variant", "secondary")
        button.clicked.connect(lambda _: action())
        layout.addWidget(button)
        return button

    def shift(self, n):
        month = self.month.addMonths(n)
        if 1752 < month.year() <= 9999:
            self.month = month
            self.render()

    def select(self, day):
        self.selected = day
        self.month = day.addDays(1 - day.day())
        self.render()

    def render(self):
        self.heading.setText(
            self.ru.standaloneMonthName(self.month.month()).capitalize()
            + f" {self.month.year()}"
        )
        self.confirm.setText(
            "Выбрать  " + self.ru.toString(self.selected, "d MMM yyyy")
        )
        self.first = self.month.addDays(1 - self.month.dayOfWeek())
        for i, b in enumerate(self.days):
            date = self.first.addDays(i)
            b.setText(str(date.day()))
            b.setChecked(date == self.selected)
            b.setEnabled(date.month() == self.month.month())
            b.setAccessibleName(self.ru.toString(date, "d MMMM yyyy"))
            b.setProperty("today", date == QDate.currentDate())
            b.style().unpolish(b)
            b.style().polish(b)


class DateField(QDateTimeEdit):
    def __init__(self, value=None):
        super().__init__(value or QDateTime.currentDateTime())
        self.setDisplayFormat("dd.MM.yyyy HH:mm")
        self.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.setLocale(QLocale(QLocale.Russian))
        self.setMinimumWidth(166)
        self.pick = self.lineEdit().addAction(
            make_icon("calendar", "#7491aa", 18), QLineEdit.TrailingPosition
        )
        self.pick.setToolTip("Выбрать дату и время · F4")
        self.pick.triggered.connect(self.open_calendar)
        shortcut = QShortcut(QKeySequence("F4"), self)
        shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.open_calendar)

    def open_calendar(self):
        dialog = DateDialog(self.dateTime(), self)
        if dialog.exec():
            selected = self.dateTime()
            selected.setDate(dialog.selected)
            selected.setTime(dialog.time.time())
            self.setDateTime(selected)
            dialog.deleteLater()
            return True
        dialog.deleteLater()
        return False
