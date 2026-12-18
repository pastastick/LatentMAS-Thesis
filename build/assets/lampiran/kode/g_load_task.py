import random
from typing import Dict, List, Optional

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
