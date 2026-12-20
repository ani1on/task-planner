from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from client.ui.components.choice import Choice
from client.ui.icons import make_icon

ICONS = {
    "folder": "Папка",
    "star": "Избранное",
    "heart": "Личное",
    "code": "Разработка",
    "flag": "Цель",
    "calendar": "Календарь",
    "grid": "Обзор",
    "list": "Список",
    "columns": "Доска",
    "note": "Заметки",
    "clock": "Время",
    "sun": "Солнце",
    "moon": "Луна",
    "bell": "Напоминания",
}


class IconPicker(Choice):
    def __init__(self, value="folder"):
        super().__init__(7, mode="icon")
        self.setAccessibleName("Иконка проекта")
        for key, label in ICONS.items():
            self.addItem(make_icon(key, "#818cf8", 20), label, key)
        self.setCurrentIndex(max(0, self.findData(value)))


class IconTile(QLabel):
    def __init__(self, key, color, size=36):
        super().__init__()
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_icon(key, color)

    def set_icon(self, key, color):
        self.setStyleSheet(f"background: {color}; border-radius: 10px;")
        self.setPixmap(make_icon(key, "#ffffff", 22).pixmap(22, 22))
