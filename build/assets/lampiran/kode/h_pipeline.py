from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import time
from mas.agent import AgentResult, LatentAgent, _load_specs

COMM_MODES = ("text", "kv_and_text", "kv")
DEFAULT_CHAIN = ("planner", "critic", "refiner", "judger")
BASELINE_CHAIN = ("judger",)
_NATIVE_MODE = {
    "planner": "kv_and_text",
    "critic": "kv_and_text",
    "refiner": "kv_and_text",
    "judger": "kv_and_text",
}
_KV_ONLY_CAPABLE = ("planner", "critic", "refiner")

@dataclass
class BenchOutput:
    answer_text: str
    agents: List[Dict[str, Any]] = field(default_factory=list)
    duration_s: float = 0.0
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.answer_text.strip())

class BenchPipeline:
    def __init__(
        self,
        backend: Any,
        *,
        comm_mode: str = "kv",
        chain: tuple = DEFAULT_CHAIN,
        prompts_path: Optional[Any] = None,
        max_new_tokens: Optional[int] = None,
        text_context_chars: int = 8000,
        runlog: Any = None,
    ) -> None:
        if comm_mode not in COMM_MODES:
            raise ValueError(f"comm_mode harus salah satu dari {COMM_MODES}, dapat {comm_mode!r}")
        from paths import BENCH_PROMPTS
        path = prompts_path or BENCH_PROMPTS
        specs = _load_specs(path)
        unknown = [c for c in chain if c not in specs]
        if unknown:
            raise KeyError(f"agen {unknown} tak ada di {path}; tersedia {sorted(specs)}")
        if chain[-1] != "judger":
            raise ValueError("agen terakhir rantai harus 'judger' — dialah yang menjawab")

        self.comm_mode = comm_mode
        self.chain = tuple(chain)
        if max_new_tokens is not None:
            for spec in specs.values():
                spec.max_new_tokens = max_new_tokens
        self.max_new_tokens = max_new_tokens
        self.text_context_chars = text_context_chars
        self.runlog = runlog
        self.agents: Dict[str, LatentAgent] = {
            name: LatentAgent(specs[name], backend, strict_vars=False, runlog=runlog)
            for name in self.chain
        }

    @property
    def _is_text(self) -> bool:
        return self.comm_mode == "text"

    def _agent_mode(self, name: str) -> str:
        if self._is_text:
            return "text_only"
        if self.comm_mode == "kv" and name in _KV_ONLY_CAPABLE:
            return "kv_only"
        return _NATIVE_MODE.get(name, "kv_and_text")

    def run_item(self, item: Dict[str, Any]) -> BenchOutput:
        t0 = time.time()
        question = item["question"]
        family = item.get("task_family", "math")
        parts: List[str] = []
        prev_kv = None
        traces: List[Dict[str, Any]] = []
        res: Optional[AgentResult] = None

        try:
            for i, name in enumerate(self.chain):
                eff_handoff = "text" if (i == 0 or self._is_text) else "kv"
                context = ""
                if self._is_text and parts:
                    context = "\n\n".join(parts)[: self.text_context_chars]
                kw: Dict[str, Any] = {
                    "question": question,
                    "context": context,
                    "handoff": eff_handoff,
                    "task_family": family,
                }
                res = self.agents[name].run(
                    past_kv=None if self._is_text else prev_kv,
                    mode_override=self._agent_mode(name),
                    **kw,
                )
                prev_kv = res.kv_cache
                traces.append(res.describe())
                text = (res.text or "").strip()
                if text and name != "judger":
                    parts.append(f"[{name}]:\n{text}")
        except Exception as e:
            return BenchOutput("", traces, time.time() - t0,
                               error=f"{type(e).__name__}: {e}")

        assert res is not None
        return BenchOutput((res.text or "").strip(), traces, time.time() - t0)
