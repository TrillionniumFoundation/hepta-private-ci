"""Replay both compiled profiles exactly and measure balanced primary cost."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from native_clock import NativeLegacy, forward, kernel
from probe_mesh import promoted_model
from study_profiles import ARMS, HERE, KEYS, PRIOR, extended_model, one_thread, sha, write
from robust_head import CONDITIONS


def audit(source, candidate, control, out, method):
    one_thread()
    integrate = forward
    if method == "half_euler":
        from positive_half_euler import native_forward as integrate
    for root, seal_name in ((source, "SEAL.json"), (candidate, "SEAL.json"),
                            (control, "MANIFEST.json")):
        sealed = json.loads((root/seal_name).read_text())
        for name, digest in sealed.get("sha256", sealed).items():
            if name != "protocol_sha256" and sha(root/name) != digest:
                raise ValueError("changed completed input: " + name)
    data = np.load(source/"fit_arrays.npz", allow_pickle=False)
    references = {"candidate_native": np.load(candidate/"features.npz", allow_pickle=False),
                  "legacy_native_x2": np.load(control/"features.npz", allow_pickle=False)}
    seed = json.loads((source/"FIT.json").read_text())["hidden_seed"]
    frozen = np.load(PRIOR/"robustness_results/candidates.npz", allow_pickle=False)
    params = {k: frozen[f"{seed}__hidden__{k}"].astype(float) for k in KEYS}
    tables = np.load(HERE.parent/"frozen_tables.npz", allow_pickle=False)
    manifest = json.loads((HERE.parent/"TABLES.json").read_text())
    began = time.perf_counter()
    implementation = kernel()
    out.mkdir(parents=True, exist_ok=False)
    paths = [Path(__file__)] + [HERE/p for p in ("native_clock.py", "clock_kernel.c",
        "positive_taylor.py", "positive_paired.py", "positive_half_euler.py", "NATIVE_KERNEL.md")]
    write(out/"PROTOCOL.json", {"purpose": "same-compiler all-feature replay and primary paired cost",
        "source_sha256": {p.name: sha(p) for p in paths}, "method": method, "model_seed": seed,
        "candidate_seal": sha(candidate/"SEAL.json"), "control_manifest": sha(control/"MANIFEST.json"),
        "all_arms": ARMS, "paired_repeats": 3, "head_fits": 0, "confirmation_accessed": False,
        "build": implementation.receipt})

    def run(profile, arm, dt, x):
        setup_start = time.perf_counter()
        if profile == "candidate_native":
            model = promoted_model(arm, dt, tables, manifest)
            signal = x
        else:
            model = NativeLegacy(extended_model(arm, dt/2, tables, manifest))
            signal = np.repeat(x, 2, axis=1)
        setup_seconds = time.perf_counter()-setup_start
        start = time.perf_counter()
        result = integrate(model, params, signal) if profile == "candidate_native" else model.forward(params, signal)
        elapsed = time.perf_counter()-start
        return result, elapsed, setup_seconds

    rows, costs = [], []
    for arm in ARMS:
        for split in ("train", "validation"):
            for ci, condition in enumerate(CONDITIONS):
                x = data[f"{split}__{condition}__x"].astype(float)
                dt = .0125 if condition == "half_step" else .00625 if condition == "quarter_step" else .025
                for profile in references:
                    result, seconds, setup = run(profile, arm, dt, x)
                    if not np.array_equal(result["features"], references[profile][f"{arm}__{split}"][ci]):
                        raise AssertionError("native forward changed cached feature bits: " + profile + ":" + arm)
                    rows.append({"arm": arm, "split": split, "condition": condition, "profile": profile,
                        "feature_scalars": result["features"].size, "bitwise_equal": True,
                        "encoder_seconds": seconds, "setup_seconds": setup,
                        "mass_error": result["mass_error"], "minimum_state": result["minimum_state"],
                        "sparse_rhs_applications": result.get("explicit_rhs_applications"),
                        "tridiagonal_solves": 0 if profile == "candidate_native" or arm == "tanh" else 2*x.shape[1]})
                if arm != "hcsn":
                    continue
                for repeat in range(3):
                    order = tuple(references) if (ci+repeat+(split=="validation")) % 2 else tuple(reversed(references))
                    for profile in order:
                        result, seconds, setup = run(profile, arm, dt, x)
                        if not np.array_equal(result["features"], references[profile][f"{arm}__{split}"][ci]):
                            raise AssertionError("paired run did not reproduce declared work")
                        costs.append({"split": split, "condition": condition, "repeat": repeat,
                            "order": order, "profile": profile, "seconds": seconds, "setup_seconds": setup})
        print("verified native candidate and native control " + arm, flush=True)
    times = {p: sum(r["seconds"] for r in costs if r["profile"] == p) for p in references}
    write(out/"AUDIT.json", {"rows": rows, "paired_costs": costs, "summed_seconds": times,
        "paired_cost_ratio": times["candidate_native"]/times["legacy_native_x2"],
        "all_features_bitwise_equal": True, "feature_scalars_compared": sum(r["feature_scalars"] for r in rows),
        "encoder_calls": len(rows)+len(costs), "new_fits": 0, "confirmation_accessed": False,
        "total_seconds_including_build": time.perf_counter()-began, "build_seconds": implementation.receipt["build_seconds"]})
    write(out/"MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--method", choices=("paired", "half_euler"), required=True)
    args = parser.parse_args()
    audit(args.source, args.candidate, args.control, args.output, args.method)
