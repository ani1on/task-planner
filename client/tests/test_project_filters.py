import calendar
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QPushButton

from client.api.client import ApiClient
from client.api.models import Project, Task
from client.ui.components.project_card import ProjectCard
from client.ui.components.task_card import TaskCard
from client.ui.pages.calendar_page import CalendarPage
from client.ui.pages.dashboard_page import DashboardPage
from client.ui.pages.notes_page import NotesPage
from client.ui.pages.projects_page import ProjectsPage
from client.ui.pages.tasks_page import TasksPage


def _api():
    return ApiClient("http://127.0.0.1:1")


def _projects():
    return [
        {
            "id": 1,
            "name": "Task Planner",
            "description": "Планировщик задач",
            "color": "blue",
            "status": "active",
            "done": 0,
            "total": 0,
            "members": [],
        },
        {
            "id": 2,
            "name": "Документация",
            "description": "Описание схемы данных",
            "color": "purple",
            "status": "active",
            "done": 0,
            "total": 0,
            "members": [],
        },
        {
            "id": 3,
            "name": "Инфраструктура",
            "description": "Настройка CI",
            "color": "teal",
            "status": "active",
            "done": 0,
            "total": 0,
            "members": [],
        },
    ]


def _tasks():
    tasks = [
        ("Собрать каркас интерфейса", 1, "in_progress", "high", ["ui"]),
        ("Продумать схему базы данных", 1, "done", "medium", ["backend"]),
        ("Подключить авторизацию", 1, "review", "critical", ["auth"]),
        ("Описать REST API задач", 2, "todo", "low", ["docs"]),
        ("Настроить CI для тестов", 3, "todo", "medium", ["ci"]),
    ]
    return [
        {
            "id": task_id,
            "title": title,
            "project_id": project_id,
            "project": next(
                project["name"]
                for project in _projects()
                if project["id"] == project_id
            ),
            "description": "",
            "status": status,
            "priority": priority,
            "due": "",
            "due_at": None,
            "tags": tags,
            "tag_colors": {},
            "done": status == "done",
            "has_subtasks": False,
        }
        for task_id, (title, project_id, status, priority, tags) in enumerate(
            tasks, start=1
        )
    ]


def test_tasks_page_filters_project_and_shows_all(qapp):
    page = TasksPage(api=_api())
    page._set_tasks(
        {
            "views": _tasks(),
            "models": {},
            "projects": _projects(),
        }
    )
    assert {task["id"] for task in page.all_tasks} == {1, 2, 3, 4, 5}

    page.project_combo.setCurrentIndex(page.project_combo.findData(2))
    assert {card.task["id"] for card in page._task_cards.values()} == {4}

    page.project_combo.setCurrentIndex(0)
    assert {card.task["id"] for card in page._task_cards.values()} == {1, 2, 3, 4, 5}


def test_dashboard_task_cards_cannot_be_edited(qapp):
    page = DashboardPage(api=_api())
    page.content_layout.addLayout(page._build_today(_tasks()[:3]))
    card = next(iter(page._task_cards.values()))

    assert card.more_button.isHidden()
    assert all(button.isHidden() for button in card.panel_buttons.values())

    card.activated.emit(card._task_id())
    card.toggle_editor()

    assert card.editor.isHidden()


def test_tasks_page_searches_and_filters_by_tag(qapp):
    page = TasksPage(api=_api())
    page._set_tasks(
        {
            "views": _tasks(),
            "models": {},
            "projects": _projects(),
        }
    )

    page.tag_combo.setCurrentIndex(page.tag_combo.findData("ui"))
    assert set(page._task_cards) == {1}

    page.tag_combo.setCurrentIndex(0)
    page.search_input.setText("REST")
    assert set(page._task_cards) == {4}


def test_projects_page_searches_by_name_and_description(qapp):
    page = ProjectsPage(api=_api())
    page._render({"views": _projects(), "models": {}})

    page.search_input.setText("схемы данных")
    assert set(page._project_cards) == {2}


