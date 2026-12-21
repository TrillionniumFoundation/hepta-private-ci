"""Exact development-only reanalysis of existing frozen trajectory laws."""

import argparse
import csv
import datetime
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from generation_graph import COSTS, FEE, leaf_quality, nested_value, reconstructed_mass
from risk import certainty_equivalent


ROOT_SHA = "70aa294a237fad53f5062cee12ec84fc6bc060169903730feadd4ea2138f98de"
TARGET_SHA = "dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942"
GAMMAS = (0, 1, 5, 20)
POLICIES = ("initial_dynamic", "actor_only", "generator_only", "joint", "static_T", "initial_static_T")
SEEDS = (1103, 2207, 3301)


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def read_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name] for name in archive.files}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def write_csv(path, records):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--targets", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    check(not args.output.resolve().is_relative_to(args.run.resolve()), "Output must not alter frozen input")
    check(digest(args.run / "MANIFEST.json") == ROOT_SHA, "Run manifest identity changed")
    manifest = json.loads((args.run / "MANIFEST.json").read_text())
    for relative, expected in manifest.items():
        path = args.run / relative
        check(path.resolve().is_relative_to(args.run.resolve()), "Manifest path escapes run")
        check(path.stat().st_size == expected["bytes"] and digest(path) == expected["sha256"], "Altered artifact: " + relative)
    check(digest(args.targets) == TARGET_SHA, "Target identity changed")
    targets = read_arrays(args.targets)
    check(set(targets) == {"target", "label", "id"} and targets["target"].shape == (359, 64), "Wrong development targets")
    identifiers = targets["id"]
    check(len(set(identifiers.tolist())) == 359, "Repeated input identity")
    lookup = {int(identifier): index for index, identifier in enumerate(identifiers)}
    args.output.mkdir(parents=True, exist_ok=False)
    rows, stored, nested_errors, mass_errors, baseline_errors = [], {}, [], [], []
    for seed in SEEDS:
        for policy in POLICIES:
            key = f"{seed}_{policy}"
            directory = args.run / "export" / key
            modes = ("fixed",) if policy in ("static_T", "initial_static_T") else ("stochastic", "greedy")
            values = {(mode, gamma): [] for mode in modes for gamma in GAMMAS}
            means, macs, failures, seen = {mode: [] for mode in modes}, {mode: [] for mode in modes}, {mode: [] for mode in modes}, []
            for batch in sorted(directory.glob("law_*.npz")):
                law = read_arrays(batch)
                check(f"export/{key}/{batch.name}" in manifest, "Unmanifested law")
                positions = np.array([lookup[int(identifier)] for identifier in law["id"]])
                seen.extend(law["id"].tolist())
                quality = leaf_quality(law, targets["target"][positions].astype(np.float64), targets["label"][positions])
                costs = np.full(100, 8992) if modes == ("fixed",) else COSTS
                check(np.array_equal(costs, law["route_macs"]), "Leaf MAC accounting changed")
                rewards = quality - FEE * costs
                for mode in modes:
                    mass = law["mass_" + mode]
                    mass_error = float(np.max(np.abs(mass - reconstructed_mass(law, mode))))
                    check(mass_error < 1e-12, "Independent trajectory factorization disagrees")
                    mass_errors.append(mass_error)
                    means[mode].append(np.sum(mass * quality, axis=-1))
                    macs[mode].append(np.sum(mass * costs, axis=-1))
                    failures[mode].append(np.sum(mass * (quality == 0), axis=-1))
                    for gamma in GAMMAS:
                        flat = certainty_equivalent(mass, rewards, gamma)
                        nested = nested_value(law, quality, mode, gamma)
                        nested_error = float(np.max(np.abs(flat - nested)))
                        check(nested_error < 5e-12, "Flat and nested risk utility disagree")
                        nested_errors.append(nested_error)
                        values[(mode, gamma)].append(flat)
            check(np.array_equal(seen, identifiers), "Incomplete or reordered development input set")
            for mode in modes:
                reference = read_arrays(args.run / "score" / "per_input" / f"{key}_{mode}.npz")
                check(np.array_equal(reference["id"], identifiers), "Affine baseline identity mismatch")
                affine = np.concatenate(values[(mode, 0)])
                baseline_error = float(np.max(np.abs(affine - reference["utility"])))
                check(baseline_error < 5e-12, "Gamma-zero differs from original affine result")
                baseline_errors.append(baseline_error)
                for gamma in GAMMAS:
                    conditional = np.concatenate(values[(mode, gamma)])
                    stored[(seed, policy, mode, gamma)] = conditional
                    pooled = float(certainty_equivalent(np.full(359, 1 / 359), conditional, gamma))
                    rows.append(dict(seed=seed, policy=policy, mode=mode, gamma=gamma, inputs=359,
                        mean_conditional_ce=float(conditional.mean()), pooled_ce=pooled,
                        mean_affine_utility=float(affine.mean()), risk_penalty=float((affine - conditional).mean()),
                        mean_quality=float(np.concatenate(means[mode]).mean()), mean_macs=float(np.concatenate(macs[mode]).mean()),
                        zero_quality_probability=float(np.concatenate(failures[mode]).mean())))
            print(json.dumps(dict(completed=key, modes=modes)), flush=True)
    paired = []
    for seed in SEEDS:
        for mode in ("stochastic", "greedy"):
            for gamma in GAMMAS:
                for baseline in ("actor_only", "generator_only", "static_T"):
                    baseline_mode = "fixed" if baseline == "static_T" else mode
                    delta = stored[(seed, "joint", mode, gamma)] - stored[(seed, baseline, baseline_mode, gamma)]
                    paired.append(dict(seed=seed, mode=mode, gamma=gamma, baseline=baseline,
                        mean_delta=float(delta.mean()), improved=int(np.sum(delta > 1e-12)),
                        worsened=int(np.sum(delta < -1e-12)), unchanged=int(np.sum(np.abs(delta) <= 1e-12))))
    write_csv(args.output / "policies.csv", rows)
    write_csv(args.output / "paired.csv", paired)
    np.savez_compressed(args.output / "per_input.npz", id=identifiers,
        **{"_".join(map(str, key)): value for key, value in stored.items()})
    source = Path(__file__).parent
    result = dict(schema="hepta.ndu.conditional-risk-reanalysis.v1", completed=True, source_reference="48d0160fee7c567fb0593591873050caa9832ff7",
        observed_date="2026-12-21", ended_runtime_clock_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        python=platform.python_version(), numpy=np.__version__, elapsed_seconds=time.monotonic() - started,
        source_sha256={path.name: digest(path) for path in source.glob("*.py")}, protocol_sha256=digest(source / "PROTOCOL.md"),
        run_manifest_sha256=ROOT_SHA, target_sha256=TARGET_SHA, verified_input_files=len(manifest), model_exports=18,
        fitted_arms=12, policy_law_modes=30, risk_levels=list(GAMMAS), rows=len(rows), inputs=359,
        input_risk_evaluations=30 * len(GAMMAS) * 359, max_nested_error=max(nested_errors),
        max_factorization_error=max(mass_errors), max_affine_baseline_error=max(baseline_errors),
        model_executed=False, new_training_performed=False, development_data_previously_used=True,
        target_fed_controller=False, policy_selected=False, hia_execution=False, new_external_validation=False)
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
