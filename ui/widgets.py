from PyQt6.QtWidgets import (
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QVBoxLayout, QLabel, QTextEdit, QPushButton, QHBoxLayout,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from typing import List, Dict, Any


class IssuesTable(QTableWidget):
    """Таблица находок с цветовой подсветкой и сортировкой."""

    HEADERS = ["Уровень", "Код", "Важность", "Строка", "Колонка", "Значение", "Сообщение"]

    SEVERITY_RU = {
        "error": "Ошибка",
        "warning": "Предупреждение",
        "info": "Информация",
    }
    LEVEL_RU = {
        "L0": "L0 Файл",
        "L1": "L1 Структура",
        "L2": "L2 Ячейки",
        "L3": "L3 Справочники",
        "L4": "L4 Строка",
        "L5": "L5 Пакет",
        "L6": "L6 Архив",
    }

    def __init__(self):
        super().__init__()
        self.setColumnCount(len(self.HEADERS))
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.horizontalHeader().setStretchLastSection(True)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        self._issues: List[Dict[str, Any]] = []
        self.cellDoubleClicked.connect(self._on_double_click)

    def load_issues(self, issues: List[Dict[str, Any]]):
        self._issues = list(issues)
        self._render(self._issues)

    def apply_filter(self, issues: List[Dict[str, Any]]):
        self._render(issues)

    def _render(self, issues: List[Dict[str, Any]]):
        self.setSortingEnabled(False)
        self.setRowCount(0)
        for row_idx, i in enumerate(issues):
            self.insertRow(row_idx)
            values = [
                self.LEVEL_RU.get(i.get("level", ""), i.get("level", "")),
                i.get("code", ""),
                self.SEVERITY_RU.get(i.get("severity", ""), i.get("severity", "")),
                str(i.get("row_number") or ""),
                i.get("column_name") or "",
                (i.get("raw_value") or "")[:120],
                i.get("message", ""),
            ]
            for col_idx, v in enumerate(values):
                item = QTableWidgetItem(str(v))
                item.setData(Qt.ItemDataRole.UserRole, row_idx)
                sev = i.get("severity")
                if sev == "error":
                    item.setBackground(QColor("#fde8e8"))
                elif sev == "warning":
                    item.setBackground(QColor("#fff7e0"))
                elif sev == "info":
                    item.setBackground(QColor("#eef6ff"))
                self.setItem(row_idx, col_idx, item)
        self.setSortingEnabled(True)
        self.resizeColumnsToContents()

    def _on_double_click(self, row: int, _col: int):
        item = self.item(row, 0)
        if item is None:
            return
        orig_idx = item.data(Qt.ItemDataRole.UserRole)
        if orig_idx is None or orig_idx >= len(self._issues):
            return
        IssueDialog(self._issues[orig_idx], self).exec()


class IssueDialog(QDialog):
    """Карточка одной находки: все поля, полный текст сообщения."""

    def __init__(self, issue: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Находка {issue.get('code', '')}")
        self.resize(700, 420)

        layout = QVBoxLayout(self)

        def add_row(label, value):
            h = QHBoxLayout()
            lbl = QLabel(f"<b>{label}:</b>")
            lbl.setMinimumWidth(160)
            val = QLabel(str(value) if value not in (None, "") else "—")
            val.setWordWrap(True)
            h.addWidget(lbl)
            h.addWidget(val, 1)
            layout.addLayout(h)

        add_row("Уровень", issue.get("level"))
        add_row("Код правила", issue.get("code"))
        add_row("Важность", issue.get("severity"))
        add_row("Строка", issue.get("row_number"))
        add_row("Колонка", issue.get("column_name"))

        layout.addWidget(QLabel("<b>Исходное значение:</b>"))
        raw_edit = QTextEdit()
        raw_edit.setReadOnly(True)
        raw_edit.setPlainText(issue.get("raw_value") or "")
        raw_edit.setMaximumHeight(90)
        layout.addWidget(raw_edit)

        layout.addWidget(QLabel("<b>Сообщение:</b>"))
        msg_edit = QTextEdit()
        msg_edit.setReadOnly(True)
        msg_edit.setPlainText(issue.get("message") or "")
        layout.addWidget(msg_edit)

        btn = QPushButton("Закрыть")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)