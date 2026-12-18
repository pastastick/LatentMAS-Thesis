import re
from typing import Any, Dict

def score_item(item: Dict[str, Any], answer_text: str, *, timeout: int = 10) -> Dict[str, Any]:
    family = item.get("task_family", "math")
    text = answer_text or ""

    if family == "code":
        pred = extract_python_block(text)
        if pred is None:
            return {"correct": False, "prediction": None, "format_ok": False,
                    "error": "tidak ada blok ```python di keluaran"}
        ok, err = run_with_timeout(pred + "\n" + str(item.get("gold", "")), timeout)
        return {"correct": ok, "prediction": pred, "format_ok": True, "error": err}

    format_ok = bool(_BOXED_RE.search(text))
    pred = normalize_answer(extract_boxed_answer(text))
    gold = normalize_answer(str(item.get("gold", "")) if item.get("gold") is not None else None)
    correct = bool(pred and gold and pred == gold)
    return {"correct": correct, "prediction": pred, "format_ok": format_ok, "error": None}
