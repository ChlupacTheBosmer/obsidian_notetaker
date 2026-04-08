"""Qt stylesheet helpers and shared style constants (Catppuccin Mocha palette)."""


def _btn(bg: str, hover: str, fs: int = 12) -> str:
    """Generate a QPushButton stylesheet with the given background and hover colours."""
    return f"""
        QPushButton {{
            background-color: {bg}; color: white;
            border: none; border-radius: 5px;
            padding: 7px 16px; font-size: {fs}px; font-weight: bold;
        }}
        QPushButton:hover {{ background-color: {hover}; }}
        QPushButton:disabled {{ background-color: #45475a; color: #6c7086; }}
    """


TEXTEDIT = """
    QTextEdit {
        background-color: #313244; color: #cdd6f4;
        border: none; border-radius: 5px;
        padding: 8px;
        font-family: "Menlo", "Courier New", monospace; font-size: 12px;
    }
"""

COMBO = """
    QComboBox {
        background-color: #313244; color: #cdd6f4;
        border: 1px solid #585b70; border-radius: 4px;
        padding: 5px 10px; font-size: 11px; min-width: 180px;
    }
    QComboBox::drop-down { border: none; width: 20px; }
    QComboBox QAbstractItemView {
        background-color: #313244; color: #cdd6f4;
        selection-background-color: #585b70;
        border: 1px solid #585b70;
    }
"""