def test_project_card_direct_status_selection(qapp):
    card = ProjectCard(
        {
            "id": 1,
            "name": "Проект",
            "status": "active",
        }
    )

    archived = card.status_combo.item(card.status_combo.findData("archived"))
    assert archived.text() == "В архиве"
    archived.click()
    assert card.status_combo.currentData() == "archived"
    assert not any(
        "прогресс" in b.text().casefold() for b in card.findChildren(QPushButton)
    )


def test_task_with_subtasks_cannot_be_completed(qapp):
    card = TaskCard(
        {
            "id": 1,
            "title": "Родительская задача",
            "status": "todo",
            "has_subtasks": True,
        }
    )

    assert not card.checkbox.isEnabled()
    done_index = card.editor.status.findData("done")
    assert not card.editor.status.model().item(done_index).isEnabled()


def test_tasks_page_excludes_subtasks_and_marks_their_parent(qapp):
    parent = Task(id=1, project_id=1, title="Родительская задача")
    child = Task(
        id=2,
        project_id=1,
        title="Подзадача",
        parent_task_id=1,
    )

    class FakeTaskService:
        def list(self):
            return [parent, child]

    class FakeProjectService:
        def list(self):
            return [Project(id=1, name="Проект")]

    page = TasksPage(api=_api())
    page.task_service = FakeTaskService()
    page.project_service = FakeProjectService()
    data = page._load()

    assert [task["id"] for task in data["views"]] == [1]
    assert data["views"][0]["has_subtasks"]


def test_notes_page_filters_project_and_shows_all(qapp):
    page = NotesPage(api=_api())
    project_data = _projects()
    page._set_data(
        {
            "notes": [
                {
                    "id": note_id,
                    "title": f"Заметка {note_id}",
                    "content": "Содержание",
                    "preview": "Содержание",
                    "project": "Документация" if note_id == 2 else "Task Planner",
                    "project_id": 2 if note_id == 2 else 1,
                    "task_id": None,
                    "task": None,
                    "updated": "",
                    "is_pinned": False,
                }
                for note_id in range(1, 5)
            ],
            "projects": project_data,
            "tasks": [],
        }
    )
    assert set(page._note_cards) == {1, 2, 3, 4}

    page.project_combo.setCurrentIndex(page.project_combo.findData(2))
    assert set(page._note_cards) == {2}

    page.project_combo.setCurrentIndex(0)
    assert set(page._note_cards) == {1, 2, 3, 4}


def test_calendar_filters_project_and_shows_all(qapp):
    page = CalendarPage(api=_api())
    page._set_data(
        {
            "events": [
                {
                    "id": event_id,
                    "kind": "event",
                    "day": event_id,
                    "month": page.month,
                    "year": page.year,
                    "title": f"Событие {event_id}",
                    "time": "",
                    "project_id": 2 if event_id == 1 else 1,
                }
                for event_id in range(1, 7)
            ],
            "event_models": {},
            "task_models": {},
            "projects": [
                Project(id=1, name="Task Planner"),
                Project(id=2, name="Документация"),
            ],
        }
    )

    def visible_events():
        days = calendar.monthrange(page.year, page.month)[1]
        return [
            event for day in range(1, days + 1) for event in page._month_events(day)
        ]

    assert len(visible_events()) == 6

    page.project_combo.setCurrentIndex(page.project_combo.findData(2))
    assert {event["project_id"] for event in visible_events()} == {2}

    page.project_combo.setCurrentIndex(0)
    assert len(visible_events()) == 6


def test_project_icon_roundtrip(qapp):
    from client.api.mapper import project_from_dict, project_view
    from client.ui.dialogs.project import ProjectDialog

    project = project_from_dict({"id": 42, "name": "New", "icon": "star"})
    dialog = ProjectDialog(project)
    assert dialog.payload()["icon"] == "star"
    card = ProjectCard(project_view(project))
    assert card.icon_combo.currentData() == "star"
    card.icon_combo.setCurrentIndex(card.icon_combo.findData("code"))
    changes = []
    card.save_requested.connect(lambda _id, fields: changes.append(fields))
    card.save()
    assert changes[0]["icon"] == "code"
    assert not card.color_dot.pixmap().isNull()


