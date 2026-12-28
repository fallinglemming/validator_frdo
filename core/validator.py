"""
Конвейер проверок L0–L5.
"""
from pathlib import Path
from typing import Dict, Any, List, Tuple

from core.file_reader import read_package
from core.template_registry import TemplateRegistry
from core.references import load_references
from core.checks import (
    check_l0_file, check_l1_structure, check_l2_cells,
    check_l3_references, check_l4_row_logic, check_l5_package_logic,
    SEVERITY_ERROR,
)


class ValidationResult:
    def __init__(self, status: str, template_code, template_version,
                 issues: List[Dict[str, Any]]):
        self.status = status
        self.template_code = template_code
        self.template_version = template_version
        self.issues = issues

    @property
    def errors(self):
        return [i for i in self.issues if i["severity"] == SEVERITY_ERROR]

    @property
    def warnings(self):
        return [i for i in self.issues if i["severity"] == "warning"]

    @property
    def info(self):
        return [i for i in self.issues if i["severity"] == "info"]


def _trim_trailing_empty_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Убрать пустые строки в конце таблицы (хвост Excel)."""
    end = len(rows)
    while end > 0 and not any(str(v).strip() for v in rows[end - 1].values()):
        end -= 1
    return rows[:end]


def validate_package(file_path: Path, forced_template_code: str | None = None
                     ) -> Tuple[ValidationResult, List[Dict[str, Any]], Dict[str, Any]]:
    registry = TemplateRegistry()
    read_res = read_package(file_path)
    meta = read_res.meta
    meta["headers"] = read_res.headers

    rows = _trim_trailing_empty_rows(read_res.rows)
    meta["row_count"] = len(rows)
    meta["trimmed_rows"] = len(read_res.rows) - len(rows)
    meta["file_name"] = file_path.name

    issues: List[Dict[str, Any]] = []

    # L0
    issues.extend(check_l0_file(file_path.name, meta))
    if any(i["level"] == "L0" and i["severity"] == SEVERITY_ERROR for i in issues):
        return ValidationResult("ERROR", None, None, issues), rows, meta

    # Определение шаблона
    if forced_template_code:
        template = registry.get(forced_template_code)
    else:
        template = registry.find_by_headers(read_res.headers)

    if template is None:
        issues.append({
            "level": "L1", "code": "S01", "severity": SEVERITY_ERROR,
            "message": "Шаблон не опознан. Укажите шаблон вручную.",
            "row_number": None, "column_name": None, "raw_value": None,
        })
        return ValidationResult("ERROR", None, None, issues), rows, meta

    meta["template_code"] = template["code"]
    meta["template_name"] = template["name"]
    meta["template_version"] = template["version"]

    # L1
    issues.extend(check_l1_structure(read_res.headers, template))
    if any(i["level"] == "L1" and i["code"] == "S02" for i in issues):
        return (ValidationResult(_calc_status(issues), template["code"],
                                 template["version"], issues),
                rows, meta)

    # L2 —
    issues.extend(check_l2_cells(rows, template))

    # L3
    refs = load_references()
    issues.extend(check_l3_references(rows, template, refs))

    # L4
    issues.extend(check_l4_row_logic(rows))

    # L5
    issues.extend(check_l5_package_logic(rows))

    return (ValidationResult(_calc_status(issues), template["code"],
                             template["version"], issues),
            rows, meta)


def _calc_status(issues: List[Dict[str, Any]]) -> str:
    if any(i["severity"] == SEVERITY_ERROR for i in issues):
        return "ERROR"
    if any(i["severity"] == "warning" for i in issues):
        return "WARN"
    return "OK"