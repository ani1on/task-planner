from pathlib import Path

from PySide6.QtWidgets import QApplication

ACCENTS = {
    "iris": ("Ирис", "#6252d6", "#5141bf", "#edeaff", "#b8aeff", "#30294f"),
    "ocean": ("Океан", "#1667cd", "#1256aa", "#e4f0ff", "#89bbff", "#203758"),
    "pine": ("Хвоя", "#087b6e", "#056357", "#def5ef", "#64e1c4", "#143f39"),
    "berry": ("Ягода", "#b63768", "#962752", "#fce6f0", "#ff96c1", "#50253f"),
}


class ThemeManager:
    def __init__(self, app: QApplication):
        self.app = app

        self.current_theme = "light"
        self.accent = "iris"

        self.themes_path = Path(__file__).parent

    def set_theme(self, theme: str):
        if theme not in ("light", "dark"):
            raise ValueError(f"Unknown theme: {theme}")

        path = self.themes_path / f"{theme}.qss"

        with open(
            path,
            "r",
            encoding="utf-8",
        ) as file:
            stylesheet = file.read()

        _, base, hover, tint, bright, dark_tint = ACCENTS[self.accent]
        palette = (
            {"#2563eb": base, "#1d4ed8": hover, "#e8efff": tint}
            if theme == "light"
            else {
                "#3b82f6": base,
                "#2563eb": hover,
                "#60a5fa": bright,
                "#1e2a44": dark_tint,
            }
        )
        for old, new in palette.items():
            stylesheet = stylesheet.replace(old, new)
        self.app.setStyleSheet(stylesheet)

        self.current_theme = theme

    def toggle(self):
        if self.current_theme == "light":
            self.set_theme("dark")
        else:
            self.set_theme("light")
