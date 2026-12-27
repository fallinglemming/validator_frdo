import json
from pathlib import Path
from typing import Dict, Any, List
from config import TEMPLATES_DIR


class TemplateRegistry:
    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._load_all()

    def _load_all(self):
        for p in sorted(Path(TEMPLATES_DIR).glob("*.json")):
            data = json.loads(p.read_text(encoding="utf-8"))
            self._cache[data["code"]] = data

    def list_templates(self) -> List[Dict[str, Any]]:
        return list(self._cache.values())

    def get(self, code: str) -> Dict[str, Any]:
        return self._cache[code]

    def find_by_headers(self, headers: List[str]) -> Dict[str, Any] | None:
        norm = [h.strip().lower().replace("ё", "е") for h in headers if h]
        norm_set = set(norm)
        best = None
        best_score = 0.0
        for tpl in self._cache.values():
            tpl_headers = {c["name"].strip().lower().replace("ё", "е") for c in tpl["columns"]}
            if not tpl_headers:
                continue
            inter = len(tpl_headers & norm_set)
            union = len(tpl_headers | norm_set) or 1
            score = inter / union
            if score > best_score:
                best_score = score
                best = tpl
        return best if best_score >= 0.5 else None