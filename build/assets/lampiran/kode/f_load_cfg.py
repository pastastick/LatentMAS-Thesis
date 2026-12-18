from pathlib import Path
import yaml

def load_cfg(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf8"))
