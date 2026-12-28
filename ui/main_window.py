from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QFileDialog, QComboBox, QMessageBox, QGroupBox,
    QProgressBar, QLineEdit, QFrame, QSizePolicy,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from config import VALID_EXTENSIONS, REPORTS_DIR
from core.validator import validate_package
from core.template_registry import TemplateRegistry
from core.protocol import export_report_json, export_report_html
from ui.widgets import IssuesTable
from ui.validator_thread import ValidatorThread


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Валидатор пакетов ФИС ФРДО")
        self.resize(1280, 820)

        self.current_file: Path | None = None
        self.last_result = None
        self.last_meta = None
        self.last_issues = None
        self.worker: ValidatorThread | None = None

        self._build_ui()
        self._load_templates()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)

        # Заголовок
        title = QLabel("Валидатор пакетов ФИС ФРДО")
        f = QFont()
        f.setPointSize(16)
        f.setBold(True)
        title.setFont(f)
        root.addWidget(title)

        subtitle = QLabel(
            "Проверка пакетов сведений о документах об образовании по правилам L0–L6"
        )
        subtitle.setStyleSheet("color: #666;")
        root.addWidget(subtitle)

        # ---------- Пакет ----------
        file_box = QGroupBox("Пакет")
        fl = QHBoxLayout(file_box)
        self.file_label = QLabel("Файл не выбран")
        self.file_label.setStyleSheet("color: #888;")
        self.file_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        fl.addWidget(self.file_label, 1)
        self.btn_open = QPushButton("Выбрать файл...")
        self.btn_open.clicked.connect(self._choose_file)
        fl.addWidget(self.btn_open)
        root.addWidget(file_box)

        # ---------- Шаблон + запуск ----------
        tpl_box = QGroupBox("Шаблон")
        tl = QHBoxLayout(tpl_box)
        tl.addWidget(QLabel("Шаблон:"))
        self.cmb_template = QComboBox()
        self.cmb_template.setMinimumWidth(420)
        tl.addWidget(self.cmb_template, 1)
        self.btn_run = QPushButton("Запустить проверку")
        self.btn_run.setEnabled(False)
        self.btn_run.clicked.connect(self._run_validation)
        tl.addWidget(self.btn_run)
        self.btn_cancel = QPushButton("Отмена")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_validation)
        tl.addWidget(self.btn_cancel)
        root.addWidget(tpl_box)

        # ---------- Прогресс ----------
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        self.progress_label = QLabel("")
        self.progress_label.setStyleSheet("color: #666;")
        self.progress_label.setVisible(False)
        root.addWidget(self.progress_label)

        # ---------- Сводка ----------
        self.summary_frame = QFrame()
        self.summary_frame.setStyleSheet(
            "QFrame { background: #f4f4f4; border-radius: 4px; padding: 8px; }"
        )
        sl = QHBoxLayout(self.summary_frame)
        sl.setContentsMargins(10, 8, 10, 8)

        self.lbl_status = QLabel("Статус: —")
        self.lbl_errors = QLabel("Ошибок: 0")
        self.lbl_warnings = QLabel("Предупреждений: 0")
        self.lbl_info = QLabel("Информации: 0")
        self.lbl_rows = QLabel("Строк: 0")
        self.lbl_template = QLabel("Шаблон: —")

        for w in (self.lbl_status, self.lbl_errors, self.lbl_warnings,
                  self.lbl_info, self.lbl_rows, self.lbl_template):
            sl.addWidget(w)
        sl.addStretch()
        root.addWidget(self.summary_frame)

        # ---------- Фильтры ----------
        filters = QHBoxLayout()
        filters.addWidget(QLabel("Показать:"))
        self.cmb_severity = QComboBox()
        self.cmb_severity.addItems(["Все", "Только ошибки", "Ошибки и предупреждения"])
        self.cmb_severity.currentIndexChanged.connect(self._apply_filters)
        filters.addWidget(self.cmb_severity)

        filters.addWidget(QLabel("Уровень:"))
        self.cmb_level = QComboBox()
        self.cmb_level.addItems(["Все", "L0", "L1", "L2", "L3", "L4", "L5", "L6"])
        self.cmb_level.currentIndexChanged.connect(self._apply_filters)
        filters.addWidget(self.cmb_level)

        filters.addWidget(QLabel("Поиск:"))
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("по сообщению / колонке / значению")
        self.ed_search.textChanged.connect(self._apply_filters)
        filters.addWidget(self.ed_search, 1)

        root.addLayout(filters)

        # ---------- Таблица ----------
        self.table = IssuesTable()
        root.addWidget(self.table, 1)

        # ---------- Нижняя панель ----------
        bottom = QHBoxLayout()
        self.btn_export_json = QPushButton("Экспорт JSON")
        self.btn_export_json.setEnabled(False)
        self.btn_export_json.clicked.connect(lambda: self._export("json"))
        bottom.addWidget(self.btn_export_json)

        self.btn_export_html = QPushButton("Экспорт HTML")
        self.btn_export_html.setEnabled(False)
        self.btn_export_html.clicked.connect(lambda: self._export("html"))
        bottom.addWidget(self.btn_export_html)

        self.btn_templates = QPushButton("Шаблоны и справочники…")
        self.btn_templates.clicked.connect(self._open_templates_dialog)
        bottom.addWidget(self.btn_templates)

        bottom.addStretch()

        self.lbl_reports_dir = QLabel(f"Протоколы: {REPORTS_DIR}")
        self.lbl_reports_dir.setStyleSheet("color: #888;")
        bottom.addWidget(self.lbl_reports_dir)

        root.addLayout(bottom)

    def _load_templates(self):
        self._reload_templates()

    # ------------------------------------------------------------------ actions
    def _choose_file(self):
        exts = " ".join(f"*{e}" for e in VALID_EXTENSIONS)
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите пакет", "", f"Пакеты ({exts});;Все файлы (*)"
        )
        if path:
            self.current_file = Path(path)
            self.file_label.setText(str(self.current_file))
            self.file_label.setStyleSheet("color: #000;")
            self.btn_run.setEnabled(True)

    def _run_validation(self):
        if not self.current_file or self.worker is not None:
            return

        forced = self.cmb_template.currentData()

        # UI в режим ожидания
        self.btn_run.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.progress_label.setVisible(True)
        self.progress_label.setText("Подготовка...")
        self._set_summary_loading()

        self.worker = ValidatorThread(self.current_file, forced)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self._on_worker_done)
        self.worker.start()

    def _cancel_validation(self):
        if self.worker is not None:
            self.worker.cancel()
            self.progress_label.setText("Отмена...")

    # ------------------------------------------------------------------ callbacks
    def _on_progress(self, percent: int, text: str):
        self.progress.setValue(percent)
        self.progress_label.setText(text)

    def _on_finished(self, payload: dict):
        result = payload["result"]
        meta = payload["meta"]

        self.last_result = result
        self.last_meta = meta
        self.last_issues = result.issues

        self.table.load_issues(result.issues)
        self._apply_filters()
        self._set_summary(result, meta)

        self.btn_export_json.setEnabled(True)
        self.btn_export_html.setEnabled(True)

        if any(i["code"] == "S01" for i in result.issues):
            QMessageBox.information(
                self, "Шаблон не опознан",
                "Автоматически определить шаблон не удалось.\n\n"
                "Выберите шаблон вручную в выпадающем списке «Шаблон:» "
                "и нажмите «Запустить проверку» снова."
            )

    def _on_failed(self, message: str):
        QMessageBox.critical(self, "Ошибка", f"Не удалось выполнить проверку:\n{message}")

    def _on_worker_done(self):
        self.worker = None
        self.btn_run.setEnabled(self.current_file is not None)
        self.btn_cancel.setEnabled(False)
        self.progress.setVisible(False)
        self.progress_label.setVisible(False)

    # ------------------------------------------------------------------ helpers
    def _set_summary_loading(self):
        self.lbl_status.setText("Статус: ⏳ проверка...")
        self.lbl_errors.setText("Ошибок: —")
        self.lbl_warnings.setText("Предупреждений: —")
        self.lbl_info.setText("Информации: —")
        self.lbl_rows.setText("Строк: —")
        self.lbl_template.setText("Шаблон: —")
        self.table.setRowCount(0)

    def _set_summary(self, result, meta):
        status_ru = {
            "OK": "✅ OK",
            "WARN": "⚠️ WARN",
            "ERROR": "❌ ERROR",
        }.get(result.status, result.status)

        self.lbl_status.setText(f"Статус: {status_ru}")
        self.lbl_errors.setText(f"Ошибок: {len(result.errors)}")
        self.lbl_warnings.setText(f"Предупреждений: {len(result.warnings)}")
        self.lbl_info.setText(f"Информации: {len(result.info)}")
        self.lbl_rows.setText(f"Строк: {meta.get('row_count', 0)}")
        if meta.get("template_code"):
            self.lbl_template.setText(
                f"Шаблон: {meta.get('template_name')} "
                f"({meta.get('template_code')}, v{meta.get('template_version')})"
            )
        else:
            self.lbl_template.setText("Шаблон: не опознан")

    def _apply_filters(self):
        if not self.last_issues:
            return

        sev_mode = self.cmb_severity.currentText()
        level_mode = self.cmb_level.currentText()
        query = self.ed_search.text().strip().lower()

        filtered = []
        for i in self.last_issues:
            sev = i.get("severity", "")
            if sev_mode == "Только ошибки" and sev != "error":
                continue
            if sev_mode == "Ошибки и предупреждения" and sev not in ("error", "warning"):
                continue
            if level_mode != "Все" and i.get("level", "") != level_mode:
                continue
            if query:
                hay = " ".join([
                    str(i.get("message", "")),
                    str(i.get("column_name", "")),
                    str(i.get("raw_value", "")),
                    str(i.get("code", "")),
                ]).lower()
                if query not in hay:
                    continue
            filtered.append(i)

        self.table.apply_filter(filtered)

    def _export(self, fmt: str):
        if not self.last_result:
            return
        if fmt == "json":
            path = export_report_json(
                self.current_file.name, self.last_meta, self.last_issues
            )
        else:
            path = export_report_html(
                self.current_file.name, self.last_meta, self.last_issues
            )
        QMessageBox.information(
            self, "Протокол сохранён",
            f"Файл протокола сохранён:\n{path}\n\nКаталог: {REPORTS_DIR}"
        )

    def _open_templates_dialog(self):
        from ui.page_templates import TemplatesDialog
        dlg = TemplatesDialog(self)
        dlg.exec()
        self._reload_templates()

    def _reload_templates(self):
        """Перечитать QComboBox шаблонов после обновления."""
        current = self.cmb_template.currentData()
        self.cmb_template.clear()
        registry = TemplateRegistry()
        self.cmb_template.addItem("Определить автоматически", None)
        for t in registry.list_templates():
            self.cmb_template.addItem(
                f"{t['name']} — {t['code']} ({t['version']})", t["code"]
            )
        idx = self.cmb_template.findData(current)
        if idx >= 0:
            self.cmb_template.setCurrentIndex(idx)