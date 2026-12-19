#!/usr/bin/env python3
"""Independent NumPy audit of frozen critic specialization, with no model execution."""
import argparse
import hashlib
import importlib.util
import json
import traceback
from pathlib import Path

import numpy as np

READER_SHA = "b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5"
OLD_RESULT = "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
OLD_MANIFEST = "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
INITIAL, BUDGET, ACTIONS, KAPPA = 10368, 25184, (3504, 3504, 3600, 5328), .01 / 18336


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def close(actual, expected, tolerance, label):
    difference = float(np.abs(np.asarray(actual) - np.asarray(expected)).max(initial=0))
    if not np.isfinite(difference) or difference > tolerance:
        raise AssertionError(label + ": " + str(difference))
    return difference


def exact(actual, expected, label):
    if not np.array_equal(np.asarray(actual, dtype=object), np.asarray(expected, dtype=object)):
        raise AssertionError(label)


def mapping(first):
    width = 68 if first < 0 else 128
    matrix = np.zeros((255, width), dtype="float64")
    for branch in range(4):
        offset = 0 if first < 0 or branch == first else 60
        for coordinate in range(12):
            matrix[12 * branch + coordinate, offset + coordinate] = 1
        for coordinate in range(48):
            matrix[48 + 48 * branch + coordinate, offset + 12 + coordinate] = 1
    matrix[240:248, width - 8:] = np.eye(8)
    return matrix


def network(features, state):
    hidden = np.tanh(features.astype("float64") @ state["0.weight"].astype("float64").T + state["0.bias"])
    return hidden @ state["2.weight"].astype("float64").T + state["2.bias"]


def predict_from_scores(scores, queried, policy):
    n = len(scores[0])
    active = np.ones(n, dtype="bool")
    trace = np.full((n, 2), -1, dtype="int64")
    actual, virtual = np.full(n, INITIAL), np.full(n, INITIAL)
    query = np.zeros(n, dtype="int64")
    for depth in range(2):
        exact(queried[depth], active, "query coverage")
        selected = scores[depth].copy()
        virtual[active] += 2080
        fee = 2080 if policy == 0 else (584 if depth == 0 else 1064)
        actual[active] += fee
        query[active] += fee
        for m, cost in enumerate(ACTIONS):
            selected[virtual + cost > BUDGET, m + 1] = -np.inf
        action = selected.argmax(1) - 1
        action[~active] = -1
        active &= action >= 0
        trace[active, depth] = action[active]
        for m, cost in enumerate(ACTIONS):
            rows = active & (action == m)
            actual[rows] += cost
            virtual[rows] += cost
    return trace, actual, virtual, query


