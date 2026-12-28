"""
Обновление шаблонов и справочников с отчётом о различиях (ФТ10).
"""
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from config import TEMPLATES_DIR, REFERENCES_DIR, DATA_DIR

BACKUPS_DIR = DATA_DIR / "backups"
BACKUPS_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Поиск похожего шаблона
# ---------------------------------------------------------------------------

def _find_most_similar(new_cols: List[str],
                       registry_templates: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Найти шаблон из реестра с максимальным пересечением колонок (Жаккар)."""
    new_set = {c.lower().strip() for c in new_cols}
    best = None
    best_score = 0.0
    for t in registry_templates:
        cols = {c["name"].lower().strip() for c in t.get("columns", [])}
        if not cols:
            continue
        inter = len(new_set & cols)
        union = len(new_set | cols) or 1
        score = inter / union
        if score > best_score:
            best_score = score
            best = t
    return best if best_score >= 0.3 else None


# ---------------------------------------------------------------------------
# Diff
# ---------------------------------------------------------------------------

def diff_templates(old: Optional[Dict[str, Any]], new: Dict[str, Any],
                   registry_templates: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    """
    Отчёт о различиях между двумя шаблонами.
    Если old is None (новый шаблон) — сравниваем с наиболее похожим из
    registry_templates (по Жаккару) и добавляем полный список колонок.
    """
    lines: List[str] = []
    new_cols_list = [c["name"] for c in new.get("columns", [])]

    # --- случай: новый шаблон ---
    if old is None:
        lines.append(f"НОВЫЙ ШАБЛОН: {new.get('code')} — {new.get('name')}")
        lines.append(f"Уровень: {new.get('level')}")
        lines.append(f"Версия: {new.get('version')}")
        lines.append(f"Колонок: {len(new_cols_list)}")

        similar = None
        if registry_templates:
            similar = _find_most_similar(new_cols_list, registry_templates)

        if similar:
            old_cols = {c["name"].lower().strip(): c for c in similar.get("columns", [])}
            new_cols = {c["name"].lower().strip(): c for c in new.get("columns", [])}
            added = [c["name"] for k, c in new_cols.items() if k not in old_cols]
            removed = [c["name"] for k, c in old_cols.items() if k not in new_cols]
            lines.append("")
            lines.append(f"Сравнение с похожим шаблоном: {similar.get('code')} "
                         f"({similar.get('name')}, v{similar.get('version')})")
            if added:
                lines.append(f"Добавлены колонки ({len(added)}):")
                for c in added:
                    lines.append(f"  + {c}")
            if removed:
                lines.append(f"Удалены колонки ({len(removed)}):")
                for c in removed:
                    lines.append(f"  − {c}")
            if not added and not removed:
                lines.append("Состав колонок совпадает с похожим шаблоном.")
        else:
            lines.append("")
            lines.append("Похожий шаблон в реестре не найден — сравнение невозможно.")

        lines.append("")
        lines.append(f"Полный список колонок нового шаблона ({len(new_cols_list)}):")
        for i, c in enumerate(new.get("columns", []), 1):
            t = c.get("type", "string")
            req = "обяз." if c.get("required") else "необяз."
            extra = ""
            if t == "ref":
                extra = f" → справочник {c.get('ref')}"
            elif t == "enum":
                extra = f" → {len(c.get('values', []))} значений"
            lines.append(f"  {i:>3}. [{t}, {req}] {c['name']}{extra}")
        return lines

    # --- случай: обновление существующего ---
    if old.get("code") != new.get("code"):
        lines.append(f"Код шаблона: {old.get('code')} → {new.get('code')}")
    if old.get("name") != new.get("name"):
        lines.append(f"Название: {old.get('name')} → {new.get('name')}")
    if old.get("version") != new.get("version"):
        lines.append(f"Версия: {old.get('version')} → {new.get('version')}")
    if old.get("level") != new.get("level"):
        lines.append(f"Уровень: {old.get('level')} → {new.get('level')}")

    old_cols = {c["name"].lower().strip(): c for c in old.get("columns", [])}
    new_cols = {c["name"].lower().strip(): c for c in new.get("columns", [])}

    added = [(k, c) for k, c in new_cols.items() if k not in old_cols]
    removed = [(k, c) for k, c in old_cols.items() if k not in new_cols]
    changed = [(k, old_cols[k], new_cols[k]) for k in new_cols
               if k in old_cols and new_cols[k] != old_cols[k]]

    old_order = [c["name"].lower().strip() for c in old.get("columns", [])]
    new_order = [c["name"].lower().strip() for c in new.get("columns", [])]
    if old_order != new_order and not (added or removed):
        lines.append("Порядок колонок изменён.")

    if added:
        lines.append(f"Добавлены колонки ({len(added)}):")
        for _, c in added:
            lines.append(f"  + [{c.get('type', 'string')}] {c['name']}")
    if removed:
        lines.append(f"Удалены колонки ({len(removed)}):")
        for _, c in removed:
            lines.append(f"  − [{c.get('type', 'string')}] {c['name']}")
    if changed:
        lines.append(f"Изменены колонки ({len(changed)}):")
        for _, o, n in changed:
            diffs = []
            for key in sorted(set(o) | set(n)):
                if o.get(key) != n.get(key):
                    diffs.append(f"{key}: {o.get(key)!r} → {n.get(key)!r}")
            lines.append(f"  ~ {n['name']}: " + "; ".join(diffs))

    if not (added or removed or changed) and \
       old.get("version") == new.get("version") and \
       old.get("code") == new.get("code") and \
       old.get("name") == new.get("name") and \
       old.get("level") == new.get("level") and \
       old_order == new_order:
        lines.append("Различий не обнаружено.")

    return lines


def diff_references(old: Optional[List[Any]], new: List[Any]) -> List[str]:
    """Отчёт о различиях между двумя справочниками."""
    lines: List[str] = []
    if old is None:
        lines.append(f"Новый справочник. Записей: {len(new)}")
        return lines

    old_set = {json.dumps(x, ensure_ascii=False, sort_keys=True) for x in old}
    new_set = {json.dumps(x, ensure_ascii=False, sort_keys=True) for x in new}

    added = new_set - old_set
    removed = old_set - new_set

    if added:
        lines.append(f"Добавлены записи ({len(added)}):")
        for x in sorted(added):
            lines.append(f"  + {x}")
    if removed:
        lines.append(f"Удалены записи ({len(removed)}):")
        for x in sorted(removed):
            lines.append(f"  − {x}")
    if not (added or removed):
        lines.append("Различий не обнаружено.")
    return lines


# ---------------------------------------------------------------------------
# Применение
# ---------------------------------------------------------------------------

def _backup(path: Path) -> Path:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_dir = BACKUPS_DIR / ts
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / path.name
    if path.exists():
        shutil.copy2(path, dest)
    return dest


def apply_template(new_data: Dict[str, Any], source_path: Path) -> Tuple[Path, List[str]]:
    """
    Применить новый шаблон. Возвращает (путь, отчёт diff).
    Проверяет обязательные поля: code, name, version, columns.
    """
    for key in ("code", "name", "version", "columns"):
        if key not in new_data:
            raise ValueError(f"В шаблоне отсутствует обязательное поле '{key}'.")
    if not isinstance(new_data["columns"], list) or not new_data["columns"]:
        raise ValueError("Поле 'columns' должно быть непустым списком.")

    target = TEMPLATES_DIR / f"{new_data['code']}.json"
    old = None
    if target.exists():
        old = json.loads(target.read_text(encoding="utf-8"))

    diff = diff_templates(old, new_data)
    _backup(target)
    target.write_text(json.dumps(new_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return target, diff


def apply_reference(name: str, new_data: List[Any], source_path: Path) -> Tuple[Path, List[str]]:
    """
    Применить новый справочник. name — имя файла без .json.
    """
    if not isinstance(new_data, list):
        raise ValueError("Справочник должен быть JSON-массивом.")

    target = REFERENCES_DIR / f"{name}.json"
    old = None
    if target.exists():
        old = json.loads(target.read_text(encoding="utf-8"))

    diff = diff_references(old, new_data)
    _backup(target)
    target.write_text(json.dumps(new_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return target, diff


def list_templates() -> List[Dict[str, Any]]:
    out = []
    for p in sorted(TEMPLATES_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({
                "file": p.name,
                "code": d.get("code"),
                "name": d.get("name"),
                "version": d.get("version"),
                "level": d.get("level"),
                "columns": len(d.get("columns", [])),
            })
        except Exception as e:
            out.append({"file": p.name, "error": str(e)})
    return out


def list_references() -> List[Dict[str, Any]]:
    out = []
    for p in sorted(REFERENCES_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({"file": p.name, "name": p.stem, "count": len(d)})
        except Exception as e:
            out.append({"file": p.name, "error": str(e)})
    return out


def list_backups() -> List[Dict[str, Any]]:
    out = []
    for d in sorted(BACKUPS_DIR.iterdir(), reverse=True):
        if d.is_dir():
            files = [f.name for f in d.glob("*.json")]
            out.append({"timestamp": d.name, "files": files, "path": str(d)})
    return out


def restore_backup(timestamp: str, filename: str) -> Path:
    src = BACKUPS_DIR / timestamp / filename
    if not src.exists():
        raise FileNotFoundError(f"Бэкап {src} не найден.")
    if filename.startswith(("vo_", "spo_", "dpo", "po", "VO_", "SPO_", "DPO_", "PO_")):
        target = TEMPLATES_DIR / filename
    else:
        target = REFERENCES_DIR / filename
    shutil.copy2(src, target)
    return target