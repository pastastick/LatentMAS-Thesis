def run_cell(args: argparse.Namespace) -> dict:
    from bench.data import load_task
    from bench.pipeline import BASELINE_CHAIN, DEFAULT_CHAIN, BenchPipeline
    from bench.scoring import score_item, summarize

    items = load_task(args.task, limit=args.limit, seed=args.sample_seed)
    chain = BASELINE_CHAIN if args.baseline else DEFAULT_CHAIN
    backend = build_backend(args)
    pipe = BenchPipeline(
        backend,
        comm_mode=args.comm_mode,
        chain=chain,
        prompts_path=Path(args.prompts) if args.prompts else BENCH_PROMPTS,
        max_new_tokens=args.max_new_tokens,
        text_context_chars=args.text_context_chars,
    )

    try:
        import torch
        torch.manual_seed(args.seed)
    except ImportError:
        pass

    results = []
    t0 = time.time()
    for n, item in enumerate(items, 1):
        out = pipe.run_item(item)
        score = score_item(item, out.answer_text, timeout=args.code_timeout)
        results.append({
            "index": item["index"],
            "question": item["question"],
            "gold": item.get("gold"),
            "answer_text": out.answer_text,
            "duration_s": round(out.duration_s, 3),
            "pipeline_error": out.error,
            "agents": out.agents if args.save_traces else None,
            **score,
        })
        if n % args.log_every == 0 or n == len(items):
            acc = sum(1 for r in results if r["correct"]) / len(results)
            print(f"[{args.task}/{args.latent_mode}/{args.comm_mode}] "
                  f"{n}/{len(items)} acc={acc:.3f} "
                  f"({time.time() - t0:.0f}s)", flush=True)
        if args.empty_cache_every and n % args.empty_cache_every == 0:
            try:
                import torch
                torch.cuda.empty_cache()
            except Exception:
                pass

    return {
        "_meta": {
            "task": args.task,
            "task_family": items[0]["task_family"] if items else None,
            "latent_mode": args.latent_mode,
            "latent_steps": args.latent_steps,
            "latent_temp": args.latent_temp,
            "latent_beta": args.latent_beta,
            "latent_alpha": args.latent_alpha,
            "use_realign": not args.no_realign,
            "comm_mode": args.comm_mode,
            "chain": list(chain),
            "baseline": args.baseline,
            "model": args.model,
            "limit": args.limit,
            "sample_seed": args.sample_seed,
            "seed": args.seed,
            "temperature": args.temperature,
            "top_p": args.top_p,
            "max_new_tokens": args.max_new_tokens,
            "total_time_s": round(time.time() - t0, 1),
            "prompts": str(Path(args.prompts) if args.prompts else BENCH_PROMPTS),
        },
        "summary": summarize(results),
        "results": results,
    }
