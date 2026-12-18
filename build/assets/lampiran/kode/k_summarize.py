from typing import Any, Dict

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
