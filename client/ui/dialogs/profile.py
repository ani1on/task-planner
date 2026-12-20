from PySide6.QtWidgets import QHBoxLayout

from client.ui.components import (
    FormField,
    PrimaryButton,
    SecondaryButton,
    TextInput,
)

from .base import BaseDialog


class ProfileDialog(BaseDialog):
    """Диалог редактирования никнейма."""

    def __init__(
        self,
        user: dict | None = None,
        parent=None,
    ):
        super().__init__(parent)

        self.setWindowTitle("Редактирование профиля")

        user = user or {}

        self.nick_name_field = FormField(
            "Никнейм",
            TextInput("Ваш никнейм"),
        )
        self.nick_name_field.field.setText(user.get("nick_name") or "")

        self.layout.addWidget(self.nick_name_field)

        buttons = QHBoxLayout()

        cancel = SecondaryButton("Отмена")
        cancel.clicked.connect(self.reject)

        save = PrimaryButton("Сохранить")
        save.clicked.connect(self.accept)

        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)

        self.layout.addLayout(buttons)

        self.nick_name_field.field.setFocus()

    def values(self) -> dict:
        return {"nick_name": self.nick_name_field.value().strip()}
