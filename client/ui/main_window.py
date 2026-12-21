from PySide6.QtCore import QDate, QLocale, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from client.api.client import ApiClient
from client.core.realtime import RealtimeClient
from client.services.auth import AuthService
from client.services.notifications import NotificationService
from client.themes import ThemeManager
from client.ui.components import Header, Sidebar
from client.ui.components.choice import SearchDialog
from client.ui.components.sidebar import NAV_ITEMS
from client.ui.dialogs.notifications import NotificationsPanel
from client.ui.error_handler import error_message, handle_api_error
from client.ui.pages import (
    ActivityPage,
    CalendarPage,
    DashboardPage,
    KanbanPage,
    NotesPage,
    ProjectsPage,
    SettingsPage,
    TasksPage,
)


class MainWindow(QWidget):
    """Основной экран приложения: навигация, шапка и стек страниц."""

    def __init__(
        self,
        api: ApiClient,
        auth_service: AuthService,
        theme_manager: ThemeManager,
        on_logout=None,
        parent=None,
    ):
        super().__init__(parent)

        self.api = api
        self.auth_service = auth_service
        self.theme_manager = theme_manager
        self.on_logout = on_logout
        self.realtime = None
        self._reconnecting = False

        self.setObjectName("MainWindow")

        self._build_ui()

    def _build_ui(self):
        user = self.auth_service.user

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.navigate.connect(self.navigate_to)
        self.sidebar.theme_toggled.connect(self.toggle_theme)
        self.sidebar.set_theme(self.theme_manager.current_theme)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        self.header = Header(user)
        self.header.jump.clicked.connect(self.quick_jump)
        QShortcut(QKeySequence("Ctrl+K"), self).activated.connect(self.quick_jump)
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self.new_task)
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(self.focus_search)
        self.header.notifications_requested.connect(self.open_notifications)
        self.header.profile_requested.connect(lambda: self.navigate_to("settings"))
        self.header.logout_requested.connect(self.logout)

        self.stack = QStackedWidget()
        self.notifications_panel = NotificationsPanel(self.api, self)
        self.notifications_panel.changed.connect(self.refresh_notifications)

        user_id = (self.auth_service.user or {}).get("id")
        self.pages = {
            "dashboard": DashboardPage(api=self.api, user_id=user_id),
            "tasks": TasksPage(api=self.api, user_id=user_id),
            "kanban": KanbanPage(api=self.api, user_id=user_id),
            "projects": ProjectsPage(api=self.api, user_id=user_id),
            "calendar": CalendarPage(api=self.api),
            "activity": ActivityPage(api=self.api),
            "notes": NotesPage(api=self.api),
            "settings": SettingsPage(user, self.auth_service),
        }

        settings = self.pages["settings"]
        settings.theme_selected.connect(self.set_theme)
        settings.accent_selected.connect(self.set_accent)
        settings.profile_changed.connect(self.refresh_user)
        self.set_accent(settings.accent_combo.currentData())
        settings.set_theme(self.theme_manager.current_theme)
        self.reload_timer = QTimer(self)
        self.reload_timer.setSingleShot(True)
        self.reload_timer.timeout.connect(self._reload_active)
        settings.logout_requested.connect(self.logout)

        for page in self.pages.values():
            self.stack.addWidget(page)

        right.addWidget(self.header)
        right.addWidget(self.sidebar)
        self.notifications_panel.hide()
        right.addWidget(self.stack, 1)

        root.addLayout(right, 1)

        self.navigate_to(settings.start_combo.currentData())

    # ==================================================================
    # Уведомления
    # ==================================================================

    def new_task(self):
        if self.stack.currentWidget() is not self.pages["tasks"]:
            self.navigate_to("tasks")
        self.pages["tasks"].open_task_dialog(
            project_id=self.pages["tasks"].project_combo.currentData()
        )

    def focus_search(self):
        field = getattr(self.stack.currentWidget(), "search_input", None)
        if field is None:
            self.quick_jump()
        else:
            field.setFocus()
            field.selectAll()

    def quick_jump(self):
        labels = [title for _, title, _ in NAV_ITEMS] + [
            "Создать задачу    Ctrl+N",
            "Создать проект",
            "Уведомления",
        ]
        dialog = SearchDialog("Разделы и действия", labels, parent=self)
        if dialog.exec():
            index = dialog.results.currentRow()
            if index < len(NAV_ITEMS):
                self.navigate_to(NAV_ITEMS[index][0])
            elif index == len(NAV_ITEMS):
                self.new_task()
            elif index == len(NAV_ITEMS) + 1:
                self.navigate_to("projects")
                self.pages["projects"].open_project_dialog()
            else:
                self.open_notifications()
        dialog.deleteLater()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if (
            hasattr(self, "notifications_panel")
            and self.notifications_panel.isVisible()
        ):
            self.notifications_panel.place()

    def open_notifications(self):
        self.notifications_panel.setVisible(self.notifications_panel.isHidden())
        if self.notifications_panel.isVisible():
            self.notifications_panel.reload()

    # ==================================================================
    # Вспомогательные методы
    # ==================================================================

    def refresh_notifications(self):
        try:
            count = NotificationService(self.api).unread_count()
        except Exception as error:
            self.header.unread_badge.setToolTip(
                f"Не удалось загрузить уведомления: {error_message(error)}"
            )
            return

        self.header.set_unread_count(count)
        self.header.unread_badge.setToolTip("")
        if self.notifications_panel.isVisible():
            self.notifications_panel.reload()

    def on_realtime_event(self, event: dict):
        event_type = event.get("type") or event.get("event") or event.get("action")
        if event_type in ("NOTIFICATION_CREATED", "PROJECT_UPDATED", "PROJECT_DELETED"):
            self.refresh_notifications()
        if event_type and event_type.isupper():
            self.reload_timer.start(350)

    def _reload_active(self):
        page = self.stack.currentWidget()
        if page is self.pages["projects"] and any(
            not card.details.isHidden() for card in page._project_cards.values()
        ):
            return
        if page is self.pages["tasks"] and any(
            not card.editor.isHidden()
            or any(not panel.isHidden() for panel in card.panel_containers.values())
            for card in page._task_cards.values()
        ):
            return
        if page is self.pages["kanban"] and page.pending:
            self.reload_timer.start(350)
            return
        if page is not self.pages["settings"]:
            page.reload()

    def _connection_changed(self, connected):
        self.header.connection.setText(
            "●  В сети" if connected else "○  Переподключение…"
        )
        self.header.connection.setStyleSheet("color: #159979;" if connected else "")
        if connected and self._reconnecting:
            self.refresh_notifications()
            self.reload_timer.start(350)
        self._reconnecting = not connected

    def navigate_to(self, key: str):
        self.notifications_panel.hide()
        page = self.pages.get(key)
        if page is None:
            return

        self.stack.setCurrentWidget(page)
        date = QLocale(QLocale.Russian).toString(QDate.currentDate(), "dddd, d MMMM")
        self.header.location.setText(date.capitalize())
        self.sidebar.set_active(key)

        if key == "settings":
            page.refresh_settings()
        else:
            page.reload()

    def refresh_user(self):
        user = self.auth_service.user

        self.header.set_user(user)
        settings = self.pages["settings"]
        settings.set_user(user)
        self.header.avatar.set_photo(settings.local.value("photo"))

        user_id = (user or {}).get("id")

        for key in ("dashboard", "tasks", "kanban", "projects"):
            page = self.pages.get(key)
            if page is not None and hasattr(page, "user_id"):
                page.user_id = user_id

        self.refresh_notifications()

        if self.auth_service.access_token and self.realtime is None:
            self.realtime = RealtimeClient(self.auth_service, self)
            self.realtime.status_changed.connect(self._connection_changed)
            self.realtime.event_received.connect(self.on_realtime_event)
            self.realtime.connect()

    def set_accent(self, key):
        self.theme_manager.accent = key
        self.theme_manager.set_theme(self.theme_manager.current_theme)

    def toggle_theme(self):
        self.set_theme(
            "light" if self.theme_manager.current_theme == "dark" else "dark"
        )

    def set_theme(self, theme):
        try:
            self.auth_service.update_settings(theme=theme)
        except Exception as error:
            self.pages["settings"].set_theme(self.theme_manager.current_theme)
            handle_api_error(error, self)
            return
        self.theme_manager.set_theme(theme)
        self.sidebar.set_theme(theme)
        self.pages["settings"].set_theme(theme)

    def logout(self):
        self.reload_timer.stop()
        if self.realtime:
            self.realtime.close()
        try:
            self.auth_service.logout()
        except Exception:
            self.auth_service.clear_auth()

        if self.on_logout:
            self.on_logout()
