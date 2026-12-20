from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from .project_icon import IconTile

ACCENTS = {
    "primary": "#6255d9",
    "success": "#139978",
    "warning": "#d48b28",
    "danger": "#db5066",
    "purple": "#7c3aed",
}


class StatCard(QFrame):
    """Карточка со сводным показателем."""

    def __init__(
        self,
        label: str,
        value: str,
        accent: str = "primary",
        parent=None,
    ):
        super().__init__(parent)

        self.setProperty("component", "card")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        icon = {"primary": "list", "success": "star", "warning": "clock", "danger": "flag"}
        bar = IconTile(icon.get(accent, "grid"), ACCENTS.get(accent, ACCENTS["primary"]))

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        value_label = QLabel(value)
        value_label.setProperty("role", "stat-value")

        caption_label = QLabel(label)
        caption_label.setProperty("role", "muted")

        text_layout.addWidget(value_label)
        text_layout.addWidget(caption_label)

        layout.addWidget(bar)
        layout.addLayout(text_layout)
        layout.addStretch()
