"""Apply the frozen pass/fail rules; never choose a candidate from confirmation."""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

from study_v2 import ARMS, CONFIRMATION_POPS, PRIMARY, STRONG_CONTROL, PROFILES, SEEDS, sha, write
from robust_head import EVAL_CONDITIONS

PAIRS = ((0, 4), (4, 5), (5, 6))


def collect(root):
    rows, encoders, clocks, protocol, seal = [], [], [], set(), set()
    paired_costs, backends = [], []
    population_bytes = {pop: set() for pop in CONFIRMATION_POPS}
    reconstruction_error = 0.
    for seed in SEEDS:
        folder = root / f"seed_{seed}"
        manifest = json.loads((folder / "MANIFEST.json").read_text())
        for name, digest in manifest.items():
            if sha(folder / name) != digest:
                raise ValueError("changed confirmation artifact: " + str(folder / name))
        start = json.loads((folder / "START.json").read_text())
        protocol.add(start["protocol_sha256"])
        seal.add(start["global_seal_sha256"])
        backends.append({"model_seed": seed, **start["backend"]})
        result = json.loads((folder / "EVALUATION.json").read_text())
        if result["encoder_calls"] != 630 or result["head_rows"] != 1512:
            raise ValueError("incomplete confirmation shard")
        paired = result["paired_cost_rows"]
        expected = {(pop, condition, repeat, profile) for pop in CONFIRMATION_POPS
                    for condition in EVAL_CONDITIONS for repeat in range(3)
                    for profile in (PRIMARY, STRONG_CONTROL)}
        actual = {(r["population"], r["condition"], r["repeat"], r["profile"]) for r in paired}
        if len(paired) != 84 or actual != expected or result["total_encoder_calls"] != 714:
            raise ValueError("incomplete or duplicate paired-cost measurements")
        if any(r["arm"] != "hcsn" or not r["features_bitwise_equal"]
               or not np.isfinite(r["encoder_seconds"]) or r["encoder_seconds"] <= 0 for r in paired):
            raise ValueError("invalid paired-cost evidence")
        paired_costs.extend({"model_seed": seed, **r} for r in paired)
        if result["fit_performed"] or result["selection_performed"]:
            raise ValueError("confirmation performed candidate selection")
        index = {(r["population"], r["condition"], r["arm"], r["profile"], r["head"]): r
                 for r in result["rows"]}
        if len(index) != 1512:
            raise ValueError("duplicate/missing confirmation rows")
        rows.extend(result["rows"])
        encoders.extend({"model_seed": seed, **r} for r in result["encoder_rows"])
        for pop in CONFIRMATION_POPS:
            population_bytes[pop].add(sha(folder / f"population_{pop}.npz"))
            archive = np.load(folder / f"predictions_{pop}.npz", allow_pickle=False)
            f, p, target = (archive[k] for k in ("features", "predictions", "targets"))
            if f.shape != (5, 7, 9, 512, 24) or p.shape != (5, 7, 9, 2, 512):
                raise ValueError("changed recorded view/arm/head dimensions")
            for pi, profile in enumerate(PROFILES):
                for ai, arm in enumerate(ARMS):
                    for hi, kind in enumerate(("ordinary", "stable")):
                        for ci, condition in enumerate(EVAL_CONDITIONS):
                            mse = float(np.mean((p[pi, ci, ai, hi]-target[ci])**2))
                            recorded = index[(pop, condition, arm, profile, kind)]["mse"]
                            reconstruction_error = max(reconstruction_error, abs(mse-recorded))
                        for pair, (ci, fi) in enumerate(PAIRS):
                            clocks.append({"population": pop, "model_seed": seed, "arm": arm,
                                           "profile": profile, "head": kind, "pair": pair,
                                           "feature_difference": float(np.linalg.norm(f[pi, ci, ai]-f[pi, fi, ai], axis=1).mean()),
                                           "output_difference": float(abs(p[pi, ci, ai, hi]-p[pi, fi, ai, hi]).mean())})
            old = archive["archived_predictions"]
            for ci, condition in enumerate(EVAL_CONDITIONS):
                for ai, arm in enumerate(ARMS):
                    for hi, kind in enumerate(("prior_ridge", "cap1000")):
                        mse = float(np.mean((old[ci, ai, hi].astype(float)-target[ci])**2))
                        recorded = index[(pop, condition, arm, "archived_legacy32", kind)]["mse"]
                        reconstruction_error = max(reconstruction_error, abs(mse-recorded))
    if len(protocol) != 1 or len(seal) != 1 or any(len(v) != 1 for v in population_bytes.values()):
        raise ValueError("shards do not share one protocol, global seal and latent populations")
    if reconstruction_error > 1e-14:
        raise ValueError("recorded MSE differs from retained predictions")
    return rows, encoders, clocks, reconstruction_error, paired_costs, backends


def mean_where(rows, field, **filters):
    values = [r[field] for r in rows if all(r[k] == v for k, v in filters.items())]
    if not values:
        raise ValueError("missing required comparison")
    return float(np.mean(values))


