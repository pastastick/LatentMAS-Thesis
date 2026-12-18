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
