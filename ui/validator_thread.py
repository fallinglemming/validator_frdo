from pathlib import Path
from PyQt6.QtCore import QThread, pyqtSignal

from core.validator import validate_package


class ValidatorThread(QThread):
    """
    Фоновая проверка пакета. UI не блокируется.
    Сигналы:
      progress(int, str)  — процент и текст стадии
      finished_ok(dict)   — результат: {result, rows, meta}
      failed(str)         — текст ошибки
    """
    progress = pyqtSignal(int, str)
    finished_ok = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, file_path: Path, forced_template: str | None):
        super().__init__()
        self.file_path = file_path
        self.forced_template = forced_template
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            self.progress.emit(5, "Чтение файла...")
            if self._cancelled:
                return

            self.progress.emit(25, "Проверка L0–L1 (файл и структура)...")
            if self._cancelled:
                return

            self.progress.emit(55, "Проверка L2–L3 (ячейки и справочники)...")
            # validate_package — синхронная функция; эмитим прогресс до и после
            result, rows, meta = validate_package(
                self.file_path, forced_template_code=self.forced_template
            )
            if self._cancelled:
                return

            self.progress.emit(90, "Проверка L4–L5 (логика строк и пакета)...")
            self.progress.emit(100, "Готово")

            self.finished_ok.emit({
                "result": result,
                "rows": rows,
                "meta": meta,
            })
        except Exception as e:
            self.failed.emit(str(e))