def build_backend(args: argparse.Namespace):
    os.environ["LATENT_STEP_MODE"] = args.latent_mode
    os.environ["LATENT_STEP_TEMP"] = str(args.latent_temp)
    if args.latent_beta is not None:
        os.environ["LATENT_STEP_BETA"] = str(args.latent_beta)
    if args.latent_alpha is not None:
        os.environ["LATENT_STEP_ALPHA"] = str(args.latent_alpha)

    from llm.client import get_local_backend

    comm = "baseline" if args.baseline else args.comm_mode
    stem = "_".join(p for p in [args.task, args.latent_mode, comm, args.tag] if p)
    return get_local_backend(
        model_name=args.model,
        latent_steps=args.latent_steps,
        use_realign=not args.no_realign,
        temperature=args.temperature,
        top_p=args.top_p,
        max_new_tokens=args.max_new_tokens,
        enable_thinking=False,
        output_log_dir=str(ensure_out(OUT_BENCH) / "llm_outputs" / stem),
    )
