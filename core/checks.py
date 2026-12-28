import re
from datetime import datetime, date
from typing import List, Dict, Any, Optional

from config import MAX_FILE_SIZE_MB, OGRN_MIFI, BRANCHES

SEVERITY_ERROR = "error"
SEVERITY_WARN = "warning"
SEVERITY_INFO = "info"

_DATE_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")
_SNILS_RE = re.compile(r"^\d{3}-\d{3}-\d{3}[ -]\d{2}$")


def _parse_date_any(value: str):
    if not value:
        return None
    value = str(value).strip()
    if _DATE_RE.match(value):
        try:
            return datetime.strptime(value, "%d.%m.%Y").date()
        except ValueError:
            return None
    if _ISO_DATE_RE.match(value):
        try:
            return datetime.strptime(value[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def issue(level: str, code: str, severity: str, message: str,
          row_number: Optional[int] = None, column_name: Optional[str] = None,
          raw_value: Optional[str] = None) -> Dict[str, Any]:
    return {
        "level": level, "code": code, "severity": severity,
        "message": message, "row_number": row_number,
        "column_name": column_name, "raw_value": raw_value,
    }


# ---------- L0 ----------

def check_l0_file(path_name: str, meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    ext = meta.get("ext", "")

    if ext == ".xlsx" and not meta.get("is_zip"):
        out.append(issue("L0", "F01", SEVERITY_ERROR,
                         "Файл .xlsx не является ZIP-архивом (переименован)."))
    if ext == ".xls" and not meta.get("is_ole2"):
        out.append(issue("L0", "F01", SEVERITY_ERROR,
                         "Файл .xls не является OLE2-документом."))

    size_mb = meta.get("size_bytes", 0) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        out.append(issue("L0", "F02", SEVERITY_ERROR,
                         f"Размер {size_mb:.2f} МБ > {MAX_FILE_SIZE_MB} МБ."))

    if meta.get("has_vba") or ext == ".xlsm":
        out.append(issue("L0", "F03", SEVERITY_ERROR,
                         "Обнаружены макросы (VBA). Загрузка запрещена."))

    stem = path_name.rsplit(".", 1)[0]
    parts = stem.split("-")
    if len(parts) < 3:
        out.append(issue("L0", "F05", SEVERITY_ERROR,
                         "Имя файла не соответствует маске ОГРН-КПП-текст."))
    else:
        ogrn, kpp = parts[0], parts[1]
        if not re.fullmatch(r"\d{13}", ogrn):
            out.append(issue("L0", "F06", SEVERITY_ERROR,
                             "ОГРН должен состоять из 13 цифр.", raw_value=ogrn))
        else:
            calc = (int(ogrn[:12]) % 11) % 10
            if int(ogrn[12]) != calc:
                out.append(issue("L0", "F06", SEVERITY_ERROR,
                                 f"ОГРН {ogrn} не проходит контрольную цифру.", raw_value=ogrn))
            if ogrn != OGRN_MIFI:
                out.append(issue("L0", "F06", SEVERITY_WARN,
                                 f"ОГРН {ogrn} ≠ ОГРН МИФИ ({OGRN_MIFI}).", raw_value=ogrn))

        if not re.fullmatch(r"\d{4}[0-9A-Z]{2}\d{3}", kpp):
            out.append(issue("L0", "F07", SEVERITY_ERROR,
                             "КПП не соответствует маске.",
                             raw_value=kpp))
        elif kpp not in BRANCHES:
            out.append(issue("L0", "F07", SEVERITY_WARN,
                             f"КПП {kpp} отсутствует в справочнике филиалов.",
                             raw_value=kpp))

    if ext == ".csv" and "encoding" not in meta:
        out.append(issue("L0", "F08", SEVERITY_WARN,
                         "Не удалось определить кодировку CSV."))

    if meta.get("extra_sheets"):
        out.append(issue("L0", "F10", SEVERITY_INFO,
                         f"В файле несколько листов: {meta['extra_sheets']}. Проверяется только первый."))

    return out


# ---------- L1 ----------

def check_l1_structure(headers: List[str], template: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    tpl_headers = [c["name"] for c in template["columns"]]
    req_headers = [c["name"] for c in template["columns"] if c.get("required")]

    norm_headers = [h.strip().lower().replace("ё", "е") for h in headers]
    norm_tpl = [h.strip().lower().replace("ё", "е") for h in tpl_headers]

    for req in req_headers:
        if req.strip().lower().replace("ё", "е") not in norm_headers:
            out.append(issue("L1", "S02", SEVERITY_ERROR,
                             f"Отсутствует обязательная колонка '{req}'.", column_name=req))

    for h in headers:
        if h.strip().lower().replace("ё", "е") not in norm_tpl:
            out.append(issue("L1", "S03", SEVERITY_WARN,
                             f"Колонка '{h}' не входит в шаблон {template['code']}.",
                             column_name=h))

    common = [h for h in norm_headers if h in norm_tpl]
    if common != [h for h in norm_tpl if h in norm_headers]:
        out.append(issue("L1", "S04", SEVERITY_WARN,
                         "Порядок колонок отличается от шаблона."))

    return out


# ---------- L2 ----------

def _check_snils_checksum(snils: str) -> bool:
    digits = re.sub(r"\D", "", snils)
    if len(digits) != 11:
        return False
    if int(digits) <= 1001998:
        return True
    s = sum(int(digits[i]) * (9 - i) for i in range(9))
    chk = s if s < 100 else (0 if s in (100, 101) else s % 101)
    if chk == 100:
        chk = 0
    return chk == int(digits[9:11])

def check_l2_cells(rows: List[Dict[str, Any]], template: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    col_specs = {c["name"]: c for c in template["columns"]}

    for idx, row in enumerate(rows, start=2):
        # S05 — пустая строка внутри таблицы (хвост уже обрезан в validator.py)
        if not any(str(v).strip() for v in row.values()):
            out.append(issue("L1", "S05", SEVERITY_WARN,
                             "Пустая строка внутри таблицы.", row_number=idx))
            continue

        for col_name, spec in col_specs.items():
            raw = str(row.get(col_name, "") or "")
            value = raw.strip()
            required = spec.get("required", False)
            ctype = spec.get("type", "string")

            # V01 — обязательность
            if required and not value:
                out.append(issue("L2", "V01", SEVERITY_ERROR,
                                 f"Обязательное поле '{col_name}' не заполнено.",
                                 row_number=idx, column_name=col_name))
                continue
            if not value:
                continue

            # V02 — лишние/неразрывные пробелы
            if raw != raw.strip() or "  " in raw or "\u00a0" in raw:
                out.append(issue("L2", "V02", SEVERITY_WARN,
                                 f"Лишние/неразрывные пробелы в '{col_name}'.",
                                 row_number=idx, column_name=col_name, raw_value=raw))

            # S07 — формула вместо значения (Excel не пересчитал)
            if value.startswith("="):
                out.append(issue("L2", "S07", SEVERITY_WARN,
                                 f"Формула '{value}' вместо значения в '{col_name}'. "
                                 f"Откройте файл в Excel и сохраните, чтобы пересчитать.",
                                 row_number=idx, column_name=col_name, raw_value=value))
                continue

            if ctype == "date":
                if _DATE_RE.match(value):
                    try:
                        datetime.strptime(value, "%d.%m.%Y")
                    except ValueError:
                        out.append(issue("L2", "V03", SEVERITY_ERROR,
                                         f"Некорректная дата '{value}' в '{col_name}'.",
                                         row_number=idx, column_name=col_name, raw_value=value))
                elif _ISO_DATE_RE.match(value):
                    try:
                        datetime.strptime(value[:10], "%Y-%m-%d")
                    except ValueError:
                        out.append(issue("L2", "V03", SEVERITY_ERROR,
                                         f"Некорректная дата '{value}' в '{col_name}'.",
                                         row_number=idx, column_name=col_name, raw_value=value))
                    # ISO-формат принимаем молча — без warning
                else:
                    out.append(issue("L2", "V03", SEVERITY_ERROR,
                                     f"Дата '{value}' не в формате ДД.ММ.ГГГГ и не ISO.",
                                     row_number=idx, column_name=col_name, raw_value=value))

            elif ctype == "year":
                if not re.fullmatch(r"(19|20)\d{2}", value):
                    out.append(issue("L2", "V04", SEVERITY_ERROR,
                                     f"Год '{value}' вне диапазона.",
                                     row_number=idx, column_name=col_name, raw_value=value))

            elif ctype == "int":
                if not re.fullmatch(r"-?\d+", value):
                    out.append(issue("L2", "V05", SEVERITY_ERROR,
                                     f"'{col_name}' должно быть целым числом.",
                                     row_number=idx, column_name=col_name, raw_value=value))

            elif ctype == "snils":
                if not _SNILS_RE.match(value) or not _check_snils_checksum(value):
                    out.append(issue("L2", "V06", SEVERITY_ERROR,
                                     f"СНИЛС '{value}' не проходит формат/контрольную сумму.",
                                     row_number=idx, column_name=col_name, raw_value=value))

            elif ctype == "enum":
                allowed = spec.get("values", [])
                if allowed and value not in allowed:
                    out.append(issue("L2", "V07", SEVERITY_ERROR,
                                     f"Значение '{value}' не из {allowed}.",
                                     row_number=idx, column_name=col_name, raw_value=value))

            elif ctype == "string":
                max_len = spec.get("max_len")
                if max_len and len(value) > max_len:
                    out.append(issue("L2", "V08", SEVERITY_ERROR,
                                     f"Длина '{col_name}' > {max_len}.",
                                     row_number=idx, column_name=col_name, raw_value=value))
                if re.search(r"[А-Яа-яЁё][A-Za-z]|[A-Za-z][А-Яа-яЁё]", value):
                    out.append(issue("L2", "V09", SEVERITY_WARN,
                                     f"Возможны латинские буквы-двойники в '{col_name}'.",
                                     row_number=idx, column_name=col_name, raw_value=value))

    return out

# ---------- L3 ----------

def check_l3_references(rows: List[Dict[str, Any]], template: Dict[str, Any],
                        refs: Dict[str, set]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    col_specs = {c["name"]: c for c in template["columns"]}

    for idx, row in enumerate(rows, start=2):
        for col_name, spec in col_specs.items():
            value = str(row.get(col_name, "") or "").strip()
            if not value:
                continue

            if spec.get("type") == "ref":
                ref_name = spec.get("ref")
                if ref_name in refs and value not in refs[ref_name]:
                    out.append(issue("L3", "R01", SEVERITY_ERROR,
                                     f"Значение '{value}' не найдено в справочнике '{ref_name}'.",
                                     row_number=idx, column_name=col_name, raw_value=value))

            if spec.get("type") == "specialty":
                if "specialty" in refs and value not in refs["specialty"]:
                    out.append(issue("L3", "R02", SEVERITY_ERROR,
                                     f"Код направления '{value}' отсутствует в справочнике.",
                                     row_number=idx, column_name=col_name, raw_value=value))

    return out


# ---------- L4 ----------

def check_l4_row_logic(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(rows, start=2):
        start = row.get("Год поступления")
        end = row.get("Год окончания")
        if start and end and str(start).isdigit() and str(end).isdigit():
            if int(start) > int(end):
                out.append(issue("L4", "V10", SEVERITY_ERROR,
                                 f"Год поступления ({start}) > года окончания ({end}).",
                                 row_number=idx))

        issue_date = row.get("Дата выдачи")
        d = _parse_date_any(str(issue_date)) if issue_date else None
        if d:
            if d > date.today():
                out.append(issue("L4", "V11", SEVERITY_ERROR,
                                 f"Дата выдачи {issue_date} в будущем.",
                                 row_number=idx, column_name="Дата выдачи"))
            if end and str(end).isdigit() and d.year < int(end):
                out.append(issue("L4", "V11", SEVERITY_WARN,
                                 f"Дата выдачи раньше года окончания ({end}).",
                                 row_number=idx, column_name="Дата выдачи"))

        bd = row.get("Дата рождения")
        b = _parse_date_any(str(bd)) if bd else None
        if b:
            age = (date.today() - b).days / 365.25
            if age < 10 or age > 90:
                out.append(issue("L4", "V12", SEVERITY_WARN,
                                 f"Возраст {age:.1f} лет неправдоподобен.",
                                 row_number=idx, column_name="Дата рождения"))

        target_flag = str(row.get("Целевое обучение", "") or "").strip().lower()
        target_fields = [
            str(row.get("Номер договора о целевом обучении", "") or "").strip(),
            str(row.get("Дата договора о целевом обучении", "") or "").strip(),
            str(row.get("Работодатель (целевое обучение)", "") or "").strip(),
        ]
        filled = sum(1 for f in target_fields if f)
        if target_flag in ("да", "true", "1", "есть") and filled < 3:
            out.append(issue("L4", "V13", SEVERITY_ERROR,
                             "Заполнены не все поля целевого обучения.", row_number=idx))

        lost = str(row.get("Утрата документа", "") or "").strip().lower()
        exch = str(row.get("Обмен/уничтожение документа", "") or "").strip().lower()
        if lost in ("да", "true", "1") and exch in ("да", "true", "1"):
            out.append(issue("L4", "V14", SEVERITY_ERROR,
                             "Утрата и обмен/уничтожение взаимоисключающи.", row_number=idx))

    return out


# ---------- L5 ----------

def check_l5_package_logic(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    seen_blanks: Dict[str, int] = {}
    seen_regs: Dict[str, int] = {}

    for idx, row in enumerate(rows, start=2):
        blank = f"{row.get('Серия бланка','')}|{row.get('Номер бланка','')}".strip("|").strip()
        if blank:
            if blank in seen_blanks:
                out.append(issue("L5", "V15", SEVERITY_ERROR,
                                 f"Дубликат бланка: строка {seen_blanks[blank]} и {idx}.",
                                 row_number=idx, raw_value=blank))
            else:
                seen_blanks[blank] = idx

        reg = str(row.get("Регистрационный номер", "") or "").strip()
        if reg:
            if reg in seen_regs:
                out.append(issue("L5", "V16", SEVERITY_ERROR,
                                 f"Дубликат рег. номера: строка {seen_regs[reg]} и {idx}.",
                                 row_number=idx, raw_value=reg))
            else:
                seen_regs[reg] = idx

    return out