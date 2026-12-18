def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--task", required=True,
                    choices=["gsm8k", "arc_challenge", "humanevalplus"])
    ap.add_argument("--latent-mode", default="raw",
                    choices=["raw", "gumbel", "moi", "sample", "soft", "mix"])
    ap.add_argument("--latent-steps", type=int, default=10)
    ap.add_argument("--latent-temp", type=float, default=0.7)
    ap.add_argument("--latent-beta", type=float, default=None)
    ap.add_argument("--latent-alpha", type=float, default=None)
    ap.add_argument("--no-realign", action="store_true")
    ap.add_argument("--comm-mode", default="kv",
                    choices=["kv", "kv_and_text", "text"])
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--model", default="Qwen/Qwen3-8B")
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--max-new-tokens", type=int, default=2048)
    ap.add_argument("--text-context-chars", type=int, default=8000)
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--sample-seed", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--code-timeout", type=int, default=10)
    ap.add_argument("--log-every", type=int, default=10)
    ap.add_argument("--empty-cache-every", type=int, default=25)
    ap.add_argument("--save-traces", action="store_true")
    ap.add_argument("--prompts", default="")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    if args.limit is not None and args.limit < 0:
        args.limit = None

    payload = run_cell(args)
    comm = "baseline" if args.baseline else args.comm_mode
    parts = [args.task, args.latent_mode, comm]
    if args.tag:
        parts.append(args.tag)
    path = OUT / ("bench_" + "_".join(parts) + ".json")
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2))

    s = payload["summary"]
    print(f"\n=== {path.name} ===")
    print(f"n={s['n']}  akurasi={s['accuracy']:.4f}  "
          f"format_ok={s['format_rate']:.4f}  "
          f"waktu={payload['_meta']['total_time_s']}s")
