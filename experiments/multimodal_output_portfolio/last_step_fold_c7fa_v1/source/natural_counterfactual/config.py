"""Frozen six-snapshot saved-data analysis; no model imports or replay."""
SEEDS = (2801, 2802)
ROLES = (
    ("shared_hcsn_initial", "shared_hcsn-initial", "ndu_policy"),
    ("ndu_policy_final", "ndu_policy-final", "ndu_policy"),
    ("risk_neutral_policy_final", "risk_neutral_policy-final", "risk_neutral_policy"),
)
SNAPSHOTS = tuple(
    {"seed": seed, "role": role, "label": f"s{seed}-{suffix}",
     "filename": f"s{seed}-{suffix}-evaluation.json", "arm": arm}
    for seed in SEEDS for role, suffix, arm in ROLES
)
PATHS = ((),) + tuple((a,) for a in range(4)) + tuple(
    (a, b) for a in range(4) for b in range(4))
DIMENSION, FEE, KAPPA = 768, 1 / 64, 1 / 16
TOLERANCES = {
    "mass_absolute": 1e-12,
    "loss_absolute": 2e-12,
    "ndu_reconstruction_absolute": 2e-11,
    "rn_reconstruction_absolute": 2e-11,
    "float_bound_slack_absolute": 2e-11,
    "dominated_hidden_loss_absolute": 0.0,
}
LIMITS = {
    "input_bytes": 12 * 1024 * 1024,
    "output_bytes": 4 * 1024 * 1024,
    "snapshots": 6, "rows": 384, "flows": 9216,
    "fraction_operations": 100000, "groups": 96,
}
SECONDS, FRACTION_BITS = 30, 4096
SOURCE_BUNDLE = "fe705ef47e7cc9512872ecf3961af6e5826e88e5"
SCIENTIFIC_FREEZE_SHA = "bd0a9392f1c098cccaf9fc735f3b83abe30fb2a0af56ef60648f6c82e1d9cbd9"
