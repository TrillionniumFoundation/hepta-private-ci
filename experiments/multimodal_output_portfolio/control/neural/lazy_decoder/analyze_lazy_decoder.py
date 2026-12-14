#!/usr/bin/env python3
"""Independent NumPy replay of final-only lazy-decoder evidence; no model execution."""
import argparse
import hashlib
import itertools
import json
import traceback
from pathlib import Path

import numpy as np
from checkpoint_numpy import load_checkpoint, state_hash

READER_SHA = "b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5"
RUNNER_SHA = "1b87248cfd05ddfb271f4d6e5ee9ebb34f1e85243d9efba9add3fa46febc5670"
PROTOCOL_SHA = "d4319556850d80af83cc9b5bbbe3f2d0d5b35642250163d22ae7ce6fa8ad5c67"
V2_RESULT = "457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365"
V2_MANIFEST = "e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c"
KAPPA, HEADS, ACTIONS = .01 / 18336, np.asarray([1056, 1056, 1152, 2880]), np.asarray([3504, 3504, 3600, 5328])
PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
METHODS = ("none", "fixed", "text_open", "all_open", "text_feedback")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact(left, right, label):
    try:
        equal = np.array_equal(left, right)
    except ValueError:
        equal = left == right
    if not equal:
        raise AssertionError(label)


def close(left, right, tolerance, label):
    difference = np.abs(np.asarray(left, dtype="float64") - np.asarray(right, dtype="float64"))
    maximum = float(difference.max(initial=0))
    if not np.isfinite(maximum) or maximum > tolerance:
        raise AssertionError(label + ": " + str(maximum))
    return maximum


def checked_members(folder, expected_manifest=None):
    manifest = folder / "artifact-manifest.json"
    if expected_manifest and sha(manifest) != expected_manifest:
        raise AssertionError("manifest identity")
    entries = json.loads(manifest.read_text())["files"]
    names = [row["path"] for row in entries]
    if len(names) != len(set(names)) or any(Path(name).name != name for name in names):
        raise AssertionError("manifest path coverage")
    return {row["path"]: row for row in entries}


def bind(folder, name, members):
    p = folder / name
    if name not in members or p.stat().st_size != members[name]["bytes"] or sha(p) != members[name]["sha256"]:
        raise AssertionError("member binding: " + name)
    return p


def losses_and_utility(prediction, target):
    x = prediction.astype("float64")
    y = target.astype("float64")
    if x.ndim == 3:
        y = y[:, None, :]
    logits = x[..., :32].reshape(x.shape[:-1] + (4, 8))
    labels = y[..., :32].reshape(y.shape[:-1] + (4, 8))
    shift = logits.max(-1, keepdims=True)
    logsum = np.log(np.exp(logits - shift).sum(-1)) + shift[..., 0]
    text = (logsum - np.sum(labels * logits, -1)).mean(-1) / np.log(8.)
    values = [text]
    for m, (start, stop) in enumerate(((32, 64), (64, 100), (100, 208)), 1):
        values.append(np.square(x[..., start:stop] - y[..., start:stop]).mean(-1) / (1. if m == 1 else .25))
    loss = np.stack(values, -1)
    quality = np.exp(-loss)
    return loss, .55 * quality.mean(-1) + .45 * quality.prod(-1)


def affine(features, scores, parameters, binary):
    x = (features.astype("float64") - parameters["mean"]) / parameters["scale"]
    weight, bias = parameters["linear.weight"].astype("float64"), parameters["linear.bias"].astype("float64")
    predicted = x @ weight.T + bias
    absolute = np.abs(x) @ np.abs(weight).T + np.abs(bias)
    tolerance = 2e-5 + 16 * (x.shape[1] + 4) / 2 ** 24 * (1 + absolute)
    if not np.isfinite(predicted).all() or np.any(np.abs(predicted - scores) > tolerance):
        raise AssertionError("independent affine replay")
    observed_action = scores[:, 0] > 0 if binary else scores.argmax(1)
    replayed_action = predicted[:, 0] > 0 if binary else predicted.argmax(1)
    return {"rows": len(x), "maximum_score_error": float(np.abs(predicted - scores).max(initial=0)),
            "float64_argmax_disagreements": int((observed_action != replayed_action).sum())}


