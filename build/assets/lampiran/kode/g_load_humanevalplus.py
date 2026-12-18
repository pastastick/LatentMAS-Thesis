from typing import Dict, List, Optional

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
