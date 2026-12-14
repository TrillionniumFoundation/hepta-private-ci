#!/usr/bin/env python3
"""Read-only independent audit of frozen-refiner-control-v2; no torch/model execution."""
import argparse
import hashlib
import itertools
import json
import traceback
from pathlib import Path

import numpy as np
from checkpoint_numpy import load_checkpoint, state_hash

KAPPA, INITIAL, BUDGET = .01 / 18336, 10368, 25184
ACTIONS = (3504, 3504, 3600, 5328)
PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
PATH_COST = np.asarray([sum(ACTIONS[m] for m in p) for p in PATHS], dtype="int64")
TEXT_IDS = np.asarray([PATHS.index(p) for p in ((), (0,), (0, 0))])
NEW = ("text_open", "all_open", "text_feedback")
METHODS = ("none", "fixed", "old_causal") + NEW


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def close(actual, expected, tolerance, claim):
    error = float(np.max(np.abs(np.asarray(actual) - np.asarray(expected))))
    if not np.isfinite(error) or error > tolerance:
        raise AssertionError(claim + ": maximum error " + str(error))
    return error


def exact(actual, expected, claim):
    if not np.array_equal(np.asarray(actual, dtype=object), np.asarray(expected, dtype=object)):
        raise AssertionError(claim)


def utility(losses):
    if not np.isfinite(losses).all() or np.min(losses) < -1e-10:
        raise AssertionError("invalid modality losses")
    quality = np.exp(-losses.astype("float64"))
    return .55 * quality.mean(-1) + .45 * quality.prod(-1)


def affine_audit(features, observed, state, binary):
    mean, scale = state["mean"].astype("float64"), state["scale"].astype("float64")
    weight, bias = state["linear.weight"].astype("float64"), state["linear.bias"].astype("float64")
    if features.shape[1] != len(mean) or np.min(scale) < 1e-6 * (1 - 1e-6):
        raise AssertionError("affine geometry/scale mismatch")
    if not all(np.isfinite(v).all() for v in (features, observed, mean, scale, weight, bias)):
        raise AssertionError("nonfinite affine evidence")
    normalized = (features.astype("float64") - mean) / scale
    expected = normalized @ weight.T + bias
    absolute = np.abs(normalized) @ np.abs(weight).T + np.abs(bias)
    tolerance = 2e-5 + (16 * (features.shape[1] + 4) / 2 ** 24) * (1 + absolute)
    error = np.abs(expected - observed)
    if np.any(error > tolerance):
        raise AssertionError("affine scores exceed declared cross-arithmetic comparison tolerance")
    a = (observed[:, 0] > 0).astype("int64") if binary else observed.argmax(1)
    b = (expected[:, 0] > 0).astype("int64") if binary else expected.argmax(1)
    mismatched = np.flatnonzero(a != b)
    return {"rows": len(features), "maximum_scaled_score_error": float(error.max(initial=0)),
            "maximum_comparison_tolerance": float(tolerance.max(initial=0)),
            "float64_action_disagreements": len(mismatched), "first_disagreement_rows": mismatched[:16].tolist(),
            "scope": "Independent real-affine approximation of stored float32 parameters, not a native rounding proof"}


def expected_policy(kind, ev, n, fixed_id):
    queries = np.zeros(n, dtype="int64")
    trace = np.full((n, 2), -1, dtype="int64")
    if kind in ("none", "fixed"):
        p = PATHS[0 if kind == "none" else fixed_id]
        if p:
            trace[:, :len(p)] = p
    elif kind in ("text_open", "all_open"):
        scores = ev[kind + "__scores"]
        ids = scores.argmax(1)
        ids = TEXT_IDS[ids] if kind == "text_open" else ids
        queries[:] = 180 if kind == "text_open" else 1260
        for i, path in enumerate(PATHS):
            if path:
                trace[ids == i, :len(path)] = path
    elif kind == "text_feedback":
        first = ev[kind + "__scores_0"][:, 0] > 0
        repeated = first & (ev[kind + "__scores_1"][:, 0] > 0)
        exact(ev[kind + "__queried_0"], np.ones(n, dtype="bool"), "root feedback query coverage")
        exact(ev[kind + "__queried_1"], first, "terminal feedback query coverage")
        trace[first, 0], trace[repeated, 1] = 0, 0
        queries = 60 + 72 * first.astype("int64")
    else:
        used = np.full(n, INITIAL, dtype="int64")
        active = np.ones(n, dtype="bool")
        for depth in range(2):
            exact(ev[kind + "__queried_" + str(depth)], active, "old critic query coverage")
            scores = ev[kind + "__scores_" + str(depth)].copy()
            used[active] += 2080
            queries[active] += 2080
            for m, cost in enumerate(ACTIONS):
                scores[used + cost > BUDGET, m + 1] = -np.inf
            action = scores.argmax(1) - 1
            action[~active] = -1
            active &= action >= 0
            trace[active, depth] = action[active]
            for m, cost in enumerate(ACTIONS):
                used[active & (action == m)] += cost
    ids = np.asarray([PATHS.index(tuple(x for x in row if x >= 0)) for row in trace], dtype="int64")
    cost = INITIAL + PATH_COST[ids] + queries
    return ids, trace, cost, queries


