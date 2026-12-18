from typing import Dict, List, Optional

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