def policy(raw, kind, fixed):
    n = len(raw["traces"])
    if kind in ("none", "fixed"):
        paths = [PATHS[0 if kind == "none" else fixed]] * n
        query = np.zeros(n, dtype="int64")
    elif kind in ("text_open", "all_open"):
        ids = raw["scores"].argmax(1)
        choices = [0, 1, 5] if kind == "text_open" else list(range(21))
        paths = [PATHS[choices[i]] for i in ids]
        query = np.full(n, 180 if kind == "text_open" else 1260, dtype="int64")
    else:
        first = raw["scores_0"][:, 0] > 0
        repeated = first & (raw["scores_1"][:, 0] > 0)
        exact(raw["queried_0"], np.ones(n, dtype="bool"), "root query coverage")
        exact(raw["queried_1"], first, "terminal query coverage")
        paths = [(0,) * (int(a) + int(b)) for a, b in zip(first, repeated)]
        query = 60 + 72 * first.astype("int64")
    trace = np.asarray([list(p) + [-1] * (2 - len(p)) for p in paths], dtype="int64")
    exact(raw["traces"], trace, "stored traces vs raw-score argmax")
    exact(raw["path_id"], [PATHS.index(p) for p in paths], "path identities")
    exact(raw["query_mac"], query, "query MAC")
    virtual = np.full((n, 4), 10368, dtype="int64")
    physical = np.full((n, 4), 4224, dtype="int64")
    for depth in range(2):
        fees = np.zeros(n, dtype="int64")
        if depth == 0:
            fees[:] = 60 if kind == "text_feedback" else 180 if kind == "text_open" else 1260 if kind == "all_open" else 0
        elif kind == "text_feedback":
            fees = 72 * (trace[:, 0] >= 0)
        for i, path in enumerate(paths):
            action = path[depth] if len(path) > depth else -1
            virtual[i, depth + 1] = virtual[i, depth] + fees[i] + (int(ACTIONS[action]) if action >= 0 else 0)
            physical[i, depth + 1] = physical[i, depth] + fees[i] + (2448 if action >= 0 else 0)
    virtual[:, 3], physical[:, 3] = virtual[:, 2], physical[:, 2] + 6144
    reserve = np.broadcast_to([6144, 6144, 6144, 0], (n, 4))
    exact(raw["mac"], virtual[:, -1], "unchanged virtual final MAC")
    if np.any(physical + reserve > virtual) or np.any(virtual > 25184):
        raise AssertionError("reserve/hard budget")
    groups = sum(bool(np.any(trace[:, t] == m)) for t in range(2) for m in range(4))
    qcalls = int(kind in ("text_open", "all_open", "text_feedback")) + int(kind == "text_feedback" and bool(np.any(trace[:, 0] >= 0)))
    return virtual, physical, reserve, 18 + 9 * groups + qcalls, 10 + 7 * groups + qcalls


def meter_check(log, mac, calls, head_mac, head_calls):
    exact(log["forward_dense_macs"], mac, "phase Linear MAC")
    exact(log["linear_calls"], calls, "phase Linear calls")
    exact(log["head_macs"], head_mac, "phase head MAC")
    exact(log["head_calls"], head_calls, "phase head calls")
    if log["seconds"] < 0 or log["rng_unchanged"] is not True:
        raise AssertionError("invalid phase duration/RNG receipt")


