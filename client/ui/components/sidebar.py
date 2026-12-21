from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QPushButton,
)

from client.ui.icons import make_icon

from .nav_button import NavButton

NAV_ITEMS = [
    ("dashboard", "Обзор", "grid"),
    ("tasks", "Задачи", "list"),
    ("kanban", "Доска", "columns"),
    ("projects", "Проекты", "folder"),
    ("calendar", "Календарь", "calendar"),
    ("activity", "Активность", "clock"),
    ("notes", "Заметки", "note"),
    ("settings", "Настройки", "sliders"),
]


class Sidebar(QFrame):
    """Основные разделы приложения в одной строке."""

    navigate = Signal(str)
    theme_toggled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("WorkspaceTabs")
        self.setFixedHeight(52)
        row = QHBoxLayout(self)
        row.setContentsMargins(26, 0, 26, 0)
        row.setSpacing(4)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for key, label, icon in NAV_ITEMS:
            button = NavButton(label, icon)
            button.setFixedHeight(50)
            button.setMinimumWidth(button.fontMetrics().horizontalAdvance(label) + 54)
            button.clicked.connect(lambda _, page=key: self.navigate.emit(page))
            self.buttons[key] = button
            self.group.addButton(button)
            row.addWidget(button)
        row.addStretch()
        self.theme_button = QPushButton()
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.setFixedSize(36, 36)
        self.theme_button.setObjectName("ThemeButton")
        self.theme_button.clicked.connect(self.theme_toggled.emit)
        row.addWidget(self.theme_button)

    def set_active(self, key):
        self.buttons[key].setChecked(True)

    def set_theme(self, theme):
        dark = theme == "dark"
        self.theme_button.setToolTip("Светлая тема" if dark else "Тёмная тема")
        self.theme_button.setIcon(
            make_icon("sun" if dark else "moon", "#e7ae55" if dark else "#45576a", 20)
        )
        for key, _, icon in NAV_ITEMS:
            self.buttons[key].setIcon(
                make_icon(icon, "#b2c4cd" if dark else "#607483", 18)
            )
