from typing import Dict, List, Optional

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
