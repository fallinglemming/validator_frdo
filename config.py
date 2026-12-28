from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TEMPLATES_DIR = DATA_DIR / "templates"
REFERENCES_DIR = DATA_DIR / "references"
REPORTS_DIR = BASE_DIR / "reports"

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

for d in (DATA_DIR, TEMPLATES_DIR, REFERENCES_DIR, REPORTS_DIR):
    d.mkdir(parents=True, exist_ok=True)