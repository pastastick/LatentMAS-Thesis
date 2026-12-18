def _load_or_get_cached_model(
    model_name: str,
    device: torch.device,
) -> Tuple[Any, Any]:
    cache_key = (model_name, str(device))
    with _MODEL_CACHE_LOCK:
        cached = _MODEL_CACHE.get(cache_key)
        if cached is not None:
            print(f"[CoreEngine] Reusing cached {model_name} on {device}")
            return cached
        print(
            f"[CoreEngine] Loading {model_name} on {device} "
            f"(local_files_only={_HF_LOCAL_ONLY}) ..."
        )
        tokenizer = AutoTokenizer.from_pretrained(
            model_name, use_fast=True, local_files_only=_HF_LOCAL_ONLY,
            token=_HF_TOKEN,
        )
        _ensure_pad_token(tokenizer)
        with torch.no_grad():
            model = AutoModelForCausalLM.from_pretrained(
                model_name,
                dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
                local_files_only=_HF_LOCAL_ONLY,
                token=_HF_TOKEN,
            )
        if len(tokenizer) != model.get_input_embeddings().weight.shape[0]:
            model.resize_token_embeddings(len(tokenizer))
        model.to(device).eval()
        if hasattr(model.config, "use_cache"):
            model.config.use_cache = True
        _MODEL_CACHE[cache_key] = (model, tokenizer)
        return model, tokenizer
