from typing import Dict, Tuple, Optional
from transformers import AutoModelForCausalLM
import torch

class LatentRealigner:
    def __init__(
        self,
        model: AutoModelForCausalLM,
        device: torch.device,
        use_realign: bool = True,
        reg_lambda: float = 1e-5,
    ) -> None:
        self.device = torch.device(device)
        self.use_realign = use_realign
        self.reg_lambda = reg_lambda
        self._cache: Dict[Tuple[int, torch.device], Tuple[torch.Tensor, torch.Tensor]] = {}
        self.pre_aligned: Optional[torch.Tensor] = None
        self._ensure_matrix(model)

    def _build_matrix(
        self,
        model: AutoModelForCausalLM,
        device: torch.device,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        input_embeds = (
            model.get_input_embeddings()
            if hasattr(model, "get_input_embeddings") else None
        )
        output_embeds = (
            model.get_output_embeddings()
            if hasattr(model, "get_output_embeddings") else None
        )
        if output_embeds is None:
            output_embeds = getattr(model, "lm_head", None)
        if (
            input_embeds is None
            or output_embeds is None
            or not hasattr(input_embeds, "weight")
            or not hasattr(output_embeds, "weight")
        ):
            raise RuntimeError("Cannot access embedding weights for realignment.")

        W_in = input_embeds.weight.detach().to(device=device, dtype=torch.float32)
        W_out = output_embeds.weight.detach().to(device=device, dtype=torch.float32)
        target_norm = W_in.norm(dim=1).mean().detach()
        if not self.use_realign:
            d = W_in.shape[1]
            return torch.eye(d, device=device, dtype=torch.float32), target_norm

        gram = W_out.T @ W_out
        reg = self.reg_lambda * torch.eye(
            gram.shape[0], device=device, dtype=torch.float32
        )
        gram = gram + reg
        rhs = W_out.T @ W_in
        try:
            M = torch.linalg.solve(gram, rhs)
        except RuntimeError:
            M = torch.linalg.lstsq(gram, rhs).solution
        return M, target_norm

    def _ensure_matrix(
        self,
        model: AutoModelForCausalLM,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        key = (id(model), self.device)
        if key not in self._cache:
            matrix, target_norm = self._build_matrix(model, self.device)
            self._cache[key] = (matrix, target_norm)
        else:
            matrix, target_norm = self._cache[key]
        return matrix, target_norm

    def apply(
        self,
        hidden: torch.Tensor,
        model: AutoModelForCausalLM,
    ) -> torch.Tensor:
        device = hidden.device
        key = (id(model), device)
        if key not in self._cache:
            matrix, target_norm = self._build_matrix(model, device)
            self._cache[key] = (matrix, target_norm)
        else:
            matrix, target_norm = self._cache[key]
        matrix = matrix.to(device=device, dtype=torch.float32)
        target_norm = target_norm.to(device=device, dtype=torch.float32)
        hidden_fp32 = hidden.to(torch.float32)
        aligned = hidden_fp32 @ matrix
        self.pre_aligned = aligned.detach().clone()
        aligned_norm = aligned.norm(dim=-1, keepdim=True).clamp_min(1e-6)
        aligned = aligned * (target_norm / aligned_norm)
        return aligned.to(hidden.dtype)
