"""
Преобразование Excel/CSV-файла шаблона ФИС ФРДО в JSON-описание.
Используется первая строка (заголовки) и, опционально, лист «Проверки»
для автоматического заполнения enum/ref.
"""
import csv
import io
import re
from pathlib import Path
from typing import Dict, Any, List, Optional

import pandas as pd


# ---------------------------------------------------------------------------
# Эвристики: по названию колонки определить тип
# ---------------------------------------------------------------------------

def _guess_column_spec(name: str) -> Dict[str, Any]:
    h = name.strip()
    hl = h.lower().replace("ё", "е")
    spec: Dict[str, Any] = {"name": h, "required": True, "type": "string"}

    # Даты
    if "дата" in hl:
        spec["type"] = "date"
    # Годы
    elif re.search(r"\bгод\b", hl) or "год поступления" in hl or "год окончания" in hl:
        spec["type"] = "year"
    # СНИЛС
    elif "снилс" in hl:
        spec["type"] = "snils"
        spec["required"] = False
    # Пол
    elif "пол " in hl or hl.endswith("пол") or "пол получателя" in hl:
        spec["type"] = "enum"
        spec["values"] = ["Муж", "Жен"]
    # Гражданство
    elif "гражданств" in hl:
        spec["type"] = "ref"
        spec["ref"] = "citizenship"
    # Форма обучения
    elif "форма обучения" in hl:
        spec["type"] = "ref"
        spec["ref"] = "study_form"
    # Источник финансирования
    elif "финансирован" in hl:
        spec["type"] = "ref"
        spec["ref"] = "funding_source"
    # Уровень образования
    elif "уровень образования" in hl:
        spec["type"] = "ref"
        spec["ref"] = "education_level"
    # Статус документа
    elif "статус документа" in hl:
        spec["type"] = "enum"
        spec["values"] = ["Оригинал", "Дубликат"]
    # Подтверждение утраты/обмена/уничтожения
    elif "подтверждение" in hl:
        spec["type"] = "enum"
        spec["values"] = ["Да", "Нет"]
        spec["required"] = False
    # Наличие договора о целевом обучении
    elif "наличие договора" in hl:
        spec["type"] = "enum"
        spec["values"] = ["Да", "Нет"]
    # Срок обучения
    elif "срок обучения" in hl:
        spec["type"] = "int"
    # Код специальности / профессии
    elif "код специальности" in hl or "код профессии" in hl or "шифр научной" in hl:
        spec["type"] = "string"
        spec["max_len"] = 20
    # Наименование документа / вид документа
    elif "наименование документа" in hl or "вид документа" in hl:
        spec["type"] = "string"
        spec["max_len"] = 200
    else:
        spec["max_len"] = 500

    # Необязательные — эвристика
    if "оригинала" in hl or "второй" in hl or "третьей" in hl:
        spec["required"] = False
    if "отчество" in hl:
        spec["required"] = False
    if "серия" in hl:
        spec["required"] = False
    if "номер документа для изменения" in hl:
        spec["required"] = False
    if "снилс" in hl:
        spec["required"] = False
    if "подтверждение" in hl:
        spec["required"] = False
    if "субъект федерации" in hl:
        spec["required"] = False
    if "огрн" in hl or "кпп" in hl:
        spec["max_len"] = 13 if "огрн" in hl else 9
        spec["required"] = False

    return spec


# ---------------------------------------------------------------------------
# Чтение заголовков
# ---------------------------------------------------------------------------

def _read_headers_xlsx(path: Path, sheet_name: str | int = 0) -> List[str]:
    df = pd.read_excel(path, dtype=str, keep_default_na=False, header=0, nrows=1, sheet_name=sheet_name)
    return [str(h).strip() for h in df.columns]


def _read_headers_csv(path: Path) -> List[str]:
    raw = path.read_bytes()
    enc = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    try:
        text = raw.decode(enc)
    except UnicodeDecodeError:
        text = raw.decode("cp1251", errors="replace")
    delim = ";" if text.count(";") > text.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    first = next(reader, [])
    return [h.strip() for h in first]


def read_headers(path: Path) -> List[str]:
    ext = path.suffix.lower()
    if ext == ".csv":
        return _read_headers_csv(path)
    if ext in (".xlsx", ".xls"):
        return _read_headers_xlsx(path)
    raise ValueError(f"Неподдерживаемый формат: {ext}. Ожидается .xlsx, .xls или .csv.")


# ---------------------------------------------------------------------------
# Сборка JSON-шаблона
# ---------------------------------------------------------------------------

def make_template(
    path: Path,
    code: str,
    level: str,
    name: str,
    version: str,
) -> Dict[str, Any]:
    """
    Собрать JSON-шаблон из Excel/CSV.
    code, level, name, version — задаёт пользователь в диалоге.
    """
    headers = read_headers(path)
    if not headers:
        raise ValueError("Не удалось прочитать заголовки: первая строка пуста.")

    columns = [_guess_column_spec(h) for h in headers]
    return {
        "code": code,
        "level": level,
        "name": name,
        "version": version,
        "columns": columns,
    }


def describe(headers: List[str]) -> str:
    """Человекочитаемое описание того, что будет создано."""
    lines = [f"Колонок: {len(headers)}", ""]
    for i, h in enumerate(headers, 1):
        spec = _guess_column_spec(h)
        extra = ""
        if spec["type"] == "ref":
            extra = f" (ref: {spec['ref']})"
        elif spec["type"] == "enum":
            extra = f" (enum: {len(spec.get('values', []))} значений)"
        lines.append(f"{i:>3}. [{spec['type']}{extra}] {h}")
    return "\n".join(lines)