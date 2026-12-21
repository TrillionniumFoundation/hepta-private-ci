"""Native selection on F32-rounded actor logits during real F64 generation.

Only the selector is native HIA. Targets are never opened. Actor logits are
policy scores, not a claim of optimal continuation values or global control.
"""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
import time

import numpy as np

import single_path as executor
from frozen_generator import FrozenGenerator
from run_single_path import checked_rollout, execution_sources, verify_files
from run_train import SOURCE, SEEDS, checkpoint, read_npz, sha, sources, write_json, write_npz

SIGNED = SOURCE.parent / "hia_signed_scores_20261220"
sys.path.insert(0, str(SIGNED))
from signed_scores import ELF_SHA256, NativeF32Selector

ARMS = ("confidence", "state", "blind")


def profile_sources():
    return execution_sources() | {name: sha(SOURCE / name) for name in
                                  ("hia_preconditioned_profile.py", "HIA_PRECONDITIONED_PROTOCOL.md")} | {
        "signed_scores.py": sha(SIGNED / "signed_scores.py")}


class SelectionBridge:
    """A private module namespace proxy; it never changes the global NumPy module."""

    def __init__(self, selector):
        self.selector, self.state, self.pending, self.events = selector, None, None, []

    def __getattr__(self, name):
        return getattr(np, name)

    def where(self, condition, logits, alternative):
        if self.state is None or self.pending is not None:
            raise RuntimeError("Unmatched actor decision boundary")
        used, spent, actor_macs = self.state
        if actor_macs != 288 or np.asarray(logits).shape != (1, 3) or alternative != -np.inf:
            raise ValueError("Unexpected actor ABI")
        budget = 18000 - spent - 288
        costs = [0, 3200 + (0 if used[1] else 288), 4928 + (0 if used[0] else 288)]
        legal = [True, not used[0] and costs[1] <= budget, not used[1] and costs[2] <= budget]
        if budget < 0 or list(condition) != legal or not np.isfinite(logits).all():
            raise ValueError("Actor logits or independent legal budget mismatch")
        self.pending = dict(used=list(used), spent=spent, budget=budget, costs=costs,
                            legal=legal, mask=sum(1 << i for i in range(3) if legal[i]),
                            logits_f64=logits[0].tolist())
        return np.where(condition, logits, alternative)

    def argmax(self, probabilities):
        begin = time.perf_counter_ns()
        event = self.pending
        if event is None or np.asarray(probabilities).shape != (3,):
            raise RuntimeError("No observed actor logits for native choice")
        indices = [i for i in range(3) if event["legal"][i]]
        converted_at = time.perf_counter_ns()
        with np.errstate(over="raise", invalid="raise"):
            rounded = np.asarray(event["logits_f64"], dtype=np.float64).astype(np.float32)
        scores = [float(value) for value in rounded]
        if not np.isfinite(rounded).all():
            raise FloatingPointError("Actor logits overflowed finite F32")
        event["conversion_ns"] = time.perf_counter_ns() - converted_at
        called_at = time.perf_counter_ns()
        action = self.selector.choose(scores, event["costs"], event["budget"], event["mask"])
        event["selector_ffi_ns"] = time.perf_counter_ns() - called_at
        reference32 = max(indices, key=lambda i: (scores[i], -i))
        reference64 = int(np.argmax(probabilities))
        values = event["logits_f64"]
        ordered = sorted((values[i] for i in indices), reverse=True)
        gap = ordered[0] - ordered[1] if len(ordered) > 1 else None
        error = max(abs(scores[i] - values[i]) for i in indices)
        event.update(logits_f32=scores, native_action=action, f32_reference_argmax=reference32,
                     f64_probability_argmax=reference64,
                     f64_logit_argmax=max(indices, key=lambda i: (values[i], -i)),
                     f64_score_gap=gap, max_abs_rounding_error=error,
                     gap_exceeds_two_rounding_errors=gap is None or gap > 2 * error,
                     matches_f32=action == reference32, matches_f64=action == reference64,
                     control_bridge_ns=time.perf_counter_ns() - begin)
        self.events.append(event)
        self.pending = None
        if action != reference32 or action not in indices:
            raise RuntimeError("Native selector disagrees with the finite F32 reference")
        return action


