from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
)

from client.ui.icons import make_icon

from .avatar import Avatar
from .badge import Badge


class Header(QFrame):
    """Верхняя панель: уведомления и профиль."""

    notifications_requested = Signal()
    profile_requested = Signal()
    logout_requested = Signal()

    def __init__(self, user: dict | None = None, parent=None):
        super().__init__(parent)

        self.setObjectName("Header")
        self.setFixedHeight(64)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(12)

        notifications = QPushButton()
        notifications.setIcon(make_icon("bell"))
        notifications.setIconSize(QSize(20, 20))
        notifications.setToolTip("Уведомления")
        notifications.setCursor(Qt.CursorShape.PointingHandCursor)
        notifications.setProperty("icon", "true")
        notifications.clicked.connect(self.notifications_requested.emit)

        self.notifications_button = notifications

        self.unread_badge = Badge("0", "danger")
        self.unread_badge.hide()

        self.avatar = Avatar("", size=36)
        self.avatar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.avatar.mousePressEvent = lambda event: self.profile_requested.emit()
        self.avatar.setToolTip("Открыть профиль")
        self.person = QPushButton()
        self.person.setObjectName("ProfileName")
        self.person.setCursor(Qt.PointingHandCursor)
        self.person.clicked.connect(self.profile_requested.emit)
        logo = QLabel("✓")
        logo.setObjectName("LogoMark")
        logo.setAlignment(Qt.AlignCenter)
        logo.setFixedSize(34, 34)
        brand = QLabel("Task Planner")
        brand.setObjectName("Logo")
        layout.addWidget(logo)
        layout.addWidget(brand)
        layout.addSpacing(14)
        self.location = QLabel()
        self.location.setProperty("role", "card-title")
        self.jump = QPushButton("Быстрый переход    Ctrl+K")
        self.jump.setIcon(make_icon("search"))
        self.jump.setObjectName("Jump")
        self.jump.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.location)
        layout.addStretch()
        layout.addWidget(self.jump)
        layout.addSpacing(8)
        self.connection = QLabel("Подключение…")
        self.connection.setObjectName("SyncState")
        self.connection.setProperty("role", "muted")
        layout.addWidget(self.connection)
        layout.addWidget(notifications)
        layout.addWidget(self.unread_badge)
        layout.addWidget(self.avatar)
        layout.addWidget(self.person)

        self.set_user(user)

    def set_user(self, user: dict | None):
        user = user or {}
        self.avatar.set_name(user.get("nick_name") or "Гость")
        self._user = user

        name = user.get("nick_name") or "Гость"
        self.person.setText(
            self.person.fontMetrics().elidedText(name, Qt.ElideRight, 110)
        )
        self.person.setToolTip("Профиль и настройки")

    def set_unread_count(self, count: int):
        count = max(0, int(count or 0))
        self.unread_badge.setText(str(count))
        self.unread_badge.setVisible(count > 0)
