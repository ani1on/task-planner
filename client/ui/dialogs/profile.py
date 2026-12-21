from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QVBoxLayout

from client.ui.components import (
    Avatar,
    FormField,
    PrimaryButton,
    SecondaryButton,
    TextInput,
)
from client.ui.error_handler import error_message

from .base import BaseDialog
from .error import ErrorDialog


def choose_photo(parent):
    path, _ = QFileDialog.getOpenFileName(
        parent, "Выберите фото", "", "Изображения (*.jpg *.jpeg *.png *.webp)"
    )
    if not path:
        return
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 25_000_000:
        ErrorDialog("Выберите изображение до 25 мегапикселей.", parent).exec()
        return
    image = reader.read()
    if image.isNull():
        ErrorDialog("Не удалось открыть изображение.", parent).exec()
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
    return buffer.data()


class ProfileDialog(BaseDialog):
    def __init__(self, user=None, parent=None, *, photo=None, save=None):
        super().__init__(parent)
        self.photo = photo
        self.save = save
        user = user or {}
        self.setWindowTitle("Профиль")
        self.setMinimumWidth(440)
        self.layout.setContentsMargins(26, 24, 26, 24)
        self.layout.setSpacing(16)
        heading = QLabel("Редактирование профиля")
        heading.setObjectName("FormTitle")
        self.layout.addWidget(heading)
        row = QHBoxLayout()
        self.avatar = Avatar("", size=64)
        row.addWidget(self.avatar)
        buttons = QVBoxLayout()
        pick = SecondaryButton("Выбрать фото")
        pick.clicked.connect(self.pick_photo)
        self.remove = SecondaryButton("Убрать фото")
        self.remove.clicked.connect(lambda: self.set_photo(None))
        buttons.addWidget(pick)
        buttons.addWidget(self.remove)
        row.addLayout(buttons)
        row.addStretch()
        self.layout.addLayout(row)
        hint = QLabel("Фото сохраняется только на этом устройстве.")
        hint.setProperty("role", "muted")
        self.layout.addWidget(hint)
        self.nick_name_field = FormField("Имя в проектах", TextInput("Ваш никнейм"))
        field = self.nick_name_field.field
        field.setMaxLength(255)
        field.setText(user.get("nick_name", ""))
        field.textChanged.connect(self.preview)
        self.layout.addWidget(self.nick_name_field)
        email = TextInput("")
        email.setReadOnly(True)
        email.setText(user.get("email", ""))
        self.layout.addWidget(FormField("Почта для входа", email))
        actions = QHBoxLayout()
        cancel = SecondaryButton("Отмена")
        cancel.clicked.connect(self.reject)
        submit = PrimaryButton("Сохранить")
        submit.setDefault(True)
        submit.clicked.connect(self.accept)
        actions.addStretch()
        actions.addWidget(cancel)
        actions.addWidget(submit)
        self.layout.addLayout(actions)
        self.preview()
        field.setFocus()

    def pick_photo(self):
        photo = choose_photo(self)
        if photo:
            self.set_photo(photo)

    def set_photo(self, photo):
        self.photo = photo
        self.preview()

    def preview(self):
        self.avatar.set_name(self.nick_name_field.value())
        self.avatar.set_photo(self.photo)
        self.remove.setVisible(bool(self.photo))

    def values(self):
        return {"nick_name": self.nick_name_field.value().strip()}

    def accept(self):
        if len(self.values()["nick_name"]) < 2:
            self.nick_name_field.set_error("Введите хотя бы два символа")
            return
        if self.save:
            try:
                self.save(**self.values())
            except Exception as error:
                message = (
                    "Это имя уже занято"
                    if getattr(error, "status_code", None) == 409
                    else error_message(error)
                )
                self.nick_name_field.set_error(message)
                return
        super().accept()