def native_path(generator, x, actor, arm, random_seed, bridge):
    original_namespace, original_features = executor.np, generator.features
    def observed_features(context, probabilities, token, used, spent, actor_macs):
        bridge.state = (used, spent, actor_macs)
        return original_features(context, probabilities, token, used, spent, actor_macs)
    start = time.perf_counter_ns()
    generator.features, executor.np = observed_features, bridge
    try:
        result = checked_rollout(generator, x, actor, arm, random_seed, True, None)
    finally:
        executor.np, generator.features = original_namespace, original_features
    if bridge.pending is not None or len(bridge.events) != len(result["trace"]):
        raise RuntimeError("Native selection events do not match actual path decisions")
    if any(event["native_action"] != decision["action"] for event, decision in zip(bridge.events, result["trace"])):
        raise RuntimeError("Native action did not drive the generated path")
    result.update(native_selection=bridge.events, path_wall_ns=time.perf_counter_ns() - start,
                  native_drives_actual_path=True)
    return result


def run(args, out):
    bundle, trained, reference = map(Path, (args.bundle, args.training, args.reference))
    fixed = profile_sources()
    training = json.loads((trained / "manifest.json").read_text())
    prior = json.loads((reference / "manifest.json").read_text())
    if (training["schema"] != "hepta.low-cost.preconditioned.training.v1"
            or training["source_sha256"] != sources()
            or prior["schema"] != "hepta.low-cost.single-path.export.v1"
            or prior["source_sha256"] != execution_sources()
            or prior["training_manifest_sha256"] != sha(trained / "manifest.json")
            or prior["evaluation_targets_read"] is not False
            or prior["terminal_tree_enumerated"] is not False
            or prior["split"] != "test"):
        raise ValueError("Frozen training or F64 reference identity mismatch")
    verify_files(trained, training)
    verify_files(reference, prior)
    for name, digest in training["preconditioned_source_sha256"].items():
        if sha(SOURCE / "preconditioned" / name) != digest:
            raise ValueError("Preconditioned training source changed")
    if sha(reference / "selection.json") != prior["selection_sha256"]:
        raise ValueError("Frozen selection changed")
    selected = json.loads((reference / "selection.json").read_text())
    if (selected["schema"] != "hepta.low-cost.selection.v1" or selected["split"] != "validation"
            or selected["source_sha256"] != sources()
            or selected["training_manifest_sha256"] != sha(trained / "manifest.json")):
        raise ValueError("Frozen validation selection does not match training")
    input_path = bundle / "data/test_inputs.npz"
    data = read_npz(input_path)
    if (sha(input_path) != prior["inputs_sha256"] or set(data) != {"x", "id"}
            or data["x"].shape != (360, 128) or data["id"].shape != (360,)
            or data["id"].dtype != np.int64 or (data["id"] < 0).any()
            or np.unique(data["id"]).size != 360):
        raise ValueError("Expected the same 360 observed test inputs")
    selector = NativeF32Selector()
    summary = dict(schema="hepta.ndu.preconditioned-hia-profile.v1", passed=False, policies={},
                   training_manifest_sha256=sha(trained / "manifest.json"),
                   reference_manifest_sha256=sha(reference / "manifest.json"),
                   inputs_sha256=sha(input_path), source_sha256=fixed, elf_sha256=ELF_SHA256,
                   targets_read=False, terminal_tree_enumerated=False, native_neural_layers=False,
                   numpy_version=np.__version__, profile="F64 generator and actor; explicit F32 actor-logit ranking in HIA",
                   wall_scope="control_bridge_ns includes conversion_ns and selector_ffi_ns; path_wall_ns includes all bridge work; no speedup comparison")
    failures = f32_mismatches = f64_mismatches = 0
    for seed in SEEDS:
        path = checkpoint(bundle, seed)
        if sha(path) != training["seeds"][str(seed)]["checkpoint_sha256"]:
            raise ValueError("Generator checkpoint changed")
        generator = FrozenGenerator(path)
        for arm in ARMS:
            if selected["choices"][str(seed)][arm] != arm + "_greedy":
                raise ValueError("This fixed profile requires the selected greedy policy")
            weights = read_npz(trained / f"{seed}_{arm}.npz")
            baseline = read_npz(reference / f"{seed}_{arm}.npz")
            if not np.array_equal(baseline["id"], data["id"]):
                raise ValueError("F64 reference identifier mismatch")
            arrays = {key: [] for key in ("id", "token", "image", "macs", "route", "forced_stop")}
            routes, actions, differences, wall = Counter(), Counter(), Counter(), Counter()
            policy_failures = states = 0
            with (out / f"{seed}_{arm}.jsonl.gz").open("xb") as raw:
                with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as trace:
                    for index, sample_id in enumerate(data["id"]):
                        bridge = SelectionBridge(selector)
                        draw_seed = int(np.random.SeedSequence([20261220, seed, int(sample_id)]).
                                        generate_state(1, dtype=np.uint64)[0])
                        record = dict(id=int(sample_id), seed=seed, arm=arm, random_seed=str(draw_seed))
                        try:
                            result = native_path(generator, data["x"][index:index + 1],
                                                 (weights["weight"], weights["bias"]), arm, draw_seed, bridge)
                            matches = {key: bool(np.array_equal(result[key], baseline[key][index]))
                                       for key in ("token", "image", "macs", "route", "forced_stop")}
                            for key, match in matches.items():
                                differences[key] += int(not match)
                            for key in arrays:
                                arrays[key].append(int(sample_id) if key == "id" else result[key])
                            routes[result["route"] or "STOP"] += 1
                            wall["path_wall_ns"] += result["path_wall_ns"]
                            result["image"] = result["image"].tolist()
                            record.update(status="completed", f64_payload_matches=matches, **result)
                        except Exception as error:
                            policy_failures += 1
                            record.update(status="failed", error_type=type(error).__name__, error=str(error),
                                          native_selection=bridge.events, pending_selection=bridge.pending)
                        for event in bridge.events:
                            states += 1
                            f32_mismatches += int(not event["matches_f32"])
                            f64_mismatches += int(not event["matches_f64"])
                            actions[str(event["native_action"])] += 1
                            for key in ("conversion_ns", "selector_ffi_ns", "control_bridge_ns"):
                                wall[key] += event[key]
                        trace.write((json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode())
            write_npz(out / f"{seed}_{arm}.npz", **{key: np.asarray(value) for key, value in arrays.items()})
            failures += policy_failures
            summary["policies"][f"{seed}_{arm}"] = dict(attempted_paths=360, completed_paths=len(arrays["id"]),
                failed_paths=policy_failures, native_states=states, routes=dict(routes), actions=dict(actions),
                f64_payload_mismatches=dict(differences), wall_ns=dict(wall),
                actor_sha256=sha(trained / f"{seed}_{arm}.npz"), checkpoint_sha256=sha(path))
    if fixed != profile_sources():
        raise ValueError("Source changed during native profiling")
    summary.update(attempted_paths=3240, failed_paths=failures, native_calls=selector.native_calls,
                   f32_reference_mismatches=f32_mismatches, f64_local_greedy_mismatches=f64_mismatches,
                   passed=failures == 0 and f32_mismatches == 0,
                   f64_payload_equivalence_observed=failures == 0 and all(
                       not any(row["f64_payload_mismatches"].values()) for row in summary["policies"].values()))
    summary["files"] = {path.name: sha(path) for path in sorted(out.iterdir()) if path.is_file()}
    write_json(out / "report.json", summary)
    print(json.dumps({key: summary[key] for key in
                      ("passed", "attempted_paths", "failed_paths", "native_calls", "f32_reference_mismatches",
                       "f64_local_greedy_mismatches", "f64_payload_equivalence_observed")}))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "training", "reference", "output"):
        parser.add_argument("--" + name, required=True)
    arguments = parser.parse_args()
    destination = Path(arguments.output)
    destination.mkdir(parents=True, exist_ok=False)
    try:
        exit_code = run(arguments, destination)
    except Exception as error:
        write_json(destination / "failure.json", dict(error_type=type(error).__name__, error=str(error),
                   source_sha256=profile_sources(), targets_read=False, retry_performed=False))
        raise
    raise SystemExit(exit_code)
