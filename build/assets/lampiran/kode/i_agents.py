from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
from jinja2 import Environment, StrictUndefined, Undefined
from contextlib import nullcontext
import time

@dataclass
class AgentSpec:
    role: str
    mode: str = "kv_only"
    system: str = ""
    user: str = ""
    latent_steps: Optional[int] = None
    temperature: Optional[float] = None
    max_new_tokens: Optional[int] = None
    parser: Optional[Callable[[str], Any]] = None
    json_mode: bool = False
    json_schema: Optional[Any] = None
    prefill: str = ""
    keep_answer_in_kv: bool = True

@dataclass
class AgentResult:
    role: str
    mode: str
    text: Optional[str]
    kv_cache: Optional[KVCache]
    duration_s: float
    n_input_tokens: int = 0
    n_output_tokens: int = 0
    kv_seq_len: int = 0
    latent_steps: int = 0
    parsed: Any = None
    hidden_last: Any = None
    latent_vecs: Any = None
    input_ids: Any = None
    output_ids: Any = None
    latent_s: float = 0.0
    gen_s: float = 0.0
    n_latent_steps: int = 0
    latent_stop: str = "off"

    @property
    def ok(self) -> bool:
        if self.mode == "kv_only":
            return self.kv_cache is not None
        return bool(self.text and self.text.strip())

    def describe(self) -> Dict[str, Any]:
        return {
            "role": self.role, "mode": self.mode, "ok": self.ok,
            "duration_s": round(self.duration_s, 3),
            "latent_steps": self.latent_steps,
            "n_latent_steps": self.n_latent_steps,
            "latent_stop": self.latent_stop,
            "text_len": len(self.text) if self.text else 0,
            "n_out_tok": self.n_output_tokens,
            "kv": kv_describe(self.kv_cache),
            "parsed": self.parsed,
        }

class LatentAgent:
    def __init__(
        self,
        spec: AgentSpec,
        backend: LocalLLMBackend,
        *,
        strict_vars: bool = True,
        runlog: Any = None,
    ) -> None:
        self.spec = spec
        self.backend = backend
        self.runlog = runlog
        self._env = Environment(
            undefined=StrictUndefined if strict_vars else _VisibleUndefined
        )

    def render(self, **vars: Any) -> tuple[str, str]:
        system = self._env.from_string(self.spec.system).render(**vars).strip()
        user = self._env.from_string(self.spec.user).render(**vars).strip()
        return system, user

    def run(
        self,
        *,
        past_kv: Optional[KVCache] = None,
        runlog: Any = None,
        role: Optional[str] = None,
        mode_override: Optional[str] = None,
        **vars: Any,
    ) -> AgentResult:
        rl = runlog or self.runlog
        eff_role = role or self.spec.role
        eff_mode = mode_override or self.spec.mode
        system, user = self.render(**vars)
        step_cm = rl.step(eff_role) if rl is not None else nullcontext()
        t0 = time.time()
        with step_cm:
            res = self.backend.build_messages_and_run(
                user_prompt=user,
                system_prompt=system,
                past_key_values=past_kv,
                mode=eff_mode,
                role=eff_role,
                latent_steps=self.spec.latent_steps,
                temperature=self.spec.temperature,
                max_new_tokens=self.spec.max_new_tokens,
                json_mode=self.spec.json_mode,
                json_schema=self.spec.json_schema,
                crop_after_generate=not self.spec.keep_answer_in_kv,
                prefill=self.spec.prefill,
            )
        dur = time.time() - t0
        eff_latent = self.spec.latent_steps
        if eff_latent is None:
            eff_latent = getattr(getattr(self.backend, "_engine", None), "latent_steps", 0)

        parsed = None
        if self.spec.parser is not None and res.text:
            try:
                parsed = self.spec.parser(res.text)
            except Exception as e:
                if rl is not None:
                    rl.warn(f"parser failed for {self.spec.role}", err=repr(e))

        out = AgentResult(
            role=self.spec.role,
            mode=eff_mode,
            text=res.text,
            kv_cache=res.kv_cache,
            duration_s=dur,
            n_input_tokens=int(res.input_ids.shape[-1]) if res.input_ids is not None else 0,
            n_output_tokens=int(res.output_ids.shape[-1]) if res.output_ids is not None else 0,
            kv_seq_len=kv_seq_len(res.kv_cache),
            latent_steps=eff_latent or 0,
            parsed=parsed,
            hidden_last=res.hidden_last,
            latent_vecs=res.latent_vecs,
            input_ids=res.input_ids,
            output_ids=res.output_ids,
            latent_s=getattr(res, "latent_s", 0.0),
            gen_s=getattr(res, "gen_s", 0.0),
            n_latent_steps=getattr(res, "n_latent_steps", 0),
            latent_stop=getattr(res, "latent_stop", "off"),
        )
        if rl is not None:
            rl.event("agent_done", **out.describe())
        return out

def _load_specs(path: Path = _PROMPTS_PATH) -> Dict[str, AgentSpec]:
    import yaml
    raw = yaml.safe_load(path.read_text())
    specs: Dict[str, AgentSpec] = {}
    for name, cfg in (raw.get("agents") or {}).items():
        parser_name = cfg.get("parser", "none")
        specs[name] = AgentSpec(
            role=cfg.get("role", name),
            mode=cfg.get("mode", "kv_only"),
            system=cfg.get("system", ""),
            user=cfg.get("user", ""),
            latent_steps=cfg.get("latent_steps"),
            temperature=cfg.get("temperature"),
            max_new_tokens=cfg.get("max_new_tokens"),
            parser=PARSERS.get(parser_name),
            json_mode=cfg.get("json_mode", False),
            json_schema=_resolve_json_schema(cfg.get("json_schema")),
            prefill=cfg.get("prefill", ""),
            keep_answer_in_kv=cfg.get("keep_answer_in_kv", True),
        )
    return specs
