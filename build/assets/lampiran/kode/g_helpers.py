import re
from typing import Optional

def _normalize(ans: Optional[str]) -> Optional[str]:
    return None if ans is None else ans.strip().lower()

def _extract_gold_gsm8k(solution: str) -> Optional[str]:
    m = re.search(r"####\s*([-+]?\d+(?:\.\d+)?)", solution)
    return m.group(1) if m else None

def _map_arc_label(label: str) -> str:
    s = str(label).strip()
    return _ARC_LABEL_MAP.get(s, s.lower())