def audit(args):
    folder, prior = Path(args.result_directory), Path(args.v2_results)
    if sha(Path(__file__).with_name("checkpoint_numpy.py")) != READER_SHA:
        raise AssertionError("reader source binding")
    if sha(args.source) != RUNNER_SHA or sha(args.protocol) != PROTOCOL_SHA:
        raise AssertionError("frozen implementation/protocol binding")
    if sha(folder / "result.json") != args.expected_result_sha:
        raise AssertionError("provider result receipt")
    result = json.loads((folder / "result.json").read_text())
    if result["protocol"] != "lazy-decoder-final-only-v1" or not result["complete"] or not result["invariants_passed"]:
        raise AssertionError("experiment not complete/passed")
    if result["source_sha256"] != RUNNER_SHA or result["protocol_sha256"] != PROTOCOL_SHA:
        raise AssertionError("result source identities")
    if result["splits"] != {"iid": [64, 960101, False], "ood": [64, 960202, True]} or result["training_steps"] != 0 or result["new_route_selection"] or result["old_sealed_data_opened"]:
        raise AssertionError("prospective data/control contract")
    exact(result["paths"], [list(p) for p in PATHS], "path order")
    exact(result["methods"], list(METHODS), "policy coverage")
    exact(result["head_macs"], HEADS, "head cost constants")
    exact(result["old_action_macs"], ACTIONS, "action cost constants")
    members = checked_members(folder)
    if len(members) != 25:
        raise AssertionError("complete artifact count")
    for name in members:
        bind(folder, name, members)
    if sha(prior / "result.json") != V2_RESULT:
        raise AssertionError("v2 input result")
    prior_members = checked_members(prior, V2_MANIFEST)
    control = json.loads((prior / "result.json").read_text())
    old_rows = {(r["seed"], r["mode"], r["arm"]): r for r in control["runs"]}
    if sorted((r["seed"], r["mode"], r["arm"]) for r in result["runs"]) != sorted(old_rows):
        raise AssertionError("twelve-model coverage")
    totals = {"manifest_files": 25, "tree_path_pairs": 0, "cold_policy_pairs": 0,
              "decoded_portfolios_recomputed": 0, "affine_score_queries": 0,
              "float64_argmax_disagreements": 0, "phase_hook_checks": 0,
              "maximum_output_difference": 0., "maximum_utility_difference": 0.}
    rows = []
    used = {"result.json"}
    for record in result["runs"]:
        identity = tuple(record[k] for k in ("seed", "mode", "arm"))
        old = old_rows[identity]
        if record["frozen_generator_sha256"] != old["frozen_generator_sha256"] or record["fixed_path_id"] != old["fixed_path_id"] or record["selected_method"] != old["selected_method"]:
            raise AssertionError("frozen model/selector changed")
        name = f"controllers_{identity[0]}_{identity[1]}_{identity[2]}.pt"
        cp = load_checkpoint(bind(prior, name, prior_members))
        for key, value in cp["policies"].items():
            if state_hash(value) != old["learned_controller_hashes"][key] or state_hash(value) != record["controller_tensor_hashes"][key]:
                raise AssertionError("controller tensor binding")
        row = {"seed": identity[0], "mode": identity[1], "arm": identity[2], "evaluation": {}}
        global_mac = global_calls = 0
        global_heads, global_head_calls = np.zeros(4, dtype="int64"), np.zeros(4, dtype="int64")
        for split in ("iid", "ood"):
            summary = record["evaluation"][split]
            name = summary["evidence_file"]
            path = bind(folder, name, members)
            if sha(path) != summary["evidence_sha256"] or path.stat().st_size != summary["evidence_bytes"]:
                raise AssertionError("evidence report binding")
            used.add(name)
            with np.load(path, allow_pickle=False) as archive:
                ev = {key: archive[key] for key in archive.files}
            n = len(ev["target_0"])
            if n != 64:
                raise AssertionError("request count")
            target = np.concatenate([ev[f"target_{m}"] for m in range(4)], 1)
            tree = summary["tree"]
            phases = [tree["eager_execution"], tree["lazy_latent_execution"], tree["lazy_emission_execution"]]
            meter_check(phases[0], n * 90048, 198, n * 6 * HEADS, [12] * 4)
            meter_check(phases[1], n * 53184, 150, [0] * 4, [0] * 4)
            meter_check(phases[2], n * 129024, 168, n * 21 * HEADS, [42] * 4)
            exact(ev["tree_eager__state"], ev["tree_lazy__state"], "all21 latent invariance")
            close(ev["tree_eager__output"], ev["tree_lazy__output"], 3e-6, "all21 output invariance")
            close(ev["tree_eager__utility"], ev["tree_lazy__utility"], 3e-6, "all21 utility invariance")
            exact(ev["tree__virtual_mac"], [10368 + sum(ACTIONS[m] for m in p) for p in PATHS], "all21 virtual cost")
            exact(ev["tree__physical_mac"], [10368 + 2448 * len(p) for p in PATHS], "all21 physical cost")
            for label in ("eager", "lazy"):
                losses, utility = losses_and_utility(ev[f"tree_{label}__output"], target)
                close(ev[f"tree_{label}__losses"], losses, 3e-6, "all21 full output loss reconstruction")
                close(ev[f"tree_{label}__utility"], utility, 3e-6, "all21 full output utility reconstruction")
                totals["decoded_portfolios_recomputed"] += n * 21
            totals["tree_path_pairs"] += n * 21
            outcomes = {}
            for kind in METHODS:
                pair, derived = {}, {}
                for label in ("eager", "lazy"):
                    prefix = kind + "__" + label + "__"
                    raw = {k.removeprefix(prefix): value for k, value in ev.items() if k.startswith(prefix)}
                    pair[label] = raw
                    virtual, physical, reserve, eager_calls, lazy_calls = policy(raw, kind, old["fixed_path_id"])
                    expected = virtual if label == "eager" else physical
                    exact(raw["virtual_ledger"], virtual, "virtual ledger stages")
                    exact(raw["physical_ledger"], expected, "physical ledger stages")
                    exact(raw["head_reserve"], np.zeros_like(reserve) if label == "eager" else reserve, "reserved final heads")
                    exact(raw["virtual_mac"], virtual[:, -1], "virtual MAC")
                    exact(raw["physical_mac"], expected[:, -1], "physical MAC")
                    losses, utility = losses_and_utility(raw["output"], target)
                    close(raw["losses"], losses, 3e-6, "cold output loss reconstruction")
                    close(raw["utility"], utility, 3e-6, "cold output utility reconstruction")
                    close(raw["net"], raw["utility"].astype("float64") - KAPPA * expected[:, -1], 1e-12, "cold net")
                    ids = raw["path_id"]
                    close(raw["output"], ev[f"tree_{label}__output"][np.arange(n), ids], 3e-6, "cold final output vs selected path")
                    close(raw["state"], ev[f"tree_{label}__state"][np.arange(n), ids], 3e-6, "cold latent state vs selected path")
                    derived[label] = (virtual, physical, reserve, eager_calls, lazy_calls)
                    checks = []
                    root_state = ev[f"tree_{label}__state"][:, 0]
                    root_reference = np.concatenate([root_state[:, :12], root_state[:, 48:96]], 1)
                    if kind in ("text_open", "all_open"):
                        close(raw["root_features"], root_reference, 3e-6, "root policy features from latent state")
                        checks.append(affine(raw["root_features"], raw["scores"], cp["policies"][kind], False))
                    if kind == "text_feedback":
                        for depth, policy_name in ((0, "feedback_root"), (1, "feedback_terminal")):
                            mask = raw["queried_" + str(depth)]
                            state_reference = ev[f"tree_{label}__state"][:, 0 if depth == 0 else 1]
                            parts = [state_reference[:, :12], state_reference[:, 48:96]]
                            if depth == 1:
                                parts.append(state_reference[:, 244:256])
                            reference = np.concatenate(parts, 1)
                            close(raw["features_" + str(depth)][mask], reference[mask], 3e-6, "feedback features from allowed latent state")
                            exact(raw["features_" + str(depth)][~mask], np.zeros_like(raw["features_" + str(depth)][~mask]), "unqueried features")
                            checks.append(affine(raw["features_" + str(depth)][mask], raw["scores_" + str(depth)][mask], cp["policies"][policy_name], True))
                    for checked in checks:
                        totals["affine_score_queries"] += checked["rows"]
                        totals["float64_argmax_disagreements"] += checked["float64_argmax_disagreements"]
                    totals["decoded_portfolios_recomputed"] += n

                eager, lazy = pair["eager"], pair["lazy"]
                for key in ("scores", "root_features", "scores_0", "scores_1", "features_0", "features_1",
                            "queried_0", "queried_1", "traces", "path_id", "mac", "query_mac"):
                    if key in eager:
                        exact(eager[key], lazy[key], "same-trajectory raw policy equality: " + key)
                exact(eager["state"], lazy["state"], "cold same-state equality")
                output_error = close(eager["output"], lazy["output"], 3e-6, "cold final-output equality")
                utility_error = close(eager["utility"], lazy["utility"], 3e-6, "cold utility equality")
                totals["maximum_output_difference"] = max(totals["maximum_output_difference"], output_error)
                totals["maximum_utility_difference"] = max(totals["maximum_utility_difference"], utility_error)
                saved = eager["physical_mac"] - lazy["physical_mac"]
                expected_saved = np.sum(np.where(eager["traces"] >= 0, HEADS[np.clip(eager["traces"], 0, 3)], 0), 1)
                exact(saved, expected_saved, "same-trajectory head saving")
                exact(ev[kind + "__physical_mac_saved"], saved, "saved physical MAC evidence")
                exact(ev[kind + "__same_trace_head_saving"], expected_saved, "head saving evidence")
                quality_gap = lazy["utility"].astype("float64") - eager["utility"].astype("float64")
                net_gap = lazy["net"] - eager["net"]
                close(ev[kind + "__quality_difference"], quality_gap, 1e-12, "saved quality difference")
                close(ev[kind + "__net_difference"], net_gap, 1e-12, "saved net difference")
                close(net_gap, quality_gap + KAPPA * saved, 1e-12, "quality/compute decomposition")
                report = summary["methods"][kind]
                head_counts = np.asarray([np.sum(eager["traces"] == m) for m in range(4)])
                head_calls = [2 + 2 * sum(bool(np.any(eager["traces"][:, t] == m)) for t in range(2)) for m in range(4)]
                meter_check(report["eager_execution"], int(eager["physical_mac"].sum()), derived["eager"][3],
                            (n + head_counts) * HEADS, head_calls)
                meter_check(report["lazy_control_execution"], int(lazy["physical_mac"].sum()) - n * 6144, derived["lazy"][4], [0] * 4, [0] * 4)
                meter_check(report["lazy_emission_execution"], n * 6144, 8, n * HEADS, [2] * 4)
                phases.extend(report[key] for key in ("eager_execution", "lazy_control_execution", "lazy_emission_execution"))
                for key, expected in (("mean_mac_saved", saved.mean()), ("mean_quality_difference", quality_gap.mean()),
                                      ("mean_net_difference", net_gap.mean()), ("eager_mac", eager["physical_mac"].mean()),
                                      ("lazy_mac", lazy["physical_mac"].mean()), ("eager_net", eager["net"].mean()),
                                      ("lazy_net", lazy["net"].mean())):
                    close(report[key], expected, 1e-12, "mean metric " + key)
                exact(report["minimum_mac_saved"], saved.min(), "minimum saving")
                exact(report["maximum_lazy_mac"], lazy["physical_mac"].max(), "maximum physical MAC")
                exact(report["path_histogram"], np.bincount(lazy["path_id"], minlength=21), "selected path histogram")
                if not report["passed"]:
                    raise AssertionError("source cold invariant outcome")
                outcomes[kind] = {"mean_mac_saved": float(saved.mean()), "mean_net_difference": float(net_gap.mean()),
                                  "mean_quality_difference": float(quality_gap.mean()), "maximum_output_difference": output_error,
                                  "lazy_net": float(lazy["net"].mean()), "eager_net": float(eager["net"].mean())}
                totals["cold_policy_pairs"] += n
            for kind in METHODS:
                close(summary["methods"][kind]["net_minus_equally_optimized_fixed"],
                      outcomes[kind]["lazy_net"] - outcomes["fixed"]["lazy_net"], 1e-12, "equally optimized fixed comparison")
            selected = old["selected_method"]
            if summary["selected_deployment"]["method"] != selected or summary["selected_deployment"]["metrics"] != summary["methods"][selected]:
                raise AssertionError("frozen deployment selection")
            if not summary["passed"] or not tree["passed"]:
                raise AssertionError("source tree/overall invariant outcome")
            for log in phases:
                global_mac += log["forward_dense_macs"]
                global_calls += log["linear_calls"]
                global_heads += np.asarray(log["head_macs"], dtype="int64")
                global_head_calls += np.asarray(log["head_calls"], dtype="int64")
            totals["phase_hook_checks"] += len(phases)
            row["evaluation"][split] = outcomes
        if record["meter_final"] != {"forward_dense_macs": global_mac, "linear_calls": global_calls}:
            raise AssertionError("global forward meter")
        exact(record["head_meter_final"]["head_macs"], global_heads, "global head MAC")
        exact(record["head_meter_final"]["head_calls"], global_head_calls, "global head calls")
        if record["gradient_work"] != 0:
            raise AssertionError("unexpected gradient work")
        rows.append(row)
    if used != set(members):
        raise AssertionError("unexamined or extra numerical members")
    return {"schema": "lazy-decoder-independent-audit-v1", "complete": True, "result_sha256": sha(folder / "result.json"),
            "manifest_sha256": sha(folder / "artifact-manifest.json"), "analyzer_sha256": sha(__file__),
            "checkpoint_reader_sha256": READER_SHA, "totals": totals, "runs": rows,
            "limitations": ["No reexecution of generators or independent CUDA-provider verification.",
                            "Full stored outputs independently determine losses/utility, and stored features/weights determine affine decisions within declared cross-arithmetic tolerance.",
                            "This validates frozen trajectories under final-only delivery; it does not optimize new costs or establish semantic benefit.",
                            "Linear MAC excludes pointwise/special/memory work; synchronized recorded times are not a controlled throughput benchmark."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("result-directory", "v2-results", "source", "protocol", "expected-result-sha", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        checked = audit(args)
    except Exception as exc:
        checked = {"complete": False, "failure": type(exc).__name__ + ": " + str(exc), "traceback": traceback.format_exc()}
    Path(args.output).write_text(json.dumps(checked, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: checked.get(k) for k in ("complete", "totals", "failure")}))
    raise SystemExit(0 if checked["complete"] else 4)
