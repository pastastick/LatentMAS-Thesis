from typing import Any, Dict, List, Optional, Tuple
import torch

class _CoreEngine:
    def _latent_step_vec(self, last_hidden: torch.Tensor) -> torch.Tensor:
        return latent_step_vec(
            last_hidden,
            mode=self.latent_step_mode,
            model=self.model,
            realigner=self.realigner,
            temp=self.latent_step_temp,
            beta=self.latent_step_beta,
            alpha=self.latent_step_alpha,
        )

    @torch.no_grad()
    def latent_pass(
        self,
        messages: List[Dict[str, str]],
        past_kv: Optional[KVCache] = None,
        record_vecs: bool = True,
        latent_steps: Optional[int] = None,
        add_generation_prompt: bool = True,
    ) -> Tuple[KVCache, Optional[torch.Tensor], Optional[torch.Tensor]]:
        prompt = self.format_messages(messages, add_generation_prompt=add_generation_prompt)
        ids, mask = self.tokenize(prompt)
        if self.knn_enabled and past_kv is not None and _past_length(past_kv) > 0:
            query_embeds = self.model.get_input_embeddings()(ids)
            query_hidden = query_embeds.mean(dim=1)
            past_kv = kv_knn_filter(
                past_kv, query_hidden,
                percentage=self.knn_percentage,
                min_keep=self.knn_min_keep,
                strategy=self.knn_strategy,
                model=self.model,
            )
        past_len = _past_length(past_kv)
        ext_mask = self._extend_mask(mask, past_len)
        past, last_hidden = self._forward(ids, ext_mask, past_kv, need_hidden=True)
        _n_steps = latent_steps if latent_steps is not None else self.latent_steps
        self.last_latent_steps_run = 0
        self.last_latent_stop = "off"
        if _n_steps == 0 or self.realigner is None:
            return past, last_hidden, None
        vecs: List[torch.Tensor] = []
        _early = self.latent_early_stop_cos
        self.last_latent_stop = "budget"
        for _k in range(_n_steps):
            latent_vec = self._latent_step_vec(last_hidden)
            latent_embed = latent_vec.unsqueeze(1)
            if record_vecs:
                vecs.append(latent_vec.detach().cpu())
            past_len = _past_length(past)
            latent_mask = torch.ones(
                (latent_embed.shape[0], past_len + 1),
                dtype=torch.long, device=self.device,
            )
            out = self.model(
                inputs_embeds=latent_embed,
                attention_mask=latent_mask,
                past_key_values=past,
                use_cache=True,
                output_hidden_states=True,
                return_dict=True,
            )
            past = out.past_key_values
            prev_hidden = last_hidden
            last_hidden = out.hidden_states[-1][:, -1, :]
            self.last_latent_steps_run = _k + 1
            if _early is not None:
                cos = torch.nn.functional.cosine_similarity(
                    last_hidden.float(), prev_hidden.float(), dim=-1
                ).min()
                if float(cos) > _early:
                    self.last_latent_stop = "early_stop"
                    break
        latent_tensor = None
        if record_vecs and vecs:
            latent_tensor = torch.stack([v[0] for v in vecs], dim=0)
        return past, last_hidden, latent_tensor

    @torch.no_grad()
    def generate_text(
        self,
        messages: List[Dict[str, str]],
        past_kv: Optional[KVCache] = None,
        max_new_tokens: int = 2048,
        temperature: float = 0.6,
        top_p: float = 0.95,
        top_k: int = 20,
        repetition_penalty: float = 1.05,
        return_kv: bool = False,
        prefix_allowed_tokens_fn: Optional[Any] = None,
        prefill: str = "",
    ) -> Tuple[str, torch.Tensor, torch.Tensor, Optional[KVCache]]:
        prompt = self.format_messages(messages) + prefill
        ids, mask = self.tokenize(prompt)
        prompt_len = int(mask.sum())
        if self.knn_enabled and past_kv is not None and _past_length(past_kv) > 0:
            query_embeds = self.model.get_input_embeddings()(ids)
            query_hidden = query_embeds.mean(dim=1)
            past_kv = kv_knn_filter(
                past_kv, query_hidden,
                percentage=self.knn_percentage,
                min_keep=self.knn_min_keep,
                strategy=self.knn_strategy,
                model=self.model,
            )
        past_len = _past_length(past_kv)
        ext_mask = self._extend_mask(mask, past_len)
        out = self.model.generate(
            input_ids=ids,
            attention_mask=ext_mask,
            max_new_tokens=max_new_tokens,
            max_time=self.max_gen_seconds,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            repetition_penalty=repetition_penalty,
            do_sample=True,
            pad_token_id=self.tokenizer.pad_token_id,
            return_dict_in_generate=True,
            output_scores=False,
            past_key_values=past_kv,
            prefix_allowed_tokens_fn=prefix_allowed_tokens_fn,
        )
        generated_ids = out.sequences[0, prompt_len:]
        text = self.tokenizer.decode(generated_ids, skip_special_tokens=True).strip()
        if not self.enable_thinking:
            text = self._strip_thinking(text)
        text = self._join_prefill(prefill, text)
        kv_out = out.past_key_values if return_kv else None
        return text, ids, generated_ids.unsqueeze(0), kv_out

    @torch.no_grad()
    def generate_from_kv(
        self,
        past_kv: KVCache,
        messages: List[Dict[str, str]],
        max_new_tokens: int = 2048,
        temperature: float = 0.6,
        top_p: float = 0.95,
        top_k: int = 20,
        repetition_penalty: float = 1.05,
        return_kv: bool = True,
        prefix_allowed_tokens_fn: Optional[Any] = None,
        prefill: str = "",
    ) -> Tuple[str, torch.Tensor, torch.Tensor, Optional[KVCache]]:
        prefix_ids = self._get_generation_prefix_ids(messages, prefill)
        prefix_len = prefix_ids.shape[-1]
        past_len = _past_length(past_kv)
        mask = torch.ones(
            (1, past_len + prefix_len), dtype=torch.long, device=self.device,
        )
        out = self.model.generate(
            input_ids=prefix_ids,
            attention_mask=mask,
            past_key_values=past_kv,
            max_new_tokens=max_new_tokens,
            max_time=self.max_gen_seconds,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            repetition_penalty=repetition_penalty,
            do_sample=True,
            pad_token_id=self.tokenizer.pad_token_id,
            return_dict_in_generate=True,
            output_scores=False,
            prefix_allowed_tokens_fn=prefix_allowed_tokens_fn,
        )
        generated_ids = out.sequences[0, prefix_len:]
        text = self.tokenizer.decode(generated_ids, skip_special_tokens=True).strip()
        if not self.enable_thinking:
            text = self._strip_thinking(text)
        text = self._join_prefill(prefill, text)
        kv_out = out.past_key_values if return_kv else None
        return text, prefix_ids, generated_ids.unsqueeze(0), kv_out