def audit(args):
    folder, old_folder = Path(args.result).parent, Path(args.residual_results)
    if sha(args.result) != args.expected_result_sha or sha(args.reader_source) != READER_SHA:
        raise AssertionError("result or tensor-reader binding mismatch")
    spec = importlib.util.spec_from_file_location("bound_checkpoint_reader", args.reader_source)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    result = json.loads(Path(args.result).read_text())
    if result["protocol"] != "frozen-critic-specialization-v1" or not result["complete"] or result["training_steps"] != 0:
        raise AssertionError("requires complete no-training specialization run")
    if result["source_sha256"] != sha(args.source) or result["protocol_sha256"] != sha(args.protocol):
        raise AssertionError("source/protocol binding mismatch")
    if sha(old_folder / "result.json") != OLD_RESULT or sha(old_folder / "artifact-manifest.json") != OLD_MANIFEST:
        raise AssertionError("old input binding mismatch")
    old_report = json.loads((old_folder / "result.json").read_text())
    old_files = {v["path"]: v for v in json.loads((old_folder / "artifact-manifest.json").read_text())["files"]}
    old_runs = {(r["seed"], r["mode"], r["arm"]): r for r in old_report["runs"]}
    files = json.loads(Path(args.manifest).read_text())["files"]
    if len(set(v["path"] for v in files)) != len(files):
        raise AssertionError("duplicate artifact name")
    bound = {}
    for item in files:
        name = item["path"]
        if Path(name).name != name or sha(folder / name) != item["sha256"] or (folder / name).stat().st_size != item["bytes"]:
            raise AssertionError("manifest mismatch")
        bound[name] = item
    exact(sorted((r["seed"], r["mode"], r["arm"]) for r in result["runs"]), sorted(old_runs), "run coverage")
    if result["splits"] != {"iid": [512, 940101, False], "ood": [512, 940202, True]}:
        raise AssertionError("predeclared data split mismatch")
    if (result["budget"], result["initial_mac"], result["kappa"], result["old_query_mac"], result["specialized_query_macs"]) != (BUDGET, INITIAL, KAPPA, 2080, [584, 1064]):
        raise AssertionError("cost configuration mismatch")
    exact(result["action_macs"], ACTIONS, "action cost")
    totals = {"manifest_files": len(files), "requests_per_policy": 0, "matching_traces": 0,
              "same_state_argmax_disagreements": 0, "raw_argmax_checks": 0, "weight_parameterizations": 0,
              "independent_score_queries": 0, "float64_argmax_disagreements": 0, "ledger_checks": 0}
    audited = []
    for run in result["runs"]:
        key = (run["seed"], run["mode"], run["arm"])
        previous = old_runs[key]
        if set(run["evaluation"]) != {"iid", "ood"} or run["fixed_path"] != previous["fixed_path"] or run["frozen_generator_sha256"] != previous["frozen_generator_sha256"]:
            raise AssertionError("run/input identity mismatch")
        name = f"controllers_{key[0]}_{key[1]}_{key[2]}.pt"
        if sha(old_folder / name) != old_files[name]["sha256"] or (old_folder / name).stat().st_size != old_files[name]["bytes"]:
            raise AssertionError("old controller manifest mismatch")
        old = reader.load_checkpoint(old_folder / name)
        if reader.state_hash(old["root"]) != run["old_root_tensor_sha256"] or reader.state_hash(old["terminal"]) != run["old_terminal_tensor_sha256"] or reader.state_hash(old["terminal"]) != previous["frozen_terminal_sha256"]:
            raise AssertionError("old controller tensor mismatch")
        if run["controller_file"] not in bound:
            raise AssertionError("specialized controller is unbound")
        saved = reader.load_checkpoint(folder / run["controller_file"])
        if tuple(saved[k] for k in ("seed", "mode", "arm")) != key:
            raise AssertionError("specialized controller identity mismatch")
        policies, tails = saved["policies"], saved["tail_constants"]
        if set(policies) != {"root", "0", "1", "2", "3"} or set(tails) != set(policies):
            raise AssertionError("specialized parameterization coverage")
        weight_checks = []
        for stage, first in (("root", -1), ("0", 0), ("1", 1), ("2", 2), ("3", 3)):
            state, source = policies[stage], old["root" if first < 0 else "terminal"]
            if reader.state_hash(state) != run["specialized_tensor_sha256"][stage]:
                raise AssertionError("specialized tensor hash mismatch")
            tail = tails[stage].astype("float64")
            close(tail, run["tail_constants"][stage], 0, "tail constant receipt")
            counts = np.zeros(4)
            if first >= 0:
                counts[first] = .5
            exact(tail[:4], counts, "fixed counts")
            left = BUDGET - INITIAL - (0 if first < 0 else 2080 + ACTIONS[first])
            close(tail[4], left / BUDGET, 1e-7, "legacy virtual remaining fraction")
            exact(tail[5], 1. if first < 0 else .5, "fixed depth")
            exact(tail[6], float(np.float32(.01)), "fixed price feature")
            constant = np.zeros(255)
            constant[248:] = tail
            reference_weight = (source["0.weight"].astype("float64") @ mapping(first)).astype("float32")
            reference_bias = (source["0.bias"].astype("float64") + source["0.weight"].astype("float64") @ constant).astype("float32")
            exact(state["0.weight"], reference_weight, "folded first-layer weights")
            bias_error = close(state["0.bias"], reference_bias, 2e-7, "folded bias cross-arithmetic")
            exact(state["2.weight"], source["2.weight"], "second-layer weights copied")
            exact(state["2.bias"], source["2.bias"], "second-layer bias copied")
            weight_checks.append({"stage": stage, "maximum_bias_reference_error": bias_error})
            totals["weight_parameterizations"] += 1
        if run["registered_old_parameters"] != 4186 or run["registered_specialized_parameters"] != 4905:
            raise AssertionError("registered parameter count mismatch")
        if sum(v.size for p in policies.values() for v in p.values()) != 4905:
            raise AssertionError("serialized parameter count mismatch")
        if run["transform"]["bias_dense_mac"] != 280 or run["transform"]["duplicate_coefficient_additions"] != 5280:
            raise AssertionError("parameter-folding logical accounting mismatch")
        row = {"seed": key[0], "mode": key[1], "arm": key[2], "weight_checks": weight_checks, "evaluation": {}}
        total_mac, total_calls = 0, 0
        for split, summary in run["evaluation"].items():
            path = folder / summary["evidence_file"]
            if path.name not in bound or sha(path) != summary["evidence_sha256"] or path.stat().st_size != summary["evidence_bytes"]:
                raise AssertionError("numerical evidence binding mismatch")
            exact(summary["policy_axis"], ["legacy", "specialized"], "paired policy order")
            with np.load(path, allow_pickle=False) as archive:
                ev = {k: archive[k] for k in archive.files}
            for value in ev.values():
                if np.issubdtype(value.dtype, np.floating) and not np.isfinite(value).all():
                    raise AssertionError("nonfinite evidence")
            n = 512
            exact(ev["paired__traces"].shape, (n, 2, 2), "paired trace geometry")
            score_checks = []
            for policy in (0, 1):
                kind = ("legacy", "specialized")[policy]
                scores = [ev["paired__scores_" + str(t)][:, policy] for t in range(2)]
                queried = [ev["paired__queried_" + str(t)][:, policy] for t in range(2)]
                trace, cost, virtual, queries = predict_from_scores(scores, queried, policy)
                for name, expected in (("traces", trace), ("actual_mac", cost), ("virtual_mac", virtual), ("query_mac", queries)):
                    exact(ev["paired__" + name][:, policy], expected, kind + " " + name)
                exact(ev["paired__virtual_query_mac"][:, policy], 2080 * (1 + queried[1]), "virtual query count")
                if np.max(cost) > BUDGET or np.max(virtual) > BUDGET or np.any(cost > virtual):
                    raise AssertionError("hard budget/conservative ledger mismatch")
                losses = ev["paired__losses"][:, policy].astype("float64")
                if np.min(losses) < -1e-10:
                    raise AssertionError("negative loss")
                q = np.exp(-losses)
                value = .55 * q.mean(1) + .45 * q.prod(1)
                close(ev["paired__utility"][:, policy], value, 3e-6, "utility from modality losses")
                net = ev["paired__utility"][:, policy].astype("float64") - KAPPA * cost
                close(ev["paired__net"][:, policy], net, 1e-12, "net utility")
                measured = summary["policies"][kind]
                for name, expected in (("utility", ev["paired__utility"][:, policy].astype("float64").mean()),
                                       ("net", net.mean()), ("mean_mac", cost.mean()), ("mean_query_mac", queries.mean())):
                    close(measured[name], expected, 1e-12, "policy mean")
                calls = 18 + 9 * sum(len(set(v[v >= 0])) for v in trace.T)
                calls += 2 + (2 * bool(queried[1].any()) if policy == 0 else 2 * len(set(trace[trace[:, 0] >= 0, 0])))
                if measured["execution"]["forward_dense_macs"] != int(cost.sum()) or measured["execution"]["linear_calls"] != calls or measured["execution"]["training_dense_macs"] != 0:
                    raise AssertionError("execution accounting mismatch")
                total_mac += int(cost.sum())
                total_calls += calls
                totals["ledger_checks"] += n
                for depth in range(2):
                    for first in ((-1,) if depth == 0 else (0, 1, 2, 3)):
                        mask = queried[depth] & (True if first < 0 else trace[:, 0] == first)
                        if not mask.any():
                            continue
                        stage = "root" if first < 0 else str(first)
                        unique = ev["paired__features_" + str(depth)][mask, policy]
                        expected_width = 68 if first < 0 else 128
                        exact(unique.shape, (int(mask.sum()), expected_width), "compact feature geometry")
                        constant = np.zeros(255)
                        constant[248:] = tails[stage]
                        original_features = unique.astype("float64") @ mapping(first).T + constant
                        predicted = network(original_features, old["root" if first < 0 else "terminal"]) if policy == 0 else network(unique, policies[stage])
                        observed = scores[depth][mask]
                        error = close(observed, predicted, 6e-5, "independent score replay")
                        changed = int(np.count_nonzero(observed.argmax(1) != predicted.argmax(1)))
                        score_checks.append({"policy": kind, "depth": depth, "first_action": first, "queries": int(mask.sum()),
                                             "max_float64_score_error": error, "float64_argmax_disagreements": changed})
                        totals["independent_score_queries"] += int(mask.sum())
                        totals["float64_argmax_disagreements"] += changed
                totals["raw_argmax_checks"] += int(queried[0].sum() + queried[1].sum())
            fixed = tuple(run["fixed_path"])
            fixed_trace = np.asarray(list(fixed) + [-1] * (2 - len(fixed)))
            exact(ev["fixed__traces"], np.broadcast_to(fixed_trace, (n, 2)), "old selected fixed comparator")
            fixed_cost = INITIAL + sum(ACTIONS[a] for a in fixed)
            exact(ev["fixed__actual_mac"], np.full(n, fixed_cost), "fixed comparator fee")
            exact(ev["fixed__query_mac"], np.zeros(n), "fixed comparator no queries")
            fixed_report = summary["policies"]["fixed"]
            if fixed_report["execution"]["forward_dense_macs"] != n * fixed_cost or fixed_report["execution"]["linear_calls"] != 18 + 9 * len(fixed) or fixed_report["execution"]["training_dense_macs"] != 0:
                raise AssertionError("fixed comparator execution accounting")
            total_mac += n * fixed_cost
            total_calls += 18 + 9 * len(fixed)
            fixed_quality = .55 * np.exp(-ev["fixed__losses"].astype("float64")).mean(1) + .45 * np.exp(-ev["fixed__losses"].astype("float64")).prod(1)
            close(ev["fixed__utility"], fixed_quality, 3e-6, "fixed utility")
            close(ev["fixed__net"], ev["fixed__utility"].astype("float64") - KAPPA * fixed_cost, 1e-12, "fixed net")
            close(fixed_report["net"], ev["fixed__net"].mean(), 1e-12, "fixed mean")
            for depth in range(2):
                mask = ev["paired__queried_" + str(depth)][:, 1]
                observed = ev["paired__scores_" + str(depth)][mask, 1]
                reference = ev["same_state_old_scores_" + str(depth)][mask]
                summary_entry = summary["same_state_scores"][depth]
                close(summary_entry["max_score_difference"], np.abs(reference - observed).max(initial=0), 0, "same-state score deviation")
                indices = np.flatnonzero(mask)
                changed = indices[reference.argmax(1) != observed.argmax(1)]
                if summary_entry["queries"] != len(indices) or summary_entry["same_state_argmax_disagreements"] != len(changed) or summary_entry["first_disagreement_requests"] != changed[:16].tolist():
                    raise AssertionError("same-state argmax receipt mismatch")
                totals["same_state_argmax_disagreements"] += len(changed)
                for first in ((-1,) if depth == 0 else (0, 1, 2, 3)):
                    selected = mask & (True if first < 0 else ev["paired__traces"][:, 1, 0] == first)
                    if selected.any():
                        stage = "root" if first < 0 else str(first)
                        constant = np.zeros(255)
                        constant[248:] = tails[stage]
                        full = ev["paired__features_" + str(depth)][selected, 1].astype("float64") @ mapping(first).T + constant
                        close(ev["same_state_old_scores_" + str(depth)][selected], network(full, old["root" if first < 0 else "terminal"]), 6e-5, "same-state old score replay")
            count = int(ev["paired__queried_0"][:, 1].sum() + ev["paired__queried_1"][:, 1].sum())
            replay_calls = 2 + 2 * bool(ev["paired__queried_1"][:, 1].any())
            replay = summary["diagnostic_old_critic_replay"]
            if replay["forward_dense_macs"] != 2080 * count or replay["linear_calls"] != replay_calls or replay["training_dense_macs"] != 0:
                raise AssertionError("diagnostic old-critic replay accounting")
            total_mac += 2080 * count
            total_calls += replay_calls
            equal = np.all(ev["paired__traces"][:, 0] == ev["paired__traces"][:, 1], axis=1)
            quality = ev["paired__utility"][:, 1].astype("float64") - ev["paired__utility"][:, 0]
            actions = (ev["paired__actual_mac"][:, 1] - ev["paired__query_mac"][:, 1]) - (ev["paired__actual_mac"][:, 0] - ev["paired__query_mac"][:, 0])
            queries = ev["paired__query_mac"][:, 0] - ev["paired__query_mac"][:, 1]
            net = ev["paired__net"][:, 1] - ev["paired__net"][:, 0]
            for name, expected in (("matching_trace", equal), ("quality_difference", quality), ("action_mac_difference", actions), ("query_mac_saved", queries), ("net_difference", net)):
                if name == "matching_trace":
                    exact(ev[name], expected, "matching trace mask")
                else:
                    close(ev[name], expected, 1e-12, "difference decomposition")
            close(net, quality - KAPPA * actions + KAPPA * queries, 2e-12, "quality/action/query identity")
            comparison = summary["comparison"]
            if comparison["matching_trace_requests"] != int(equal.sum()) or comparison["total_requests"] != n:
                raise AssertionError("trace equivalence summary")
            for name, expected in (("mean_net_specialized_minus_legacy", net.mean()), ("mean_quality_difference", quality.mean()),
                                   ("mean_action_mac_difference", actions.mean()), ("mean_query_mac_saved", queries.mean()),
                                   ("same_trace_utility_max_difference", np.abs(quality[equal]).max(initial=0)),
                                   ("specialized_minus_frozen_fixed", ev["paired__net"][:, 1].mean() - ev["fixed__net"].mean())):
                close(comparison[name], expected, 1e-12, "comparison mean")
            totals["requests_per_policy"] += n
            totals["matching_traces"] += int(equal.sum())
            row["evaluation"][split] = {"comparison": comparison, "same_state_scores": summary["same_state_scores"], "independent_scores": score_checks}
        exact(run["meter_final"], {"forward_dense_macs": total_mac, "training_dense_macs": 0, "linear_calls": total_calls}, "global neural ledger")
        audited.append(row)
    return {"schema": "critic-specialization-independent-audit-v1", "complete": True, "source_result_sha256": sha(args.result),
            "manifest_sha256": sha(args.manifest), "analyzer_sha256": sha(__file__), "reader_sha256": READER_SHA,
            "totals": totals, "runs": audited,
            "limitations": ["No generator re-execution or original input/target regeneration.",
                            "Real-arithmetic folding identity does not imply all-input GPU bitwise equivalence.",
                            "Score replay uses float64 NumPy with an explicit6e-5 tolerance; near-tie action disagreement is reported.",
                            "Smaller dense MAC is separate from wall time, special functions, memory and larger registered parameter storage.",
                            "The fixed path was selected in v1; it is not newly optimized on these data."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("result", "manifest", "source", "protocol", "reader-source", "residual-results", "expected-result-sha", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        checked = audit(args)
    except Exception as exc:
        checked = {"complete": False, "failure": type(exc).__name__ + ": " + str(exc), "traceback": traceback.format_exc()}
    Path(args.output).write_text(json.dumps(checked, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: checked.get(k) for k in ("complete", "totals", "failure")}))
    raise SystemExit(0 if checked["complete"] else 4)
