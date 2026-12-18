def run(
    self,
    messages: List[Dict[str, str]],
    mode: OutputMode = "text_only",
    past_key_values: Optional[KVCache] = None,
    max_new_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    json_mode: bool = False,
    record_latent_vecs: bool = True,
    conv_id: Optional[str] = None,
    step: int = 0,
    role: str = "agent",
    kv_n_selective: int = 64,
    latent_steps: Optional[int] = None,
    json_schema: Optional[Dict[str, Any]] = None,
    crop_after_generate: bool = True,
    prefill: str = "",
) -> LLMResult:
    _conv_id = conv_id or str(uuid.uuid4())[:8]
    _max_tok = max_new_tokens or self.max_new_tokens
    _temp = temperature or self.temperature
    _top_p = top_p or self.top_p
    _prefix_fn = None
    if json_schema is not None and mode != "kv_only":
        from llm.guided_decoding import build_guided_json_prefix_fn
        _prefix_fn = build_guided_json_prefix_fn(
            self._engine.tokenizer, json_schema,
        )
        print(
            f"[GuidedDecoding] role={role}, mode={mode}: "
            f"enforcing JSON schema via prefix_allowed_tokens_fn"
        )

    _prefill = prefill if mode != "kv_only" else ""
    try:
        from debug import get_monitor as _get_mon
        _mon = _get_mon(auto_create=False)
    except ImportError:
        _mon = None

    try:
        from utils.prompt_markers import strip_messages as _strip_msgs
        messages_marked = messages
        messages = _strip_msgs(messages)
    except Exception:
        messages_marked = messages

    _run_t0 = time.time()
    _input_tok_count = 0
    try:
        prompt_text = self._engine.format_messages(messages)
        _ids_tmp, _ = self._engine.tokenize(prompt_text)
        _input_tok_count = _ids_tmp.shape[-1] if _ids_tmp is not None else 0
    except Exception:
        pass
    if _mon:
        _mon.track_llm_call_start(
            caller=role, mode=mode,
            input_tokens=_input_tok_count,
            temperature=_temp or 0.0,
            latent_steps=latent_steps or self._engine.latent_steps,
            has_past_kv=past_key_values is not None,
        )

    with self._lock:
        result = LLMResult(mode=mode)
        if past_key_values is not None and isinstance(past_key_values, tuple):
            from transformers import DynamicCache
            past_key_values = DynamicCache(ddp_cache_data=past_key_values)

        if (self._engine.knn_enabled
                and past_key_values is not None
                and _past_length(past_key_values) > 0):
            _pre_len = _past_length(past_key_values)
            _post_len = max(
                int(_pre_len * self._engine.knn_percentage),
                self._engine.knn_min_keep,
            )
            _post_len = min(_post_len, _pre_len)
            print(
                f"[KNN] role={role}, mode={mode}, "
                f"past_kv: {_pre_len} → ~{_post_len} tokens "
                f"({self._engine.knn_percentage:.0%}, "
                f"strategy={self._engine.knn_strategy})"
            )

        if mode == "kv_only":
            kv, last_hidden, latent_vecs = self._engine.latent_pass(
                messages, past_key_values, record_vecs=record_latent_vecs,
                latent_steps=latent_steps,
                add_generation_prompt=False,
            )
            result.kv_cache = kv
            result.hidden_last = last_hidden
            result.latent_vecs = latent_vecs
            result.n_latent_steps = self._engine.last_latent_steps_run
            result.latent_stop = self._engine.last_latent_stop
            prompt = self._engine.format_messages(messages)
            ids, _ = self._engine.tokenize(prompt)
            result.input_ids = ids

        elif mode == "text_only":
            text, ids, out_ids, _ = self._engine.generate_text(
                messages, past_key_values,
                max_new_tokens=_max_tok, temperature=_temp, top_p=_top_p,
                return_kv=False,
                prefix_allowed_tokens_fn=_prefix_fn,
                prefill=_prefill,
            )
            if json_mode:
                text = self._fix_json(text)
            result.text = text
            result.input_ids = ids
            result.output_ids = out_ids

        elif mode == "kv_and_text":
            _t_latent = time.time()
            kv, last_hidden, latent_vecs = self._engine.latent_pass(
                messages, past_key_values, record_vecs=record_latent_vecs,
                latent_steps=latent_steps,
                add_generation_prompt=False,
            )
            result.latent_s = round(time.time() - _t_latent, 3)
            result.n_latent_steps = self._engine.last_latent_steps_run
            result.latent_stop = self._engine.last_latent_stop
            _latent_kv_len = _past_length(kv)
            _t_gen = time.time()
            text, prefix_ids, out_ids, _ = self._engine.generate_from_kv(
                past_kv=kv, messages=messages,
                max_new_tokens=_max_tok, temperature=_temp, top_p=_top_p,
                return_kv=False,
                prefix_allowed_tokens_fn=_prefix_fn,
                prefill=_prefill,
            )
            result.gen_s = round(time.time() - _t_gen, 3)
            if crop_after_generate:
                try:
                    kv.crop(_latent_kv_len)
                except AttributeError:
                    pass
            else:
                self._engine._close_open_turn(kv)
            if json_mode:
                text = self._fix_json(text)
            full_prompt = self._engine.format_messages(messages)
            full_ids, _ = self._engine.tokenize(full_prompt)
            result.text = text
            result.kv_cache = kv
            result.input_ids = full_ids
            result.output_ids = out_ids
            result.hidden_last = last_hidden
            result.latent_vecs = latent_vecs

        if result.text is not None and mode != "kv_only":
            _snap_dur = time.time() - _run_t0
            _snap_out_tok = (
                result.output_ids.shape[-1]
                if result.output_ids is not None else 0
            )
            self._save_output_snapshot(
                conv_id=_conv_id, step=step, role=role, mode=mode,
                messages=messages_marked, text=result.text,
                temperature=_temp, has_past_kv=past_key_values is not None,
                input_tokens=_input_tok_count,
                output_tokens=_snap_out_tok,
                duration_s=round(_snap_dur, 4),
            )

        if self._conv_mgr is not None:
            self._conv_mgr.save(ConvRecord(
                conv_id=_conv_id,
                step=step,
                role=role,
                input_ids=result.input_ids,
                output_ids=result.output_ids,
                hidden_last=result.hidden_last,
                latent_vecs=result.latent_vecs,
                metadata={"mode": mode, "model": self._engine.model_name, "ts": time.time()},
            ))

        if result.kv_cache is not None and self._kv_max_seq_len is not None:
            result.kv_cache = kv_truncate(
                result.kv_cache, self._kv_max_seq_len, model=self._engine.model
            )

        if self._kv_store is not None and result.kv_cache is not None:
            self._kv_store.save_full(
                _conv_id, step, result.kv_cache, metadata={"role": role, "mode": mode}
            )
            self._kv_store.save_selective(
                _conv_id, step, result.kv_cache,
                n_tokens=kv_n_selective, metadata={"role": role, "mode": mode}
            )
            self._kv_store.auto_prune(
                max_total_mb=self._kv_prune_max_mb,
                max_age_seconds=self._kv_prune_max_age_secs,
                max_entries_per_tier=self._kv_prune_max_entries,
            )

    if _mon:
        try:
            _run_dur = time.time() - _run_t0
            _out_tok = result.output_ids.shape[-1] if result.output_ids is not None else 0
            _tok_sec = _out_tok / _run_dur if _run_dur > 0 else 0
            _mon.track_llm_call_end(
                caller=role, duration_s=_run_dur,
                output_tokens=_out_tok, tokens_per_sec=_tok_sec,
                total_tokens=_input_tok_count + _out_tok,
                mode=mode,
            )
            if result.text:
                _out_ids_list = result.output_ids[0].tolist() if result.output_ids is not None else None
                _mon.analyze_llm_output(result.text, caller=role, token_ids=_out_ids_list)
        except Exception:
            pass

    return result
