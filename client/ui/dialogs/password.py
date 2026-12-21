from PySide6.QtWidgets import QHBoxLayout, QLabel

from client.ui.components import (
    FormField,
    PasswordInput,
    PrimaryButton,
    SecondaryButton,
)
from client.ui.error_handler import error_message

from .base import BaseDialog


class PasswordDialog(BaseDialog):
    """Диалог смены пароля."""

    def __init__(self, parent=None, *, save=None):
        super().__init__(parent)

        self.save = save
        self.setWindowTitle("Смена пароля")
        self.setMinimumWidth(440)
        self.layout.setContentsMargins(26, 24, 26, 24)
        self.layout.setSpacing(14)
        title = QLabel("Смена пароля")
        title.setObjectName("FormTitle")
        self.layout.addWidget(title)

        self.current_field = FormField(
            "Текущий пароль",
            PasswordInput("Текущий пароль"),
        )
        self.new_field = FormField(
            "Новый пароль",
            PasswordInput("Минимум 8 символов"),
            hint="От 8 до 128 символов",
        )

        self.layout.addWidget(self.current_field)
        self.layout.addWidget(self.new_field)
        self.confirm_field = FormField(
            "Повторите новый пароль", PasswordInput("Ещё раз")
        )
        self.layout.addWidget(self.confirm_field)
        self.new_field.field.textChanged.connect(self.confirm_field.clear_error)
        hint = QLabel("После смены пароля войдите заново на всех устройствах.")
        hint.setWordWrap(True)
        hint.setProperty("role", "muted")
        self.layout.addWidget(hint)

        buttons = QHBoxLayout()

        cancel = SecondaryButton("Отмена")
        cancel.clicked.connect(self.reject)

        save = PrimaryButton("Сменить пароль")
        save.setDefault(True)
        save.clicked.connect(self.accept)

        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)

        self.layout.addLayout(buttons)

        self.current_field.field.setFocus()

    def accept(self):
        current, new = self.values()
        if not current:
            self.current_field.set_error("Введите текущий пароль")
            return
        if not 8 <= len(new) <= 128:
            self.new_field.set_error("Введите от 8 до 128 символов")
            return
        if new == current:
            self.new_field.set_error("Новый пароль должен отличаться от текущего")
            return
        if new != self.confirm_field.value():
            self.confirm_field.set_error("Пароли не совпадают")
            return
        if self.save:
            try:
                self.save(current, new)
            except Exception as error:
                details = getattr(error, "details", None)
                if (
                    isinstance(details, dict)
                    and details.get("code") == "invalid_current_password"
                ):
                    self.current_field.set_error("Неверный текущий пароль")
                else:
                    self.current_field.set_error(error_message(error))
                return
        super().accept()

    def values(self) -> tuple[str, str]:
        return (
            self.current_field.value(),
            self.new_field.value(),
        )
