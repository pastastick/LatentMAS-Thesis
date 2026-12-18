from typing import Any
import torch
from llm._shared import LatentRealigner

LATENT_STEP_MODES = ("raw", "soft", "gumbel", "sample", "moi", "mix")

def latent_step_vec(
    last_hidden: torch.Tensor,
    *,
    mode: str,
    model: Any,
    realigner: LatentRealigner,
    temp: float,
    beta: float,
    alpha: float = 1.0,
) -> torch.Tensor:
    if mode == "raw":
        return realigner.apply(last_hidden, model)

    if mode == "mix":
        a = min(max(float(alpha), 0.0), 1.0)
        z_raw = realigner.apply(last_hidden, model).float()
        z_soft = latent_step_vec(
            last_hidden, mode="soft", model=model,
            realigner=realigner, temp=temp, beta=beta
        ).float()
        if a <= 0.0:
            return z_raw.to(last_hidden.dtype)
        if a >= 1.0:
            return z_soft.to(last_hidden.dtype)
        z = (1.0 - a) * z_raw + a * z_soft
        target_norm = realigner._ensure_matrix(model)[1].to(last_hidden.device)
        z = z * (target_norm / z.norm(dim=-1, keepdim=True).clamp_min(1e-6))
        return z.to(last_hidden.dtype)

    W_in = model.get_input_embeddings().weight
    target_norm = realigner._ensure_matrix(model)[1].to(last_hidden.device)
    T = max(temp, 1e-6)
    out_emb = model.get_output_embeddings()
    logits = (out_emb(last_hidden) if out_emb is not None
              else last_hidden @ W_in.T).float()

    if mode == "sample":
        idx = torch.multinomial(torch.softmax(logits / T, dim=-1), 1)
        z = W_in[idx.squeeze(-1)].float()
    elif mode == "moi":
        probs = torch.softmax(logits / T, dim=-1)
        idx = torch.multinomial(probs, 1)
        onehot = torch.zeros_like(probs).scatter_(-1, idx, 1.0)
        H = (-(probs * probs.clamp_min(1e-12).log()).sum(-1, keepdim=True)
             / torch.log(torch.tensor(float(probs.shape[-1]), device=probs.device)))
        w = (H * probs + (beta + 1.0 - H) * onehot) / (beta + 1.0)
        z = (w.to(W_in.dtype) @ W_in).float()
    elif mode == "soft":
        probs = torch.softmax(logits / T, dim=-1)
        z = (probs.to(W_in.dtype) @ W_in).float()
    else:
        raise ValueError(f"Mode tidak ditampilkan pada cuplikan ini: {mode}")

    z = z * (target_norm / z.norm(dim=-1, keepdim=True).clamp_min(1e-6))
    return z.to(last_hidden.dtype)
