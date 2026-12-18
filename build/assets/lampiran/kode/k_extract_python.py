import re
from typing import Optional

_PYBLOCK_RE = re.compile(r"```python(.*?)```", re.DOTALL | re.IGNORECASE)

def extract_python_block(text: str) -> Optional[str]:
    blocks = _PYBLOCK_RE.findall(text)
    return blocks[-1].strip() if blocks else None
