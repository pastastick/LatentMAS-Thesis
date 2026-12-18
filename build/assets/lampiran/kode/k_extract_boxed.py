import re
from typing import Optional

_BOXED_RE = re.compile(r"\\boxed\{([^}]*)\}")
_NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")

def normalize_answer(ans: Optional[str]) -> Optional[str]:
    return None if ans is None else ans.strip().lower()

def extract_boxed_answer(text: str) -> Optional[str]:
    boxes = _BOXED_RE.findall(text)
    if boxes:
        num = _NUMBER_RE.search(boxes[-1])
        return num.group(0) if num else boxes[-1].strip()
    numbers = _NUMBER_RE.findall(text)
    return numbers[-1] if numbers else None
