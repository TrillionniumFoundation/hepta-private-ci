"""Post-hoc all-five-static-route diagnostic on the fixed confirmation data.

No fitting, policy deployment, reselection, input changes or new sampling.
The registered dynamic/T comparison, archive and primary CI remain unchanged.
The all-row static argmax is explicitly a target-scored retrospective summary.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import time
import types
import zipfile

import numpy as np

SOURCE_REF = "d215b4eb4595fc53379b8e3577704c262d8c8871"
PREFIX = "research/ndu_continuation_20261223"
ARCHIVE_SHA = "fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264"
ARCHIVE_BYTES = 9221712
PROTOCOL_SHA = "d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611"
POLICY_SHA = "a1ccf6576e3d567011dc6e548fb4a6363bbba66de840072103fa2c5b12416b8b"
SEEDS = (1103, 2207, 3301)
ROUTES = ("", "T", "TI", "I", "IT")
METRICS = ("quality", "accuracy", "pixel_error", "macs", "utility")
BATCH_SIZE, COUNT, FEE = 128, 3823, 0.000005


def digest(value):
    return hashlib.sha256(value).hexdigest()


def file_sha(path):
    return digest(Path(path).read_bytes())


def read_json(path):
    return json.loads(Path(path).read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def validate_payload(archive_path, payload):
    raw = archive_path.read_bytes()
    if len(raw) != ARCHIVE_BYTES or digest(raw) != ARCHIVE_SHA:
        raise ValueError("Confirmation archive differs from its retained identity")
    manifest = read_json(payload / "FILE_MANIFEST.json")
    expected_names = set(manifest["files"]) | {"FILE_MANIFEST.json"}
    with zipfile.ZipFile(archive_path) as archive:
        if len(archive.namelist()) != len(expected_names) or set(archive.namelist()) != expected_names:
            raise ValueError("Archive membership differs from the retained manifest")
        if archive.testzip() is not None:
            raise ValueError("Archive CRC failed")
        for name in sorted(expected_names):
            path = payload / name
            if Path(name).is_absolute() or ".." in Path(name).parts or not path.resolve().is_relative_to(payload):
                raise ValueError("Unsafe or escaping payload member")
            data = path.read_bytes()
            if data != archive.read(name):
                raise ValueError("Verified extraction differs from the archive")
            if name != "FILE_MANIFEST.json":
                expected = manifest["files"][name]
                if len(data) != expected["bytes"] or digest(data) != expected["sha256"]:
                    raise ValueError("Payload file differs from the manifest")
    completion = read_json(payload / "completion.json")
    relation = read_json(payload / "SOURCE_RELATION_PASSED.json")
    if (completion["status"] != "evaluation_completed" or completion["all_rows"] != COUNT
            or not completion["source_relation_passed"] or relation["matched_rows"] != 1797
            or relation["status"] != "exact_row_identity_passed"):
        raise ValueError("The retained confirmation did not pass its source/population gates")
    return len(expected_names)


def frozen_modules(repo, payload):
    protocol_path = payload / "source/confirmation/PROTOCOL.json"
    if file_sha(protocol_path) != PROTOCOL_SHA:
        raise ValueError("The confirmation protocol identity changed")
    protocol = read_json(protocol_path)
    sources, modules = {}, {}
    for name, expected in protocol["provenance"]["v2_source_sha256"].items():
        raw = subprocess.run(["git", "-C", str(repo), "show", f"{SOURCE_REF}:{PREFIX}/{name}"],
                             capture_output=True, check=True).stdout
        if digest(raw) != expected or (payload / "source" / name).read_bytes() != raw:
            raise ValueError("Archived source differs from the fixed public V2 commit")
        sources[name] = expected
        if name in ("numpy_model.py", "fit_policy.py"):
            module = types.ModuleType(name[:-3])
            module.__file__ = f"git:{SOURCE_REF}:{PREFIX}/{name}"
            exec(compile(raw, module.__file__, "exec"), module.__dict__)
            modules[name] = module
    return protocol, sources, modules["numpy_model.py"], modules["fit_policy.py"]


def deltas(dynamic, reference):
    change = {key: dynamic[key] - reference[key] for key in METRICS}
    change["linear_cost_identity_residual"] = change["utility"] - (change["quality"] - FEE * change["macs"])
    change["fixed_policy_quality_nonworse_and_registered_macs_nonhigher"] = (
        change["quality"] >= 0 and change["macs"] <= 0)
    change["strict_quality_gain"] = change["quality"] > 0
    change["strict_registered_mac_reduction"] = change["macs"] < 0
    return change


def run(archive_path, payload, output, repo):
    started = time.perf_counter()
    archive_path, payload, output, repo = map(Path, (archive_path, payload, output, repo))
    payload = payload.resolve()
    if output.exists() or output.resolve().is_relative_to(payload):
        raise ValueError("Use a new output outside the immutable confirmation payload")
    member_count = validate_payload(archive_path, payload)
    protocol, sources, model, fit = frozen_modules(repo, payload)
    selection = payload / "v2_selection"
    seal = read_json(selection / "SELECTION_FIXED_BEFORE_TEST.json")
    if file_sha(selection / "policies.json") != POLICY_SHA or seal["policies_sha256"] != POLICY_SHA:
        raise ValueError("The original selected V2 policies changed")
    if file_sha(selection / "training_split.json") != seal["training_split_sha256"]:
        raise ValueError("The original training split changed")
    choices = read_json(selection / "policies.json")
    data = arrays(payload / "confirmation_inputs.npz")
    saved = arrays(payload / "exact_per_input.npz")
    if (not np.array_equal(data["official_tra_row_id"], np.arange(COUNT))
            or not np.array_equal(saved["official_tra_row_id"], data["official_tra_row_id"])
            or not np.array_equal(saved["generator_seed"], SEEDS)
            or data["x"].shape != (COUNT, 128) or data["clean_target"].shape != (COUNT, 64)
            or any(saved[key].shape != (3, 2, COUNT) for key in METRICS)):
        raise ValueError("The fixed population or registered array axes changed")
    primary = read_json(payload / "results.json")
    per_seed, maximum_replay_error = {}, 0.0
    for seed_index, seed in enumerate(SEEDS):
        selected = choices[str(seed)]
        old_route = selected["static_route"]
        if old_route not in ROUTES:
            raise ValueError("Invalid originally selected static route")
        checkpoint_name = f"run/training/seed_{seed}/joint.npz"
        checkpoint = payload / "old_bundle" / checkpoint_name
        expected = protocol["provenance"]["old_bundle_files_sha256"][checkpoint_name]
        if file_sha(checkpoint) != expected or expected != selected["checkpoint_sha256"]:
            raise ValueError("The frozen generator identity changed")
        weights = model.load_weights(checkpoint)
        names = [route or "STOP" for route in ROUTES] + ["frozen_dynamic"]
        totals = {name: {key: 0.0 for key in METRICS} for name in names}
        replay_errors = {mode: {key: 0.0 for key in METRICS} for mode in ("dynamic", "old_static")}
        for start in range(0, COUNT, BATCH_SIZE):
            end = min(start + BATCH_SIZE, COUNT)
            target, label = data["clean_target"][start:end], data["label"][start:end]
            tree = model.build_tree(weights, data["x"][start:end], width=100)
            reward = model.quality(tree, target, label)
            for route in list(ROUTES) + [None]:
                kwargs = {"policy": selected["policies"]["100"]} if route is None else {"static_route": route}
                rows, _ = fit.metrics(tree, reward, target, label, **kwargs)
                name = "frozen_dynamic" if route is None else route or "STOP"
                for key in METRICS:
                    if not np.isfinite(rows[key]).all():
                        raise ArithmeticError("Nonfinite route evaluation")
                    totals[name][key] += float(rows[key].sum(dtype=np.float64))
                if route is None or route == old_route:
                    mode, axis = ("dynamic", 0) if route is None else ("old_static", 1)
                    for key in METRICS:
                        error = float(np.max(np.abs(rows[key] - saved[key][seed_index, axis, start:end])))
                        replay_errors[mode][key] = max(replay_errors[mode][key], error)
        means = {name: {key: total / COUNT for key, total in record.items()} for name, record in totals.items()}
        route_best = max(ROUTES, key=lambda route: means[route or "STOP"]["utility"])
        max_error = max(value for row in replay_errors.values() for value in row.values())
        maximum_replay_error = max(maximum_replay_error, max_error)
        # Costs are sums of float32 masses times integer MACs, so their cross-
        # runtime tolerance differs from bounded quality/utility tolerances.
        if any(value > (0.02 if key == "macs" else 2e-6)
               for row in replay_errors.values() for key, value in row.items()):
            raise ArithmeticError("Frozen dynamic or original static replay differs materially")
        dynamic = means.pop("frozen_dynamic")
        per_seed[str(seed)] = {"checkpoint_sha256": expected, "all_row_count": COUNT,
            "static_routes": means, "frozen_dynamic": dynamic,
            "old_validation_selected_route": old_route or "STOP",
            "dynamic_minus_T": deltas(dynamic, means["T"]),
            "dynamic_minus_old_selected_static": deltas(dynamic, means[old_route or "STOP"]),
            "posthoc_all_row_static_argmax": route_best or "STOP",
            "dynamic_minus_posthoc_best_static": deltas(dynamic, means[route_best or "STOP"]),
            "original_saved_metrics_maximum_absolute_replay_error": replay_errors}
    average = lambda records: {key: float(np.mean([r[key] for r in records])) for key in METRICS}
    static = {route or "STOP": average([r["static_routes"][route or "STOP"] for r in per_seed.values()])
              for route in ROUTES}
    dynamic = average([r["frozen_dynamic"] for r in per_seed.values()])
    best = max(static, key=lambda name: static[name]["utility"])
    seedwise_best = average([r["static_routes"][r["posthoc_all_row_static_argmax"]] for r in per_seed.values()])
    result = {"schema": "hepta.ndu.confirmation.posthoc-five-static-routes.v1", "status": "completed",
        "archive_sha256": ARCHIVE_SHA, "archive_bytes": ARCHIVE_BYTES, "verified_archive_members": member_count,
        "source_ref": SOURCE_REF, "source_sha256": sources, "script_sha256": file_sha(__file__),
        "protocol_sha256": PROTOCOL_SHA, "policy_sha256": POLICY_SHA,
        "input_sha256": file_sha(payload / "confirmation_inputs.npz"), "count": COUNT,
        "seeds": list(SEEDS), "batch_size": BATCH_SIZE, "fee_per_registered_mac": FEE,
        "per_seed": per_seed, "mean_static_routes": static, "mean_frozen_dynamic": dynamic,
        "mean_dynamic_minus_T": deltas(dynamic, static["T"]),
        "posthoc_common_static_argmax": best,
        "mean_dynamic_minus_posthoc_common_best": deltas(dynamic, static[best]),
        "mean_dynamic_minus_posthoc_seedwise_best": deltas(dynamic, seedwise_best),
        "registered_primary_unchanged": {"primary_mean_gap": primary["primary_mean_gap"],
            "primary_per_seed_gap": primary["primary_per_seed_gap"],
            "paired_image_bootstrap_95": primary["paired_image_bootstrap_95"],
            "results_sha256": file_sha(payload / "results.json")},
        "training_or_policy_reselection_performed": False, "deployment_changed": False,
        "posthoc_static_route_ranking_performed": True,
        "new_random_sampling": False, "primary_protocol_archive_or_ci_modified": False,
        "target_informed_per_input_oracle_computed": False,
        "scope": "Post-hoc target-scored means of all five fixed routes on every registered confirmation row; not a new policy, primary endpoint or confirmatory CI.",
        "price_interpretation": "For these fixed policies and this fixed population only, DeltaU(lambda)=DeltaQ-lambda*DeltaMAC. If DeltaQ>=0 and DeltaMAC<=0, the comparison is weakly nonnegative for nonnegative linear registered-MAC prices. No full-cost, wall-time, energy or all-policy/all-price optimality claim follows.",
        "python": platform.python_version(), "numpy": np.__version__,
        "wall_seconds": time.perf_counter() - started}
    if file_sha(archive_path) != ARCHIVE_SHA:
        raise RuntimeError("The original archive changed during the diagnostic")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    return {"output_name": output.name, "mean_dynamic_minus_T": result["mean_dynamic_minus_T"],
            "posthoc_common_static_argmax": best, "per_seed_argmax": {
                seed: row["posthoc_all_row_static_argmax"] for seed, row in per_seed.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--payload", type=Path, required=True, help="Previously verified archive extraction")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    print(json.dumps(run(args.archive, args.payload, args.output, args.repo), sort_keys=True))
