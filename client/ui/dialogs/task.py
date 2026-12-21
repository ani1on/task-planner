from datetime import datetime

from PySide6.QtCore import QDate, QDateTime, QTime
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QDateTimeEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from client.api.models import Member, Project, Task
from client.core.constants import (
    PRIORITY_LABELS,
    STATUS_LABELS,
    TASK_PRIORITIES,
    TASK_STATUSES,
)
from client.ui.components import (
    FormField,
    PrimaryButton,
    SecondaryButton,
    TextInput,
)
from client.ui.components.choice import Choice
from client.ui.components.dates import DateField

from .base import BaseDialog


def to_iso(value: QDateTime) -> str:
    """Преобразует выбранную дату в ISO-строку."""
    moment = value.toPython()

    if moment.tzinfo is None:
        moment = moment.astimezone()

    return moment.isoformat()


def to_widget_datetime(moment: datetime | None) -> QDateTime:
    if moment is None:
        return QDateTime.currentDateTime()

    return QDateTime(moment)


class TaskDialog(BaseDialog):
    """Создание и редактирование задачи."""

    def __init__(
        self,
        projects: list[Project] | tuple[Project, ...],
        members_map: dict[int, list[Member]] | None = None,
        task: Task | None = None,
        project_id: int | None = None,
        due_at: datetime | None = None,
        require_due_date: bool = False,
        parent=None,
    ):
        super().__init__(parent)

        self.task = task
        self.projects = list(projects)
        self.members_map = members_map or {}
        self.require_due_date = require_due_date

        self.setWindowTitle("Новая задача" if task is None else "Редактирование задачи")
        self.setMinimumWidth(808)

        self.layout.setContentsMargins(24, 22, 24, 20)
        self.layout.setSpacing(10)

        self._build_fields()
        self._fill(task, project_id, due_at)

    # ------------------------------------------------------------------
    # Построение формы
    # ------------------------------------------------------------------

    def _build_fields(self):
        self.title_field = FormField(
            "Название",
            TextInput("Например: Подготовить отчёт"),
        )

        self.project_combo = Choice(search="Проект")
        self.project_combo.currentIndexChanged.connect(self._on_project_changed)
        self.project_field = FormField("Проект", self.project_combo)

        self.assignee_combo = Choice(search="Исполнитель")
        self.assignee_field = FormField("Исполнитель", self.assignee_combo)

        self.status_combo = Choice()
        for status in TASK_STATUSES:
            self.status_combo.addItem(STATUS_LABELS[status], status)

        self.priority_combo = Choice()
        for priority in TASK_PRIORITIES:
            self.priority_combo.addItem(PRIORITY_LABELS[priority], priority)

        self.priority_combo.setCurrentIndex(self.priority_combo.findData("medium"))
        self.status_field = FormField("Статус", self.status_combo)
        self.priority_field = FormField("Приоритет", self.priority_combo)

        (
            self.start_field,
            self.start_check,
            self.start_edit,
        ) = self._make_optional_datetime_field("Начало")
        (
            self.due_field,
            self.due_check,
            self.due_edit,
        ) = self._make_optional_datetime_field("Дедлайн")
        self.start_edit.dateTimeChanged.connect(
            lambda *_: self._clear_date_validation_errors()
        )
        self.due_edit.dateTimeChanged.connect(
            lambda *_: self._clear_date_validation_errors()
        )
        self.start_check.toggled.connect(
            lambda *_: self._clear_date_validation_errors()
        )
        self.due_check.toggled.connect(lambda *_: self._clear_date_validation_errors())

        self.description_edit = QPlainTextEdit()
        self.description_edit.setPlaceholderText(
            "Детали, критерии готовности, ссылки",
        )
        self.description_edit.setMinimumHeight(108)

        self.description_field = FormField("Описание", self.description_edit)

        heading = QLabel(self.windowTitle())
        heading.setObjectName("FormTitle")
        self.layout.addWidget(heading)
        columns = QHBoxLayout()
        columns.setSpacing(24)
        main = QVBoxLayout()
        main.setSpacing(14)
        main.addWidget(self.title_field)
        main.addLayout(self._row(self.project_field, self.assignee_field))
        main.addWidget(self.status_field)
        main.addWidget(self.priority_field)
        main.addWidget(self.description_field, 1)
        schedule = QFrame()
        schedule.setObjectName("Schedule")
        dates_panel = QVBoxLayout(schedule)
        dates_panel.setContentsMargins(16, 16, 16, 16)
        dates_panel.setSpacing(14)
        dates_panel.addWidget(self.start_field)
        dates_panel.addWidget(self.due_field)
        dates = QGridLayout()
        columns.addLayout(main, 3)
        columns.addWidget(schedule, 2)
        self.layout.addLayout(columns)
        QShortcut(QKeySequence("Ctrl+Return"), self).activated.connect(self.accept)
        for caption, days in [("Сегодня", 0), ("Завтра", 1), ("Через неделю", 7)]:
            shortcut = SecondaryButton(caption)
            shortcut.setAutoDefault(False)
            shortcut.clicked.connect(lambda _, offset=days: self.quick_due(offset))
            dates.addWidget(shortcut, dates.count() // 2, dates.count() % 2)
        if not self.require_due_date:
            clear = SecondaryButton("Без срока")
            clear.setAutoDefault(False)
            clear.clicked.connect(lambda: self.due_check.setChecked(False))
            dates.addWidget(clear, 1, 1)
        dates_panel.addLayout(dates)
        hint = QLabel(
            "Выберите дату в календаре или введите её с клавиатуры. Быстрые сроки ставятся на 23:59."
        )
        hint.setWordWrap(True)
        hint.setProperty("role", "muted")
        dates_panel.addWidget(hint)
        dates_panel.addStretch()
        self.layout.addSpacing(8)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)

        cancel = SecondaryButton("Отмена")
        cancel.clicked.connect(self.reject)

        save = PrimaryButton("Создать" if self.task is None else "Сохранить")
        save.setDefault(True)
        save.clicked.connect(self.accept)

        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)

        self.layout.addLayout(buttons)

        self.title_field.field.setFocus()

    def quick_due(self, days):
        self.due_check.setChecked(True)
        self.due_edit.setDateTime(
            QDateTime(QDate.currentDate().addDays(days), QTime(23, 59))
        )

    @staticmethod
    def _row(*fields: FormField) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(14)

        for field in fields:
            row.addWidget(field, 1)

        return row

    @classmethod
    def _make_optional_datetime_field(
        cls,
        label: str,
    ) -> tuple[FormField, QCheckBox, QDateTimeEdit]:
        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        check = QCheckBox()
        check.setToolTip("Снять дату")
        check.setAccessibleName(label)
        edit = cls._make_datetime_edit()
        pick = SecondaryButton("Выбрать дату", "calendar")
        pick.setAutoDefault(False)

        def select_date():
            if edit.open_calendar():
                check.setChecked(True)
                edit.setFocus()

        pick.clicked.connect(select_date)
        check.toggled.connect(edit.setEnabled)
        check.toggled.connect(edit.setVisible)
        check.toggled.connect(check.setVisible)
        check.toggled.connect(pick.setHidden)
        edit.hide()
        check.hide()
        row.addWidget(pick, 1)
        row.addWidget(edit, 1)
        row.addWidget(check)

        field = FormField(label, container)

        return field, check, edit

    @staticmethod
    def _make_datetime_edit() -> QDateTimeEdit:
        edit = DateField()
        edit.setDateTime(QDateTime.currentDateTime())
        edit.setMinimumWidth(140)

        return edit

    @staticmethod
    def _clear_date_error(field: FormField, edit: QDateTimeEdit):
        field.clear_error()
        edit.setProperty("invalid", "false")
        edit.style().unpolish(edit)
        edit.style().polish(edit)

    def _clear_date_validation_errors(self):
        self._clear_date_error(self.start_field, self.start_edit)
        self._clear_date_error(self.due_field, self.due_edit)

    # ------------------------------------------------------------------
    # Заполнение значениями
    # ------------------------------------------------------------------

    def _fill(
        self,
        task: Task | None,
        project_id: int | None,
        due_at: datetime | None,
    ):
        if not self.projects:
            self.project_combo.addItem("Сначала создайте проект", None)
            self.project_combo.setEnabled(False)
        else:
            for project in self.projects:
                self.project_combo.addItem(project.name, project.id)

        start_at = task.start_at if task is not None else None
        initial_due_at = task.due_at if task is not None else due_at
        self._set_datetime(self.start_check, self.start_edit, start_at)
        self._set_datetime(self.due_check, self.due_edit, initial_due_at)

        if task is None:
            self._select_data(self.project_combo, project_id)
            self._rebuild_assignees()
            return

        self.project_combo.setEnabled(False)
        self.project_combo.setToolTip("Проект задачи нельзя изменить")

        self._select_data(self.project_combo, task.project_id)

        self.title_field.field.setText(task.title or "")
        self.description_edit.setPlainText(task.description or "")
        self._select_data(self.status_combo, task.status)
        self._select_data(self.priority_combo, task.priority)

        self._rebuild_assignees()
        self._select_data(self.assignee_combo, task.assignee_id)

    @staticmethod
    def _set_datetime(
        check: QCheckBox,
        edit: QDateTimeEdit,
        value: datetime | None,
    ):
        check.setChecked(value is not None)
        edit.setDateTime(to_widget_datetime(value))
        edit.setEnabled(value is not None)

    def _on_project_changed(self, _index: int):
        self._rebuild_assignees()

    def _rebuild_assignees(self):
        self.assignee_combo.blockSignals(True)
        self.assignee_combo.clear()
        self.assignee_combo.addItem("Не назначен", None)

        project_id = self.project_combo.currentData()

        for member in self.members_map.get(project_id, []):
            self.assignee_combo.addItem(member.nick_name, member.user_id)

        self.assignee_combo.blockSignals(False)

    @staticmethod
    def _select_data(combo: Choice, value):
        index = combo.findData(value)

        if index >= 0:
            combo.setCurrentIndex(index)

    # ------------------------------------------------------------------
    # Результат
    # ------------------------------------------------------------------

    def accept(self):
        if not self.title_field.value().strip():
            self.title_field.set_error("Введите название задачи")
            return

        if self.task is None and self.project_combo.currentData() is None:
            self.project_field.set_error("Сначала создайте проект")
            return

        if self.require_due_date and not self.due_check.isChecked():
            self.due_field.set_error("Для задачи календаря укажите дедлайн")
            return

        start = self.start_edit.dateTime()
        due = self.due_edit.dateTime()

        if self.start_check.isChecked() and self.due_check.isChecked() and due < start:
            self._set_date_invalid(self.due_edit)
            self.due_field.set_error("Дедлайн раньше даты начала")
            return

        super().accept()

    @staticmethod
    def _set_date_invalid(edit: QDateTimeEdit):
        edit.setProperty("invalid", "true")
        edit.style().unpolish(edit)
        edit.style().polish(edit)

    def payload(self) -> dict:
        data = {
            "title": self.title_field.value().strip(),
            "description": self.description_edit.toPlainText().strip() or None,
            "status": self.status_combo.currentData(),
            "priority": self.priority_combo.currentData(),
            "assignee_id": self.assignee_combo.currentData(),
            "start_at": (
                to_iso(self.start_edit.dateTime())
                if self.start_check.isChecked()
                else None
            ),
            "due_at": (
                to_iso(self.due_edit.dateTime()) if self.due_check.isChecked() else None
            ),
        }

        if self.task is None:
            data["project_id"] = self.project_combo.currentData()

        return data