def audit(args):
    report_path, source = Path(args.result), Path(args.source)
    folder = report_path.parent
    if sha(report_path) != args.expected_result_sha:
        raise AssertionError("result SHA does not match trusted receipt")
    result = json.loads(report_path.read_text())
    if result["protocol"] != "frozen-refiner-control-v2" or not result["complete"]:
        raise AssertionError("this auditor requires a completed v2 run")
    for field, path in (("source_sha256", source), ("ridge_source_sha256", Path(args.ridge_source)),
                        ("protocol_sha256", Path(args.protocol))):
        if result[field] != sha(path):
            raise AssertionError("executed source/protocol binding mismatch")
    files = json.loads(Path(args.manifest).read_text())["files"]
    names = [item["path"] for item in files]
    if len(names) != len(set(names)):
        raise AssertionError("duplicate manifest path")
    for item in files:
        name = item["path"]
        if Path(name).name != name:
            raise AssertionError("nonflat artifact path")
        path = folder / name
        if path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
            raise AssertionError("artifact manifest mismatch: " + name)
    bound = {item["path"] for item in files}
    if report_path.name not in bound:
        raise AssertionError("result is outside manifest")
    expected_runs = {(s, m, a) for s in (11, 23, 37) for m in ("hepta", "ordinary") for a in ("latest", "initial_only")}
    exact(sorted((r["seed"], r["mode"], r["arm"]) for r in result["runs"]), sorted(expected_runs), "run coverage")
    exact(result["paths"], [list(p) for p in PATHS], "ordered action path set")
    exact(result["action_macs"], ACTIONS, "action MAC")
    close(result["kappa"], KAPPA, 0, "absolute utility price")
    if result["initial_mac"] != INITIAL or result["budget"] != BUDGET or result["old_sealed_data_opened"]:
        raise AssertionError("budget or old-test seal contract mismatch")
    expected_splits = {"terminal": [4096, 920101, False], "root": [4096, 920202, False],
                       "select": [1024, 920303, False], "gate": [1024, 920404, False],
                       "test": [1024, 920505, False], "ood": [1024, 920606, True]}
    if result["splits"] != expected_splits:
        raise AssertionError("new data split contract mismatch")
    evaluation_splits = {"select", "gate"} | ({"test", "ood"} if result["test_evaluated"] else set())
    totals = {"manifest_files": len(files), "policy_requests": 0, "path_outcomes": 0,
              "raw_score_decisions": 0, "affine_replay_rows": 0, "float64_action_disagreements": 0,
              "linear_mac_checks": 0, "linear_call_checks": 0, "ridge_accounting_checks": 0}
    audited = []
    for run in result["runs"]:
        identity = {k: run[k] for k in ("seed", "mode", "arm")}
        if set(run["evaluation"]) != evaluation_splits or run["successful_fit_stages"] != 4:
            raise AssertionError("evaluation coverage or successful fit count mismatch")
        if run["controller_file"] not in bound:
            raise AssertionError("unbound controller")
        checkpoint = load_checkpoint(folder / run["controller_file"])
        if {k: checkpoint[k] for k in identity} != identity or checkpoint["protocol"] != result["protocol"]:
            raise AssertionError("controller identity mismatch")
        policies = checkpoint["policies"]
        expected_dimensions = {"feedback_terminal": (72, 1), "feedback_root": (60, 1),
                               "text_open": (60, 3), "all_open": (60, 21)}
        if set(policies) != set(expected_dimensions) or set(run["fit"]) != set(policies):
            raise AssertionError("controller key coverage")
        ridge_total = 0
        for name, (d, o) in expected_dimensions.items():
            state = policies[name]
            if set(state) != {"mean", "scale", "linear.weight", "linear.bias"} or state_hash(state) != run["learned_controller_hashes"][name]:
                raise AssertionError("controller tensor hash mismatch")
            exact(state["linear.weight"].shape, (o, d), "controller weight geometry")
            exact(state["linear.bias"].shape, (o,), "controller bias geometry")
            fit = run["fit"][name]
            if fit["n"] != 4096 or fit["feature_dim"] != d or fit["output_dim"] != o or fit["lambda"] != .001:
                raise AssertionError("ridge fitting configuration mismatch")
            expected = {"gram_mac": 4096 * d * d, "cross_product_mac": 4096 * d * o,
                        "cholesky_inner_product_mac": d * (d - 1) * (d + 1) // 6,
                        "triangular_solve_mac": d * (d - 1) * o, "fit_diagnostic_mac": 4096 * d * o,
                        "solve_verification_mac": d * d * o, "cholesky_scalar_divisions": d * (d - 1) // 2,
                        "cholesky_scalar_square_roots": d, "triangular_scalar_divisions": 2 * d * o,
                        "inference_mac": d * o, "parameters": d * o + o}
            for key, value in expected.items():
                if fit[key] != value:
                    raise AssertionError("ridge accounting mismatch: " + key)
                totals["ridge_accounting_checks"] += 1
            counted = sum(expected[k] for k in ("gram_mac", "cross_product_mac", "cholesky_inner_product_mac",
                                               "triangular_solve_mac", "fit_diagnostic_mac", "solve_verification_mac"))
            if fit["explicit_dense_contractions"] != counted:
                raise AssertionError("ridge contraction total mismatch")
            ridge_total += counted
        if ridge_total != run["ridge_dense_contractions"]:
            raise AssertionError("run ridge total mismatch")
        row = {**identity, "controller_file": run["controller_file"], "evaluation": {}}
        training_mac = 4096 * (INITIAL + 2 * ACTIONS[0]) + 4096 * (INITIAL + 5 * sum(ACTIONS) + 72)
        training_calls = 36 + 199
        phases = run["phases"]
        if phases["terminal_labels"]["forward_dense_macs"] != 4096 * (INITIAL + 2 * ACTIONS[0]) or phases["terminal_labels"]["linear_calls"] != 36:
            raise AssertionError("terminal training labels accounting mismatch")
        if phases["root_labels"]["forward_dense_macs"] != 4096 * (INITIAL + 5 * sum(ACTIONS) + 72) or phases["root_labels"]["linear_calls"] != 199:
            raise AssertionError("root training labels accounting mismatch")
        for phase_name in ("terminal_fit", "text_open_fit", "all_open_fit", "feedback_root_fit"):
            if phases[phase_name]["forward_dense_macs"] != 0 or phases[phase_name]["linear_calls"] != 0:
                raise AssertionError("unexpected neural execution during CPU ridge fit")
        for split, summary in run["evaluation"].items():
            artifact = folder / summary["evidence_file"]
            if artifact.name not in bound or sha(artifact) != summary["evidence_sha256"] or artifact.stat().st_size != summary["evidence_bytes"]:
                raise AssertionError("numerical evidence binding mismatch")
            with np.load(artifact, allow_pickle=False) as data:
                ev = {k: data[k] for k in data.files}
            for value in ev.values():
                if np.issubdtype(value.dtype, np.floating) and not np.isfinite(value).all():
                    raise AssertionError("nonfinite numerical evidence")
            u, losses = ev["path_utility"], ev["path_losses"]
            n = expected_splits[split][0]
            exact(u.shape, (n, 21), "path utility geometry")
            exact(losses.shape, (n, 21, 4), "path losses geometry")
            loss_error = close(u, utility(losses), 3e-6, "path utility from losses")
            exact(ev["path_mac"], INITIAL + PATH_COST, "full path cost table")
            net_paths = u.astype("float64") - KAPPA * (INITIAL + PATH_COST)
            fixed_id = run["fixed_path_id"]
            exact(run["fixed_path"], PATHS[fixed_id], "selected fixed path identity")
            if summary["fixed_path_id"] != fixed_id or summary["fixed_path"] != list(PATHS[fixed_id]):
                raise AssertionError("fixed path changed between splits")
            if split == "select":
                if fixed_id != int(net_paths.mean(0).argmax()):
                    raise AssertionError("strong fixed selection mismatch")
                close(summary["fixed_selection_scores"], net_paths.mean(0), 1e-12, "fixed selection score table")
            enumeration = summary["tree_enumeration"]
            if enumeration["forward_dense_macs"] != n * (INITIAL + 5 * sum(ACTIONS)) or enumeration["linear_calls"] != 198:
                raise AssertionError("tree enumeration accounting mismatch")
            training_mac += enumeration["forward_dense_macs"]
            training_calls += enumeration["linear_calls"]
            outcomes = {}
            for kind in METHODS:
                ids, trace, cost, query = expected_policy(kind, ev, n, fixed_id)
                for key, expected in (("path_id", ids), ("traces", trace), ("mac", cost), ("query_mac", query)):
                    exact(ev[kind + "__" + key], expected, kind + " " + key)
                if cost.max() > BUDGET:
                    raise AssertionError("request exceeded hard budget")
                actual_u, actual_net = ev[kind + "__utility"], ev[kind + "__net"]
                utility_error = close(actual_u, utility(ev[kind + "__losses"]), 3e-6, "actual output utility from losses")
                tree_error = close(actual_u, u[np.arange(n), ids], 3e-6, "actual execution versus path table")
                close(actual_net, actual_u.astype("float64") - KAPPA * cost, 1e-12, "paid net utility")
                s = summary["methods"][kind]
                for key, value in (("utility", actual_u.astype("float64").mean()), ("net", actual_net.mean()),
                                   ("dense_macs", cost.mean()), ("query_macs", query.mean()), ("max_dense_macs", cost.max())):
                    close(s[key], value, 1e-12, kind + " summary " + key)
                exact(s["path_histogram"], np.bincount(ids, minlength=21), "action histogram")
                calls = 18 + 9 * sum(len(set(col[col >= 0])) for col in trace.T)
                if kind in ("text_open", "all_open"):
                    calls += 1
                    totals["raw_score_decisions"] += n
                elif kind in ("text_feedback", "old_causal"):
                    multiplier = 1 if kind == "text_feedback" else 2
                    calls += multiplier * sum(bool(ev[kind + "__queried_" + str(t)].any()) for t in range(2))
                    totals["raw_score_decisions"] += sum(int(ev[kind + "__queried_" + str(t)].sum()) for t in range(2))
                if s["execution"]["forward_dense_macs"] != int(cost.sum()) or s["execution"]["linear_calls"] != calls:
                    raise AssertionError("executed dense accounting mismatch")
                training_mac += int(cost.sum())
                training_calls += calls
                totals["linear_mac_checks"] += 1
                totals["linear_call_checks"] += 1
                outcome = {"mean_net": float(actual_net.mean()), "max_loss_utility_error": utility_error,
                           "max_tree_execution_error": tree_error, "mean_macs": float(cost.mean()), "affine": []}
                if kind in ("text_open", "all_open"):
                    outcome["affine"].append(affine_audit(ev[kind + "__root_features"], ev[kind + "__scores"], policies[kind], False))
                elif kind == "text_feedback":
                    for t, name in ((0, "feedback_root"), (1, "feedback_terminal")):
                        mask = ev[kind + "__queried_" + str(t)]
                        if mask.any():
                            outcome["affine"].append(affine_audit(ev[kind + "__features_" + str(t)][mask],
                                ev[kind + "__scores_" + str(t)][mask], policies[name], True))
                for checked in outcome["affine"]:
                    totals["affine_replay_rows"] += checked["rows"]
                    totals["float64_action_disagreements"] += checked["float64_action_disagreements"]
                outcomes[kind] = outcome
                totals["policy_requests"] += n
            fixed = ev["fixed__net"]
            oracle_specs = {"free": (np.arange(21), np.zeros(21)),
                            "old_paid": (np.arange(21), np.asarray([2080 if not p else 4160 for p in PATHS])),
                            "all_open_paid": (np.arange(21), np.full(21, 1260)),
                            "text_open_paid": (TEXT_IDS, np.full(3, 180)),
                            "text_feedback_paid": (TEXT_IDS, np.asarray([60, 132, 132]))}
            for name, (choices, fees) in oracle_specs.items():
                scores = net_paths[:, choices] - KAPPA * fees
                expected_net = scores.max(1)
                exact(ev["oracle_" + name + "__path_id"], choices[scores.argmax(1)], "oracle path argmax")
                close(ev["oracle_" + name + "__net"], expected_net, 1e-12, "oracle value")
                close(summary["oracle"][name]["net"], expected_net.mean(), 1e-12, "oracle mean")
                close(summary["oracle"][name]["minus_fixed"], (expected_net - fixed).mean(), 1e-12, "oracle minus fixed")
            for kind, oracle_name in (("old_causal", "old_paid"), ("all_open", "all_open_paid"),
                                ("text_open", "text_open_paid"), ("text_feedback", "text_feedback_paid")):
                net, query = ev[kind + "__net"], KAPPA * ev[kind + "__query_mac"]
                if np.max(net - ev["oracle_" + oracle_name + "__net"]) > 3e-6:
                    raise AssertionError("policy exceeded enlarged-class hindsight bound")
                decomposed = summary["methods"][kind]["decomposition"]
                close(decomposed["trace_gain_before_query_fee"], (net + query - fixed).mean(), 1e-12, "free-query trace gain")
                close(decomposed["query_price"], query.mean(), 1e-12, "query price")
                close(decomposed["net_minus_fixed"], (net - fixed).mean(), 1e-12, "net gap decomposition")
                gap = net - fixed
                outcomes[kind].update(mean_gap_vs_fixed=float(gap.mean()), sample_sd_gap=float(gap.std(ddof=1)),
                                      positive_requests=int((gap > 0).sum()))
            if split == "select":
                expected_selected = max(("fixed",) + NEW, key=lambda k: outcomes[k]["mean_net"])
                if run["selected_method"] != expected_selected:
                    raise AssertionError("validation deployment method selection mismatch")
            if summary["selected_deployment"]["method"] != run["selected_method"] or summary["selected_deployment"]["metrics"] != summary["methods"][run["selected_method"]]:
                raise AssertionError("deployment selection changed after selection split")
            totals["path_outcomes"] += n * 21
            row["evaluation"][split] = {"path_loss_utility_max_error": loss_error, "methods": outcomes, "oracle": summary["oracle"]}
        exact(run["meter_final"], {"forward_dense_macs": training_mac, "linear_calls": training_calls}, "final forward accounting")
        row["total_neural_forward_mac"], row["ridge_dense_contractions"] = training_mac, ridge_total
        audited.append(row)
    groups = []
    for method in NEW:
        for mode in ("hepta", "ordinary"):
            for arm in ("latest", "initial_only"):
                rows = [r for r in result["runs"] if r["mode"] == mode and r["arm"] == arm]
                gaps = {b: [r["evaluation"]["gate"]["methods"][method]["net"] - r["evaluation"]["gate"]["methods"][b]["net"]
                            for r in rows] for b in ("none", "fixed")}
                groups.append({"method": method, "mode": mode, "arm": arm, "seeds": [r["seed"] for r in rows],
                               "gaps": gaps, "passed": all(sum(v) / 3 > 0 and sum(t > 0 for t in v) >= 2 for v in gaps.values())})
    if groups != result["controller_gate"]["groups"]:
        raise AssertionError("development gate recomputation mismatch")
    gate = any(v["passed"] for v in groups)
    if gate != result["controller_gate"]["passed"] or gate != result["test_evaluated"]:
        raise AssertionError("sealed test gate mismatch")
    if result["outcome"] != ("completed_full_test_package" if gate else "controller_gate_failed_test_not_opened"):
        raise AssertionError("outcome label mismatch")
    return {"schema": "control-v2-independent-audit-v1", "complete": True, "result_sha256": sha(report_path),
            "manifest_sha256": sha(args.manifest), "analyzer_sha256": sha(__file__),
            "checkpoint_reader_sha256": sha(Path(__file__).with_name("checkpoint_numpy.py")),
            "numpy": np.__version__, "totals": totals, "groups": groups, "test_evaluated": gate, "runs": audited,
            "limitations": ["Does not rerun frozen generators, regenerate training data or verify CUDA execution independently of the provider receipt.",
                            "Numeric utility is reconstructed from stored losses; full decoded arrays were not retained for every path.",
                            "Affine replay uses float64 NumPy and recorded float32 state; arithmetic tolerance is not machine-code proof.",
                            "Gate is a development criterion, not statistical significance or global optimality.",
                            "Fixed source binding and split coverage support the sealed-test control flow; no external process audit is inferred."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("result", "manifest", "source", "ridge-source", "protocol", "expected-result-sha", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        checked = audit(args)
    except Exception as exc:
        checked = {"complete": False, "failure": type(exc).__name__ + ": " + str(exc), "traceback": traceback.format_exc()}
    Path(args.output).write_text(json.dumps(checked, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: checked.get(k) for k in ("complete", "totals", "test_evaluated", "failure")}))
    raise SystemExit(0 if checked["complete"] else 4)
