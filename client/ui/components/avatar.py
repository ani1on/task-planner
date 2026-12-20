from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QLabel


class Avatar(QLabel):
    """Кружок с инициалами пользователя."""

    def __init__(
        self,
        name: str = "",
        size: int = 36,
        parent=None,
    ):
        super().__init__(parent)

        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setProperty("component", "avatar")
        self.setStyleSheet(f"border-radius: {size // 2}px;")

        self.set_name(name)

    def set_name(self, name: str):
        self.setText(self.initials(name))

    def set_photo(self, png):
        image = QPixmap()
        if not png or not image.loadFromData(png, "PNG"):
            return
        size = self.width()
        result = QPixmap(size, size)
        result.fill(Qt.transparent)
        with QPainter(result) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            mask = QPainterPath()
            mask.addEllipse(0, 0, size, size)
            painter.setClipPath(mask)
            painter.drawPixmap(self.rect(), image)
        self.setPixmap(result)

    @staticmethod
    def initials(name: str) -> str:
        parts = [part for part in (name or "").split() if part]

        if not parts:
            return "?"

        if len(parts) == 1:
            return parts[0][:2].upper()

        return (parts[0][0] + parts[1][0]).upper()
