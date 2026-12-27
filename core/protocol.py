"""
Формирование протокола проверки: JSON + HTML.
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List
from config import REPORTS_DIR


def export_report_json(file_name: str, meta: Dict[str, Any],
                       issues: List[Dict[str, Any]]) -> Path:
    payload = {
        "generated_at": datetime.now().isoformat(),
        "file_name": file_name,
        "template_code": meta.get("template_code"),
        "template_name": meta.get("template_name"),
        "template_version": meta.get("template_version"),
        "row_count": meta.get("row_count"),
        "total_errors": sum(1 for i in issues if i["severity"] == "error"),
        "total_warnings": sum(1 for i in issues if i["severity"] == "warning"),
        "total_info": sum(1 for i in issues if i["severity"] == "info"),
        "issues": issues,
    }
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = REPORTS_DIR / f"report_{ts}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def export_report_html(file_name: str, meta: Dict[str, Any],
                       issues: List[Dict[str, Any]]) -> Path:
    rows = []
    for i in issues:
        rows.append(
            f"<tr class='{i['severity']}'>"
            f"<td>{i['level']}</td><td>{i['code']}</td>"
            f"<td>{i.get('row_number') or ''}</td>"
            f"<td>{i.get('column_name') or ''}</td>"
            f"<td>{(i.get('raw_value') or '')[:200]}</td>"
            f"<td>{i['message']}</td></tr>"
        )
    html = f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<title>Протокол проверки {file_name}</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 24px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
th, td {{ border: 1px solid #ccc; padding: 6px; text-align: left; }}
th {{ background: #f4f4f4; }}
tr.error td {{ background: #fde8e8; }}
tr.warning td {{ background: #fff7e0; }}
tr.info td {{ background: #eef6ff; }}
.summary {{ margin-bottom: 16px; }}
</style></head><body>
<h1>Протокол проверки пакета</h1>
<div class="summary">
<p><b>Файл:</b> {file_name}</p>
<p><b>Шаблон:</b> {meta.get('template_name')} ({meta.get('template_code')}, версия {meta.get('template_version')})</p>
<p><b>Строк данных:</b> {meta.get('row_count')}</p>
<p><b>Ошибок:</b> {sum(1 for i in issues if i['severity']=='error')} |
   <b>Предупреждений:</b> {sum(1 for i in issues if i['severity']=='warning')} |
   <b>Информации:</b> {sum(1 for i in issues if i['severity']=='info')}</p>
</div>
<table>
<thead><tr><th>Уровень</th><th>Код</th><th>Строка</th><th>Колонка</th><th>Значение</th><th>Сообщение</th></tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</body></html>"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = REPORTS_DIR / f"report_{ts}.html"
    path.write_text(html, encoding="utf-8")
    return path