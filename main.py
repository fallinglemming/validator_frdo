"""
Точка входа настольного приложения-валидатора ФИС ФРДО.
Запуск: python main.py
"""
import sys
from PyQt6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("FIS FRDO Validator")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()