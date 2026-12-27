"""
Загрузка справочников из JSON-файлов (без БД).
"""
import json
from pathlib import Path
from typing import Dict, Set
from config import REFERENCES_DIR


def load_references() -> Dict[str, Set[str]]:
    """
    Возвращает словарь: имя справочника -> множество допустимых значений
    (и коды, и наименования).
    """
    result: Dict[str, Set[str]] = {}

    for path in Path(REFERENCES_DIR).glob("*.json"):
        key = path.stem  # citizenship, education_level, ...
        data = json.loads(path.read_text(encoding="utf-8"))
        values: Set[str] = set()
        for item in data:
            if isinstance(item, dict):
                for v in item.values():
                    if v is not None:
                        values.add(str(v).strip())
            else:
                values.add(str(item).strip())
        result[key] = values

    return result