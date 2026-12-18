import random
import re
from typing import Dict, List, Optional

TASKS = {
    "gsm8k": ("openai/gsm8k", "main", "test", "math"),
    "arc_challenge": ("allenai/ai2_arc", "ARC-Challenge", "test", "choice"),
    "humanevalplus": ("evalplus/humanevalplus", None, "test", "code"),
}

_ARC_LABEL_MAP = {"1": "a", "2": "b", "3": "c", "4": "d"}

_CODE_PREAMBLE = (
    "Please provide a self-contained Python script that solves the following "
    "problem in a markdown code block:\n```python\nYOUR_PYTHON_CODE\n```:\n"
)

def _normalize(ans: Optional[str]) -> Optional[str]:
    return None if ans is None else ans.strip().lower()

def _extract_gold_gsm8k(solution: str) -> Optional[str]:
    m = re.search(r"####\s*([-+]?\d+(?:\.\d+)?)", solution)
    return m.group(1) if m else None

def _map_arc_label(label: str) -> str:
    s = str(label).strip()
    return _ARC_LABEL_MAP.get(s, s.lower())

def _load_gsm8k(cache_dir: Optional[str]) -> List[Dict]:
    from datasets import load_dataset
    name, config, split, family = TASKS["gsm8k"]
    ds = load_dataset(name, config, split=split, cache_dir=cache_dir)
    return [
        {
            "question": it["question"].strip(),
            "solution": it["answer"],
            "gold": _normalize(_extract_gold_gsm8k(it["answer"])),
            "task_family": family,
        }
        for it in ds
    ]

def _load_arc_challenge(cache_dir: Optional[str]) -> List[Dict]:
    from datasets import load_dataset
    name, config, split, family = TASKS["arc_challenge"]
    ds = load_dataset(name, config, split=split, cache_dir=cache_dir)
    out = []
    for it in ds:
        labels = it["choices"]["label"]
        texts = it["choices"]["text"]
        mapped = [_map_arc_label(lab) for lab in labels]
        lines = [f"{lab}: {txt.strip()}" for lab, txt in zip(mapped, texts)]
        answer = _map_arc_label(it.get("answerKey", "").strip()) if it.get("answerKey") else ""
        out.append({
            "question": it["question"].strip() + "\n" + "\n".join(lines),
            "solution": answer,
            "gold": _normalize(answer),
            "task_family": family,
        })
    return out

def _load_humanevalplus(cache_dir: Optional[str]) -> List[Dict]:
    from datasets import load_dataset
    name, config, split, family = TASKS["humanevalplus"]
    ds = load_dataset(name, config, split=split, cache_dir=cache_dir)
    out = []
    for it in ds:
        test = str(it["test"]).replace("candidate", it["entry_point"])
        test += f'\n\ncheck({it["entry_point"]})'
        out.append({
            "question": _CODE_PREAMBLE + it["prompt"] + "\n",
            "solution": test,
            "gold": test,
            "task_family": family,
        })
    return out

_LOADERS = {
    "gsm8k": _load_gsm8k,
    "arc_challenge": _load_arc_challenge,
    "humanevalplus": _load_humanevalplus,
}

def load_task(
    task: str,
    *,
    limit: Optional[int] = None,
    seed: int = 0,
    cache_dir: Optional[str] = None,
) -> List[Dict]:
    if task not in _LOADERS:
        raise ValueError(f"task harus salah satu dari {sorted(_LOADERS)}, dapat {task!r}")
    items = _LOADERS[task](cache_dir)
    if limit is not None and 0 < limit < len(items):
        rng = random.Random(f"{task}:{seed}:{limit}")
        idx = sorted(rng.sample(range(len(items)), limit))
        items = [items[i] for i in idx]
    for i, it in enumerate(items):
        it["index"] = i
    return items

def task_family(task: str) -> str:
    return TASKS[task][3]
