import sys
from pathlib import Path


if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    RESOURCES_DIR = Path(sys._MEIPASS)
else:
    RESOURCES_DIR = Path(__file__).resolve().parent


if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = RESOURCES_DIR / "data"
TEMPLATES_DIR = DATA_DIR / "templates"
REFERENCES_DIR = DATA_DIR / "references"

REPORTS_DIR = BASE_DIR / "reports"
BACKUPS_DIR = BASE_DIR / "data" / "backups"

MAX_FILE_SIZE_MB = 10
OGRN_MIFI = "1037739366477"

BRANCHES = {
    "772401001": "НИЯУ МИФИ (головной вуз, Москва)",
    "402501001": "Обнинский филиал (ИАТЭ)",
    "614302001": "Волгодонский филиал (ВИТИ)",
    "614343002": "Волгодонский филиал (ВИТИ, СПО)",
    "502401001": "Истринский филиал (ИФ)",
    "525443001": "Саровский физико-технический институт (СарФТИ)",
    "702443001": "Северский технологический институт (СТИ)",
}

VALID_EXTENSIONS = {".xls", ".xlsx", ".csv"}

for d in (REPORTS_DIR, BACKUPS_DIR):
    d.mkdir(parents=True, exist_ok=True)