def summarize(root, out):
    rows, encoders, clocks, reconstructed, paired_costs, backends = collect(root)
    summary = []
    for key in dict.fromkeys((r["arm"], r["profile"], r["head"], r["condition"]) for r in rows):
        select = dict(zip(("arm", "profile", "head", "condition"), key))
        summary.append({**select, **{field: mean_where(rows, field, **select)
                                    for field in ("mse", "nmse", "zero_mse", "prediction_variance", "target_variance")}})
    candidate = {"arm": "hcsn", "profile": PRIMARY, "head": "stable"}
    reference = {"arm": "hcsn", "profile": "legacy32", "head": "stable"}
    task_ratio = mean_where(rows, "nmse", **candidate) / mean_where(rows, "nmse", **reference)
    condition_ratios = {c: mean_where(rows, "mse", **candidate, condition=c)
                       / mean_where(rows, "mse", **reference, condition=c) for c in EVAL_CONDITIONS}
    archived_id_ratio = mean_where(rows, "mse", **candidate, condition="id") / mean_where(
        rows, "mse", arm="hcsn", profile="archived_legacy32", head="prior_ridge", condition="id")
    clock_ratio = mean_where(clocks, "output_difference", **candidate, pair=2) / mean_where(
        clocks, "output_difference", **reference, pair=2)
    feature_differences = [mean_where(clocks, "feature_difference", **candidate, pair=i) for i in range(3)]
    feature_ratios = [feature_differences[i+1]/feature_differences[i] for i in range(2)]
    chosen = [r for r in rows if all(r[k] == v for k, v in candidate.items())]
    variance_ratio = float(np.mean([r["prediction_variance"]/r["target_variance"] for r in chosen]))
    cost_ratio = mean_where(encoders, "encoder_seconds", arm="hcsn", profile=PRIMARY) / mean_where(
        encoders, "encoder_seconds", arm="hcsn", profile="legacy64_x2")
    seed_costs = np.asarray([mean_where(paired_costs, "encoder_seconds", profile=PRIMARY, model_seed=seed)
                            / mean_where(paired_costs, "encoder_seconds", profile=STRONG_CONTROL, model_seed=seed)
                            for seed in SEEDS])
    logs = np.log(seed_costs)
    cost_radius = float(t.ppf(.975, len(logs)-1) * logs.std(ddof=1)/np.sqrt(len(logs)))
    cost_upper = float(np.exp(logs.mean()+cost_radius))
    paired_ratio = mean_where(paired_costs, "encoder_seconds", profile=PRIMARY) / mean_where(
        paired_costs, "encoder_seconds", profile=STRONG_CONTROL)
    finite = all(np.isfinite(r["mse"]) for r in rows)
    domain = all(r["mass_error"] <= (1e-4 if r["profile"] == "legacy32" else 1e-10)
                 and r["minimum_state"] >= (-1e-7 if r["profile"] == "legacy32" else -1e-12)
                 for r in encoders)
    gates = {"task_mean_improves_10_percent": task_ratio <= .9,
             "every_view_retains_within_5_percent": max(condition_ratios.values()) <= 1.05,
             "id_retains_archived_ridge": archived_id_ratio <= 1.05,
             "final_mesh_output_difference_halved": clock_ratio <= .5,
             "internal_feature_refinement_ratios": max(feature_ratios) <= .4,
             "every_view_beats_zero": all(mean_where(rows, "mse", **candidate, condition=c)
                                         < mean_where(rows, "zero_mse", **candidate, condition=c) for c in EVAL_CONDITIONS),
             "prediction_variance_retained": variance_ratio >= .5,
             "cost_within_double_step_control": cost_ratio <= 1.,
             "cost_within_equally_compiled_control": paired_ratio <= 1.,
             "paired_seed_cost_upper_95_within_budget": cost_upper <= 1.,
             "finite_and_admitted": finite and domain}
    paired = np.asarray([mean_where(rows, "nmse", **candidate, model_seed=seed)
                         - mean_where(rows, "nmse", **reference, model_seed=seed) for seed in SEEDS])
    radius = float(t.ppf(.975, len(paired)-1) * paired.std(ddof=1)/np.sqrt(len(paired)))
    permutations = [float(np.mean(paired*np.asarray(signs))) for signs in itertools.product((-1, 1), repeat=6)]
    uncertainty = {"paired_seed_nmse_differences": paired.tolist(),
                   "seed_variation_t_interval_95": [float(paired.mean()-radius), float(paired.mean()+radius)],
                   "one_sided_seed_signflip_p": float(np.mean(np.asarray(permutations) <= paired.mean()+1e-15)),
                   "scope": "six hidden-seed units; both populations and correlated views averaged within each seed"}
    out.mkdir(parents=True, exist_ok=False)
    write(out / "QUALIFICATION.json", {"all_gates_pass": all(gates.values()), "gates": gates,
        "task_nmse_ratio": task_ratio, "condition_mse_ratios": condition_ratios,
        "archived_id_mse_ratio": archived_id_ratio, "final_mesh_output_ratio": clock_ratio,
        "feature_differences": feature_differences, "feature_refinement_ratios": feature_ratios,
        "prediction_variance_ratio": variance_ratio, "encoder_cost_ratio_to_double_step": cost_ratio,
        "mse_reconstruction_max_error": reconstructed, "uncertainty": uncertainty,
        "paired_native_cost_ratio": paired_ratio, "paired_native_seed_cost_ratios": seed_costs.tolist(),
        "paired_native_log_seed_interval_ratio_95": [float(np.exp(logs.mean()-cost_radius)), cost_upper],
        "backend_receipts": backends,
        "hcsn_superiority_over_other_arms_claimed": False})
    write(out / "ALL_ARMS.json", {"task": summary, "clock_rows": clocks, "encoder_rows": encoders,
                                  "paired_cost_rows": paired_costs})
    write(out / "MANIFEST.json", {"analysis_source_sha256": sha(Path(__file__)),
        "input_manifests": {str(seed): sha(root / f"seed_{seed}" / "MANIFEST.json") for seed in SEEDS},
        "outputs": {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summarize(args.source, args.output)
