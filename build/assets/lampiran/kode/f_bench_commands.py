PY = "PYTHONPATH=backend python"

def bench_commands(cfg: dict) -> list[str]:
    b = cfg["bench"]
    model, ls = cfg["model"], cfg["latent_steps"]
    base = (f"{PY} backend/bench/run_bench.py --model {model} "
            f"--latent-steps {ls} --latent-temp {cfg['latent_temp']} "
            f"--sample-seed {b['sample_seed']} "
            f"--temperature {b['temperature']} --top-p {b['top_p']} "
            f"--max-new-tokens {b['max_new_tokens']}")
    lim = f"--limit {b['limit']}"
    lampiran_mode = b.get("comm_mode_lampiran")
    lim_lampiran = f"--limit {b.get('limit_lampiran', 5)}"

    cmds = []
    for task in b["tasks"].values():
        for seed in b["seeds"]:
            tag = f"s{seed}"
            if cfg.get("baseline"):
                cmds.append(f"{base} {lim} --task {task} --seed {seed} --baseline "
                            f"--latent-mode raw --comm-mode kv --tag {tag}")
            cmds.append(f"{base} {lim} --task {task} --seed {seed} "
                        f"--comm-mode {cfg['comm_mode_tanpa_laten']} "
                        f"--latent-mode raw --tag {tag}")
            modes = _latent_modes(cfg)
            for comm in cfg["comm_modes"]:
                lampiran = (comm == lampiran_mode)
                for mode in modes:
                    extra = (f" --latent-beta {cfg['latent_beta']}"
                             if mode == "moi" else "")
                    cmds.append(f"{base} {lim_lampiran if lampiran else lim} "
                                f"--task {task} --seed {seed} "
                                f"--comm-mode {comm} --latent-mode {mode}"
                                f"{extra} "
                                f"--tag {'lampiran' if lampiran else tag}")
    return cmds