def test_local_preferences_and_photo(qapp, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QImage

    from client.ui.pages import settings_page

    prefs = tmp_path / "settings.ini"
    monkeypatch.setattr(
        settings_page,
        "QSettings",
        lambda *_: QSettings(str(prefs), QSettings.IniFormat),
    )
    photo = str(tmp_path / "photo.png")
    img = QImage(100, 80, QImage.Format_RGB32)
    img.fill(0x567890)
    assert img.save(photo)
    monkeypatch.setattr(
        "PySide6.QtWidgets.QFileDialog.getOpenFileName", lambda *_: (photo, "")
    )
    user = {"id": 123, "nick_name": "Anna"}
    page = settings_page.SettingsPage(user)
    page._choose_photo()
    page.accent_combo.item(page.accent_combo.findData("ocean")).click()
    page.start_combo.setCurrentIndex(2)
    page.start_combo.activated.emit(2)
    page.local.sync()
    restored = settings_page.SettingsPage(user)
    assert restored.accent_combo.currentData() == "ocean"
    assert restored.start_combo.currentData() == "kanban"
    assert not restored.profile_avatar.pixmap().isNull()
    assert not settings_page.SettingsPage({"id": 456}).local.contains("photo")
    restored._remove_photo()
    assert not restored.local.contains("photo")


def test_search_selection_and_no_matches(qapp):
    from client.ui.components.choice import SearchDialog

    dialog = SearchDialog("Проект", ["Наука", "Рабочие задачи", "Рабочий план"])
    dialog.search.setText("РАБ")
    assert dialog.results.currentRow() == 1
    dialog.move_cursor(1)
    assert dialog.results.currentRow() == 2
    dialog.search.setText("ничего")
    dialog.choose()
    assert not dialog.result()
    dialog.search.setText("план раб")
    dialog.choose()
    assert dialog.result() == dialog.DialogCode.Accepted
    assert dialog.results.currentRow() == 2


def test_task_shortcuts_and_priority(qapp):
    from PySide6.QtCore import QDate

    from client.ui.dialogs.task import TaskDialog

    dialog = TaskDialog([Project(1, "Тест")])
    dialog.priority_combo.item(2).click()
    assert dialog.priority_combo.currentData() == "high"
    dialog.quick_due(1)
    assert dialog.due_check.isChecked()
    assert dialog.due_edit.date() == QDate.currentDate().addDays(1)


def test_password_validation_and_retry(qapp):
    from client.api.errors import ApiError
    from client.ui.dialogs.password import PasswordDialog

    calls = []

    def save(old, new):
        calls.append((old, new))
        if old == "wrong":
            raise ApiError("error", 400, {"code": "invalid_current_password"})

    dialog = PasswordDialog(save=save)
    dialog.current_field.field.setText("wrong")
    dialog.new_field.field.setText("new-password")
    dialog.confirm_field.field.setText("mismatch")
    dialog.accept()
    assert not calls and dialog.confirm_field.error.text()
    dialog.confirm_field.field.setText("new-password")
    dialog.accept()
    assert not dialog.result() and dialog.current_field.error.text()
    dialog.current_field.field.setText("old-password")
    dialog.accept()
    assert dialog.result() and calls[-1] == ("old-password", "new-password")


def test_profile_validation_and_retry(qapp):
    from client.api.errors import ApiError
    from client.ui.dialogs.profile import ProfileDialog

    calls = []

    def save(nick_name):
        calls.append(nick_name)
        if nick_name == "taken":
            raise ApiError("duplicate", 409)

    dialog = ProfileDialog(save=save)
    dialog.accept()
    assert not calls
    dialog.nick_name_field.field.setText("taken")
    dialog.accept()
    assert not dialog.result() and dialog.nick_name_field.error.text()
    dialog.nick_name_field.field.setText("  Free  ")
    dialog.accept()
    assert dialog.result() and calls == ["taken", "Free"]


def test_project_archive_tab(qapp):
    projects = _projects()
    projects[0]["status"] = "archived"
    page = ProjectsPage(api=_api())
    page._render({"views": projects, "models": {}})
    assert set(page._project_cards) == {2, 3}
    page.archive_button.click()
    assert set(page._project_cards) == {1}
    page.active_button.click()
    assert set(page._project_cards) == {2, 3}
