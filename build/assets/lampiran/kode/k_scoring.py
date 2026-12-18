import re
import traceback
from multiprocessing import Manager, Process
from typing import Any, Dict, Optional, Tuple

_BOXED_RE = re.compile(r"\\boxed\{([^}]*)\}")
_NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")
_PYBLOCK_RE = re.compile(r"```python(.*?)```", re.DOTALL | re.IGNORECASE)

def normalize_answer(ans: Optional[str]) -> Optional[str]:
    return None if ans is None else ans.strip().lower()

def extract_boxed_answer(text: str) -> Optional[str]:
    boxes = _BOXED_RE.findall(text)
    if boxes:
        num = _NUMBER_RE.search(boxes[-1])
        return num.group(0) if num else boxes[-1].strip()
    numbers = _NUMBER_RE.findall(text)
    return numbers[-1] if numbers else None

def extract_python_block(text: str) -> Optional[str]:
    blocks = _PYBLOCK_RE.findall(text)
    return blocks[-1].strip() if blocks else None

def _worker(ns, code: str) -> None:
    try:
        exec(code, {})
        ns["ok"], ns["error"] = True, None
    except BaseException:
        ns["ok"], ns["error"] = False, traceback.format_exc()

def run_with_timeout(code: str, timeout: int = 10) -> Tuple[bool, Optional[str]]:
    with Manager() as manager:
        ns = manager.dict()
        p = Process(target=_worker, args=(ns, code))
        p.start()
        p.join(timeout)
        if p.is_alive():
            p.terminate()
            p.join()
            return False, f"TimeoutError: eksekusi melewati {timeout} detik"
        return bool(ns.get("ok", False)), ns.get("error")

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

def summarize(results: list) -> Dict[str, Any]:
    n = len(results)
    if n == 0:
        return {"n": 0, "accuracy": None, "format_rate": None, "n_correct": 0}
    n_correct = sum(1 for r in results if r.get("correct"))
    n_format = sum(1 for r in results if r.get("format_ok"))
    return {
        "n": n,
        "n_correct": n_correct,
        "accuracy": n_correct / n,
        "format_rate": n_format / n,
    }
