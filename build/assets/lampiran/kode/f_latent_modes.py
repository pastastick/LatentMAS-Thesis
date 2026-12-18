def _latent_modes(cfg: dict) -> list[str]:
    modes = list(cfg["latent_modes"])
    kontrol = cfg.get("kontrol_latent_mode")
    if kontrol and kontrol not in modes:
        modes.append(kontrol)
    return modes
