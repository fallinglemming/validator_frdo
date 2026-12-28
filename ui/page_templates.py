import json
import re
from pathlib import Path
from typing import List, Any, Dict

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QTextEdit,
    QFileDialog, QMessageBox, QTabWidget, QWidget,
    QFormLayout, QLineEdit, QComboBox,
)
from PyQt6.QtCore import Qt

from core.template_updater import (
    apply_template, apply_reference,
    list_templates, list_references, list_backups, restore_backup,
    diff_templates, diff_references, BACKUPS_DIR,
)


class TemplatesDialog(QDialog):
    """
    Окно «Шаблоны и справочники»: просмотр, загрузка (JSON и Excel/CSV),
    diff, откат.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Шаблоны и справочники")
        self.resize(1100, 720)
        self._build_ui()
        self._refresh()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QVBoxLayout(self)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # --- Шаблоны ---
        tab_tpl = QWidget()
        tl = QVBoxLayout(tab_tpl)
        tl.addWidget(QLabel(
            "Шаблоны хранятся в data/templates/. "
            "Можно загрузить JSON-описание или официальный Excel/CSV-шаблон — "
            "во втором случае приложение само соберёт JSON по заголовкам. "
            "Перед заменой делается резервная копия."
        ))
        self.tbl_templates = QTableWidget()
        self.tbl_templates.setColumnCount(5)
        self.tbl_templates.setHorizontalHeaderLabels(
            ["Файл", "Код", "Название", "Версия", "Колонок"]
        )
        self.tbl_templates.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_templates.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tl.addWidget(self.tbl_templates, 1)

        row = QHBoxLayout()
        btn_load_tpl = QPushButton("Загрузить шаблон (JSON)…")
        btn_load_tpl.clicked.connect(self._load_template)
        row.addWidget(btn_load_tpl)

        btn_load_xlsx = QPushButton("Загрузить шаблон из Excel/CSV…")
        btn_load_xlsx.clicked.connect(self._load_template_from_excel)
        row.addWidget(btn_load_xlsx)

        btn_refresh = QPushButton("Обновить список")
        btn_refresh.clicked.connect(self._refresh)
        row.addWidget(btn_refresh)
        row.addStretch()
        tl.addLayout(row)

        tabs.addTab(tab_tpl, "Шаблоны")

        # --- Справочники ---
        tab_ref = QWidget()
        rl = QVBoxLayout(tab_ref)
        rl.addWidget(QLabel(
            "Справочники хранятся в data/references/. "
            "Загрузка нового справочника заменяет файл с тем же именем."
        ))
        self.tbl_refs = QTableWidget()
        self.tbl_refs.setColumnCount(3)
        self.tbl_refs.setHorizontalHeaderLabels(["Файл", "Имя", "Записей"])
        self.tbl_refs.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_refs.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        rl.addWidget(self.tbl_refs, 1)

        row2 = QHBoxLayout()
        btn_load_ref = QPushButton("Загрузить справочник (JSON)…")
        btn_load_ref.clicked.connect(self._load_reference)
        row2.addWidget(btn_load_ref)
        btn_refresh2 = QPushButton("Обновить список")
        btn_refresh2.clicked.connect(self._refresh)
        row2.addWidget(btn_refresh2)
        row2.addStretch()
        rl.addLayout(row2)

        tabs.addTab(tab_ref, "Справочники")

        # --- Бэкапы ---
        tab_bak = QWidget()
        bl = QVBoxLayout(tab_bak)
        bl.addWidget(QLabel(
            f"Резервные копии хранятся в {BACKUPS_DIR}. "
            "Можно откатить любую версию."
        ))
        self.tbl_backups = QTableWidget()
        self.tbl_backups.setColumnCount(3)
        self.tbl_backups.setHorizontalHeaderLabels(["Дата/время", "Файлы", "Путь"])
        self.tbl_backups.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_backups.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        bl.addWidget(self.tbl_backups, 1)

        row3 = QHBoxLayout()
        btn_restore = QPushButton("Откатить выбранное")
        btn_restore.clicked.connect(self._restore_selected)
        row3.addWidget(btn_restore)
        btn_refresh3 = QPushButton("Обновить список")
        btn_refresh3.clicked.connect(self._refresh)
        row3.addWidget(btn_refresh3)
        row3.addStretch()
        bl.addLayout(row3)

        tabs.addTab(tab_bak, "Резервные копии")

        # --- Закрыть ---
        bottom = QHBoxLayout()
        bottom.addStretch()
        btn_close = QPushButton("Закрыть")
        btn_close.clicked.connect(self.accept)
        bottom.addWidget(btn_close)
        root.addLayout(bottom)

    # ------------------------------------------------------------------ refresh
    def _refresh(self):
        # Шаблоны
        tpls = list_templates()
        self.tbl_templates.setRowCount(len(tpls))
        for i, t in enumerate(tpls):
            if "error" in t:
                vals = [t["file"], "—", f"ОШИБКА: {t['error']}", "—", "—"]
            else:
                vals = [t["file"], t["code"], t["name"], t["version"], str(t["columns"])]
            for j, v in enumerate(vals):
                self.tbl_templates.setItem(i, j, QTableWidgetItem(str(v)))
        self.tbl_templates.resizeColumnsToContents()

        # Справочники
        refs = list_references()
        self.tbl_refs.setRowCount(len(refs))
        for i, r in enumerate(refs):
            if "error" in r:
                vals = [r["file"], "—", f"ОШИБКА: {r['error']}"]
            else:
                vals = [r["file"], r["name"], str(r["count"])]
            for j, v in enumerate(vals):
                self.tbl_refs.setItem(i, j, QTableWidgetItem(str(v)))
        self.tbl_refs.resizeColumnsToContents()

        # Бэкапы
        baks = list_backups()
        self.tbl_backups.setRowCount(len(baks))
        for i, b in enumerate(baks):
            vals = [b["timestamp"], ", ".join(b["files"]), b["path"]]
            for j, v in enumerate(vals):
                self.tbl_backups.setItem(i, j, QTableWidgetItem(str(v)))
        self.tbl_backups.resizeColumnsToContents()

    # ------------------------------------------------------------------ load JSON template
    def _load_template(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите JSON шаблона", "", "JSON (*.json);;Все файлы (*)"
        )
        if not path:
            return

        try:
            new_data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось прочитать JSON:\n{e}")
            return

        if not isinstance(new_data, dict) or "columns" not in new_data:
            QMessageBox.warning(self, "Ошибка",
                                "Файл не похож на шаблон: нет поля 'columns'.")
            return

        target = Path("data/templates") / f"{new_data.get('code', 'unknown')}.json"
        old = None
        if target.exists():
            old = json.loads(target.read_text(encoding="utf-8"))
                
        registry_templates = []
        if old is None:
            try:
                from core.template_registry import TemplateRegistry
                registry_templates = TemplateRegistry().list_templates()
            except Exception:
                registry_templates = []
        diff_lines = diff_templates(old, new_data, registry_templates)

        if not self._confirm_diff(
            f"Шаблон {new_data.get('code')} ({new_data.get('name')})",
            diff_lines
        ):
            return

        try:
            target_path, _ = apply_template(new_data, Path(path))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось применить шаблон:\n{e}")
            return

        QMessageBox.information(
            self, "Шаблон обновлён",
            f"Файл: {target_path}\n\n"
            f"Резервная копия: {BACKUPS_DIR}\n\n"
            f"Перезапустите проверку пакета, чтобы использовать новый шаблон."
        )
        self._refresh()

    # ------------------------------------------------------------------ load Excel/CSV template
    def _load_template_from_excel(self):
        from core.xlsx_to_template import make_template, read_headers

        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите Excel/CSV шаблон",
            "", "Таблицы (*.xlsx *.xls *.csv);;Все файлы (*)"
        )
        if not path:
            return
        src = Path(path)

        try:
            headers = read_headers(src)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось прочитать заголовки:\n{e}")
            return

        if not headers:
            QMessageBox.warning(self, "Ошибка", "Первая строка файла пуста — заголовков нет.")
            return

        # Диалог: code, level, name, version + предпросмотр колонок
        dlg = _ExcelTemplateDialog(src, headers, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        code = dlg.code()
        level = dlg.level()
        name = dlg.name()
        version = dlg.version()

        if not code or not name or not version:
            QMessageBox.warning(self, "Ошибка", "Заполните код, название и версию шаблона.")
            return

        try:
            new_data = make_template(src, code, level, name, version)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось собрать шаблон:\n{e}")
            return

        target = Path("data/templates") / f"{code}.json"
        old = None
        if target.exists():
            old = json.loads(target.read_text(encoding="utf-8"))
        diff_lines = diff_templates(old, new_data)

        if not self._confirm_diff(
            f"Шаблон {code} ({name}), версия {version}\n"
            f"Из файла: {src.name}\n"
            f"Колонок: {len(new_data['columns'])}",
            diff_lines
        ):
            return

        try:
            target_path, _ = apply_template(new_data, src)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось применить шаблон:\n{e}")
            return

        QMessageBox.information(
            self, "Шаблон обновлён",
            f"Файл: {target_path}\n\n"
            f"Колонок: {len(new_data['columns'])}\n"
            f"Резервная копия: {BACKUPS_DIR}\n\n"
            f"Типы колонок проставлены эвристикой. Проверьте JSON и поправьте "
            f"required/enum при необходимости."
        )
        self._refresh()

    # ------------------------------------------------------------------ load reference
    def _load_reference(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите JSON справочника", "", "JSON (*.json);;Все файлы (*)"
        )
        if not path:
            return

        try:
            new_data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось прочитать JSON:\n{e}")
            return

        if not isinstance(new_data, list):
            QMessageBox.warning(self, "Ошибка",
                                "Справочник должен быть JSON-массивом.")
            return

        name = Path(path).stem
        target = Path("data/references") / f"{name}.json"
        old = None
        if target.exists():
            old = json.loads(target.read_text(encoding="utf-8"))
        diff_lines = diff_references(old, new_data)

        if not self._confirm_diff(f"Справочник {name}", diff_lines):
            return

        try:
            target_path, _ = apply_reference(name, new_data, Path(path))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось применить справочник:\n{e}")
            return

        QMessageBox.information(
            self, "Справочник обновлён",
            f"Файл: {target_path}\n\n"
            f"Резервная копия: {BACKUPS_DIR}"
        )
        self._refresh()

    # ------------------------------------------------------------------ restore
    def _restore_selected(self):
        row = self.tbl_backups.currentRow()
        if row < 0:
            QMessageBox.information(self, "Откат", "Выберите строку в таблице бэкапов.")
            return
        ts = self.tbl_backups.item(row, 0).text()
        files = self.tbl_backups.item(row, 1).text().split(", ")
        if len(files) != 1:
            QMessageBox.information(
                self, "Откат",
                "В этом бэкапе несколько файлов. Откат по одному файлу — "
                "выберите бэкап, где один файл, или откатывайте вручную из каталога."
            )
            return
        filename = files[0]
        if not self._confirm_diff(
            f"Откат {filename}",
            [f"Файл {filename} будет восстановлен из бэкапа {ts}."]
        ):
            return
        try:
            target = restore_backup(ts, filename)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось откатить:\n{e}")
            return
        QMessageBox.information(self, "Откат выполнен", f"Восстановлен файл: {target}")
        self._refresh()

    def _confirm_diff(self, title: str, diff_lines: List[str]) -> bool:
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Различия: {title}")
        dlg.resize(1000, 640)
        v = QVBoxLayout(dlg)

        lbl = QLabel(title)
        f = lbl.font()
        f.setBold(True)
        lbl.setFont(f)
        v.addWidget(lbl)

       
        txt = QTextEdit()
        txt.setReadOnly(True)
        from PyQt6.QtGui import QFont
        mono = QFont("Consolas", 9)
        txt.setFont(mono)

        html_parts = ["<pre style='font-family:Consolas,monospace;font-size:9pt;'>"]
        for line in diff_lines:
            esc = (line.replace("&", "&amp;")
                       .replace("<", "&lt;")
                       .replace(">", "&gt;"))
            if line.startswith("+ ") or line.startswith("  + "):
                html_parts.append(f"<span style='color:#0a7f0a;'>{esc}</span>")
            elif line.startswith("− ") or line.startswith("  − "):
                html_parts.append(f"<span style='color:#c0392b;'>{esc}</span>")
            elif line.startswith("  ~ ") or line.startswith("~ "):
                html_parts.append(f"<span style='color:#b9770e;'>{esc}</span>")
            elif line.startswith("НОВЫЙ ШАБЛОН") or "Сравнение с похожим" in line:
                html_parts.append(f"<span style='color:#1f618d;font-weight:bold;'>{esc}</span>")
            elif line.startswith("Добавлены") or line.startswith("Удалены") or line.startswith("Изменены"):
                html_parts.append(f"<span style='font-weight:bold;'>{esc}</span>")
            else:
                html_parts.append(esc)
        html_parts.append("</pre>")
        txt.setHtml("<br>".join(html_parts))
        v.addWidget(txt, 1)

        h = QHBoxLayout()
        h.addWidget(QLabel(f"Строк в отчёте: {len(diff_lines)}"))
        h.addStretch()
        btn_ok = QPushButton("Применить")
        btn_ok.clicked.connect(dlg.accept)
        btn_cancel = QPushButton("Отмена")
        btn_cancel.clicked.connect(dlg.reject)
        h.addWidget(btn_ok)
        h.addWidget(btn_cancel)
        v.addLayout(h)

        return dlg.exec() == QDialog.DialogCode.Accepted



class _ExcelTemplateDialog(QDialog):
    """
    Диалог ввода метаданных шаблона (code, level, name, version)
    с предпросмотром колонок из Excel/CSV.
    """

    def __init__(self, src: Path, headers: List[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Метаданные шаблона — {src.name}")
        self.resize(900, 600)
        self._headers = headers
        self._build_ui(src)

    def _build_ui(self, src: Path):
        root = QVBoxLayout(self)

        form = QFormLayout()
        self.ed_code = QLineEdit()
        self.ed_code.setPlaceholderText("например, VO_2027")
        self.ed_code.setText(self._suggest_code(src.stem))
        form.addRow("Код шаблона:", self.ed_code)

        self.cmb_level = QComboBox()
        self.cmb_level.addItems(["ВО", "СПО", "ДПО", "ПО"])
        self.cmb_level.setCurrentText(self._suggest_level(src.stem))
        form.addRow("Уровень:", self.cmb_level)

        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("например, Высшее образование (ФИС ФРДО, 2027)")
        self.ed_name.setText(src.stem.replace("_", " "))
        form.addRow("Название:", self.ed_name)

        self.ed_version = QLineEdit()
        self.ed_version.setPlaceholderText("например, 2027.1")
        self.ed_version.setText("2027.1")
        form.addRow("Версия:", self.ed_version)

        root.addLayout(form)

        root.addWidget(QLabel("Предпросмотр колонок (типы проставлены эвристикой):"))

        from core.xlsx_to_template import describe
        txt = QTextEdit()
        txt.setReadOnly(True)
        txt.setPlainText(describe(self._headers))
        root.addWidget(txt, 1)

        h = QHBoxLayout()
        h.addStretch()
        btn_ok = QPushButton("Собрать шаблон")
        btn_ok.clicked.connect(self.accept)
        btn_cancel = QPushButton("Отмена")
        btn_cancel.clicked.connect(self.reject)
        h.addWidget(btn_ok)
        h.addWidget(btn_cancel)
        root.addLayout(h)

    @staticmethod
    def _suggest_code(stem: str) -> str:
        s = stem.upper().replace(" ", "_").replace("-", "_")
        m = re.search(r"(ВО|СПО|ДПО|ПО)", s)
        if m:
            return f"{m.group(1)}_2027"
        return "TEMPLATE_2027"

    @staticmethod
    def _suggest_level(stem: str) -> str:
        s = stem.upper()
        for lvl in ("СПО", "ДПО", "ПО", "ВО"):
            if lvl in s:
                return lvl
        return "ВО"

    def code(self) -> str:
        return self.ed_code.text().strip()

    def level(self) -> str:
        return self.cmb_level.currentText()

    def name(self) -> str:
        return self.ed_name.text().strip()

    def version(self) -> str:
        return self.ed_version.text().strip()