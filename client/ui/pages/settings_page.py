from PySide6.QtCore import QBuffer, QIODevice, QSettings, Qt, Signal
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

from client.core.worker import run_async
from client.services.auth import AuthService
from client.services.health import HealthService
from client.themes.manager import ACCENTS
from client.ui.components import (
    Avatar,
    DangerButton,
    SecondaryButton,
    SectionTitle,
)
from client.ui.components.choice import Choice
from client.ui.components.sidebar import NAV_ITEMS
from client.ui.dialogs import ErrorDialog, PasswordDialog, ProfileDialog
from client.ui.error_handler import handle_api_error
from client.ui.icons import make_icon

from .base_page import BasePage


class SettingsPage(BasePage):
    theme_selected = Signal(str)
    accent_selected = Signal(str)
    profile_changed = Signal()
    logout_requested = Signal()

    def __init__(
        self,
        user: dict | None = None,
        auth_service: AuthService | None = None,
        parent=None,
    ):
        super().__init__("Настройки", "Профиль, внешний вид и уведомления")

        self.auth_service = auth_service
        self.health_service = (
            HealthService(auth_service.api) if auth_service is not None else None
        )

        self.local = QSettings("TaskPlanner", "Preferences")
        server = getattr(getattr(auth_service, "api", None), "base_url", "")
        self.local.beginGroup(f"{server.encode().hex()}/{(user or {}).get('id', 0)}")
        self._build_profile(user)
        self._build_appearance()
        self._build_notifications()
        self._build_account()
        self._build_connection_status()

    def _section(self, title: str) -> QVBoxLayout:
        card = QFrame()
        card.setProperty("component", "card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        layout.addWidget(SectionTitle(title))

        self.content_layout.addWidget(card)

        return layout

    def _build_profile(self, user: dict | None):
        layout = self._section("Профиль")

        row = QHBoxLayout()
        row.setSpacing(14)

        self.profile_avatar = Avatar("", size=56)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        self.profile_name = QLabel()
        self.profile_name.setProperty("role", "card-title")

        self.profile_email = QLabel()
        self.profile_email.setProperty("role", "muted")

        text_layout.addWidget(self.profile_name)
        text_layout.addWidget(self.profile_email)

        row.addWidget(self.profile_avatar)
        row.addLayout(text_layout)
        row.addStretch()

        change_profile = SecondaryButton("Изменить")
        change_profile.clicked.connect(self.edit_profile)

        self.photo_button = SecondaryButton("Выбрать фото")
        self.photo_button.clicked.connect(self._choose_photo)
        self.remove_button = SecondaryButton("Убрать")
        self.remove_button.clicked.connect(self._remove_photo)
        row.addWidget(self.photo_button)
        row.addWidget(self.remove_button)
        row.addWidget(change_profile)

        layout.addLayout(row)

        self.set_user(user)

    def set_user(self, user: dict | None):
        user = user or {}

        name = user.get("nick_name") or "Гость"
        email = user.get("email") or "Нет данных"

        self.profile_avatar.set_name(name)
        self.profile_avatar.set_photo(self.local.value("photo"))
        self.remove_button.setVisible(self.local.contains("photo"))
        self.profile_name.setText(name)
        self.profile_email.setText(email)

    def edit_profile(self):
        if self.auth_service is None:
            return

        dialog = ProfileDialog(self.auth_service.user or {}, self)

        if dialog.exec() != ProfileDialog.DialogCode.Accepted:
            return

        try:
            user = self.auth_service.update_profile(**dialog.values())
        except Exception as error:
            handle_api_error(error, self)
            return

        self.set_user(user)
        self.profile_changed.emit()

    def _choose_photo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите фото", "", "Изображения (*.jpg *.jpeg *.png *.webp)"
        )
        if not path:
            return
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        size = reader.size()
        if not size.isValid() or size.width() * size.height() > 25_000_000:
            ErrorDialog("Выберите изображение до 25 мегапикселей.", self).exec()
            return
        image = reader.read()
        if image.isNull():
            ErrorDialog("Не удалось открыть изображение.", self).exec()
            return
        side = min(image.width(), image.height())
        image = image.copy(
            (image.width() - side) // 2, (image.height() - side) // 2, side, side
        )
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        image.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(
            buffer, "PNG"
        )
        self.local.setValue("photo", buffer.data())
        self.profile_changed.emit()

    def _remove_photo(self):
        self.local.remove("photo")
        self.profile_changed.emit()

    def _build_appearance(self):
        layout = self._section("Рабочее пространство")
        form = QFormLayout()
        form.setHorizontalSpacing(32)
        form.setVerticalSpacing(10)
        self.theme_combo = Choice()
        self.theme_combo.addItem(make_icon("sun"), "Светлая", "light")
        self.theme_combo.addItem(make_icon("moon"), "Тёмная", "dark")
        self.theme_combo.activated.connect(
            lambda _: self.theme_selected.emit(self.theme_combo.currentData())
        )
        form.addRow("Тема", self.theme_combo)
        self.accent_combo = Choice()
        for key, (title, color, *_) in ACCENTS.items():
            self.accent_combo.addItem(make_icon("grid", color), title, key)
        self.accent_combo.setCurrentIndex(
            max(0, self.accent_combo.findData(self.local.value("accent", "iris")))
        )
        self.accent_combo.activated.connect(self._select_accent)
        form.addRow("Акцентный цвет", self.accent_combo)
        self.start_combo = Choice()
        for key, title, icon in NAV_ITEMS:
            if key != "settings":
                self.start_combo.addItem(make_icon(icon), title, key)
        self.start_combo.setCurrentIndex(
            max(0, self.start_combo.findData(self.local.value("start", "dashboard")))
        )
        self.start_combo.activated.connect(
            lambda _: self.local.setValue("start", self.start_combo.currentData())
        )
        form.addRow("При запуске открывать", self.start_combo)
        layout.addLayout(form)
        hint = QLabel("Фото, цвет и стартовая страница сохраняются на этом устройстве.")
        hint.setProperty("role", "muted")
        layout.addWidget(hint)

    def _select_accent(self, _):
        key = self.accent_combo.currentData()
        self.local.setValue("accent", key)
        self.accent_selected.emit(key)

    def set_theme(self, theme):
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(theme))

    def _build_notifications(self):
        layout = self._section("Уведомления")

        self.notifications_checkbox = QCheckBox("Включить уведомления")
        self.notifications_checkbox.setChecked(True)
        self.notifications_checkbox.toggled.connect(self.save_notifications)

        layout.addWidget(self.notifications_checkbox)

    def save_notifications(self, enabled: bool):
        if self.auth_service is None:
            return

        try:
            self.auth_service.update_settings(notification_enabled=enabled)
        except Exception as error:
            self.notifications_checkbox.blockSignals(True)
            self.notifications_checkbox.setChecked(not enabled)
            self.notifications_checkbox.blockSignals(False)
            handle_api_error(error, self)

    def refresh_settings(self):
        if self.auth_service is None:
            return

        try:
            settings = self.auth_service.get_settings()
        except Exception as error:
            handle_api_error(error, self)
            return

        self.notifications_checkbox.blockSignals(True)
        self.notifications_checkbox.setChecked(
            settings.get("notification_enabled", True)
        )
        self.notifications_checkbox.blockSignals(False)

    def _build_account(self):
        layout = self._section("Аккаунт")

        row = QHBoxLayout()
        row.setSpacing(8)

        change_password = SecondaryButton("Сменить пароль")
        change_password.setToolTip("После смены пароля потребуется войти заново")
        change_password.clicked.connect(self.change_password)

        logout = DangerButton("Выйти")
        logout.clicked.connect(self.logout_requested.emit)

        row.addWidget(change_password)
        row.addWidget(logout)
        row.addStretch()

        layout.addLayout(row)

    def change_password(self):
        if self.auth_service is None:
            return

        dialog = PasswordDialog(self)

        if dialog.exec() != PasswordDialog.DialogCode.Accepted:
            return

        current_password, new_password = dialog.values()

        if len(new_password) < 8:
            ErrorDialog(
                "Новый пароль должен содержать минимум 8 символов.",
                self,
            ).exec()
            return

        try:
            self.auth_service.change_password(
                current_password,
                new_password,
            )
        except Exception as error:
            handle_api_error(error, self)
            return

        self.logout_requested.emit()

    def _build_connection_status(self):
        layout = self._section("Состояние сервера")
        row = QHBoxLayout()
        self.health_status = QLabel("Проверка ещё не выполнялась")
        self.health_status.setProperty("role", "muted")
        self.health_button = SecondaryButton("Проверить API и базу")
        self.health_button.clicked.connect(self.check_connection)
        row.addWidget(self.health_status, 1)
        row.addWidget(self.health_button)
        layout.addLayout(row)

    def check_connection(self):
        if self.health_service is None:
            self.health_status.setText("Клиент API не настроен")
            return
        self.health_button.setEnabled(False)
        self.health_status.setText("Проверка…")
        run_async(
            self._check_health,
            self._show_health_status,
            self._show_health_error,
        )

    def _check_health(self) -> tuple[dict, dict]:
        return (
            self.health_service.status(),
            self.health_service.database_status(),
        )

    def _show_health_status(self, statuses: tuple[dict, dict]):
        api_status, db_status = statuses
        self.health_status.setText(
            f"API: {api_status.get('status', 'неизвестно')} · "
            f"База: {db_status.get('database', 'неизвестно')}"
        )
        self.health_button.setEnabled(True)

    def _show_health_error(self, error: Exception):
        self.health_status.setText(f"Ошибка проверки: {error}")
        self.health_button.setEnabled(True)
