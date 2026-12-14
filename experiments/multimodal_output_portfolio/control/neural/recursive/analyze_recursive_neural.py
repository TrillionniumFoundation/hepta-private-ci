#!/usr/bin/env python3
"""Independent NumPy audit of recorded conditional neural payoff trees.

No import of the generating runner and no Torch checkpoint evaluation. The
audit checks the declared finite model against its recorded U tables; it does
not certify real-world utility, accelerator provenance, or affordable planning.
"""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time

import numpy as np

SOURCE_SHA = "047a55c954ef0aee7e0748e07202e4f2026cb68cb5f13fed21961f4c8efb13f6"
PROTOCOL_SHA = "11679094e2819c2e166eb786633f675b55296760682c98a1e92dfa16fe9330f4"
INITIAL, ACTION, PRICE = 10368, (3504, 3504, 3600, 5328), .01/18336
BUDGETS = (13872, 17376, 25184)
PROFILES = {"neutral": (0., 0., 0.), "constant": (4., 4., 4.), "increasing": (2., 4., 8.)}
PATHS = [()] + [(a,) for a in range(4)] + list(itertools.product(range(4), repeat=2))
TOL = 3e-12


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Checks:
    def __init__(self):
        self.counts, self.maximum_error, self.failures = {}, {}, []

    def truth(self, group, condition, detail=""):
        self.counts[group] = self.counts.get(group, 0) + 1
        if not bool(condition):
            self.failures.append({"group": group, "detail": detail})
            if len(self.failures) >= 20:
                raise ValueError("twenty numerical/contract failures; further audit stopped")

    def close(self, group, actual, expected, tolerance=TOL):
        a, b = np.asarray(actual), np.asarray(expected)
        self.truth(group + "_shape", a.shape == b.shape, f"{a.shape} != {b.shape}")
        if a.shape != b.shape:
            return
        error = float(np.max(np.abs(a.astype(np.float64)-b.astype(np.float64)))) if a.size else 0.
        self.maximum_error[group] = max(self.maximum_error.get(group, 0.), error)
        self.truth(group, bool(np.isfinite(a).all() and np.isfinite(b).all() and error <= tolerance),
                   f"max_abs_error={error}, tolerance={tolerance}")

    def exact(self, group, actual, expected):
        self.truth(group, np.array_equal(actual, expected), "arrays differ")


def risk(values, probabilities, eta):
    """Independent min-anchored moment formula, not runner log-weight shifting."""
    x = np.asarray(values, dtype=np.float64)
    p = np.broadcast_to(np.asarray(probabilities, dtype=np.float64), x.shape)
    if eta == 0:
        return np.einsum("...i,...i->...", p, x)
    anchor = np.min(x, axis=-1)
    moment = np.einsum("...i,...i->...", p, np.exp(-eta*(x-anchor[..., None])))
    return anchor-np.log(moment)/eta


def receipt_risk(values, eta):
    """Implementation-specific float replay ONLY for saved-score tie order."""
    power = -math.log(2.0)-eta*np.asarray(values, dtype=np.float64)
    if eta == 0:
        return np.asarray(values, dtype=np.float64).sum(axis=-1)/2
    top = np.max(power, axis=-1, keepdims=True)
    return -(top[..., 0]+np.log(np.exp(power-top).sum(axis=-1)))/eta


def declared_graph():
    nodes = [dict(parent=-1, action=-1, sign=0, depth=0, spent=0)]
    child = np.full((73, 4, 2), -1, dtype=np.int16)
    for index in range(1, 73):
        if index <= 8:
            parent, offset, depth = 0, index-1, 1
        else:
            parent, offset, depth = 1+(index-9)//8, (index-9)%8, 2
        action, bit = divmod(offset, 2)
        child[parent, action, bit] = index
        nodes.append(dict(parent=parent, action=action, sign=(-1, 1)[bit], depth=depth,
                          spent=nodes[parent]["spent"]+ACTION[action]))
    return nodes, child


def data_audit(path, expected_nodes, expected_children, checks):
    with np.load(path, allow_pickle=False) as archive:
        data = {key: archive[key] for key in archive.files}
    expected_keys = {"true_factor_id", "visible_modality", "posterior", "log_likelihood",
                     "directions", "children", "node_depth", "node_spent"}
    expected_keys |= {f"{kind}_{m}" for kind in ("observation", "templates") for m in range(4)}
    checks.truth("data_keys", set(data) == expected_keys)
    checks.exact("mask_schedule", data["visible_modality"], np.repeat(np.arange(4), 8))
    checks.exact("child_graph", data["children"], expected_children)
    checks.exact("depth_graph", data["node_depth"], [node["depth"] for node in expected_nodes])
    checks.exact("cost_graph", data["node_spent"], [node["spent"] for node in expected_nodes])
    # Rebuild clean templates from factor geometry, then reproduce the declared float32 dictionary.
    factors = list(itertools.product(range(4), repeat=3))[:60]
    t = np.arange(32)/32
    grid = np.linspace(-1, 1, 6)
    yy, xx = np.meshgrid(grid, grid, indexing="ij")
    templates = [[], [], [], []]
    for a, b, c in factors:
        amp, phase, cx, cy = .4+.15*c, b/4, (a-1.5)/2, (b-1.5)/2
        templates[0].append(np.eye(8)[[a, b, c, (a+b+c)%8]].reshape(-1))
        templates[1].append(amp*np.sin(2*np.pi*((a+1)*t+phase)))
        templates[2].append((amp*np.exp(-((xx-cx)**2+(yy-cy)**2)/.25)).reshape(-1))
        templates[3].append(np.stack([
            amp*np.exp(-((xx-cx-.15*k*(c-1.5))**2+(yy-cy)**2)/.25)
            for k in range(3)]).reshape(-1))
    for m in range(4):
        template = np.asarray(templates[m], dtype=np.float32).astype(np.float64)
        checks.close("template_formula", data[f"templates_{m}"], template, 1e-7)
        checks.exact("template_float32_dictionary", data[f"templates_{m}"],
                     data[f"templates_{m}"].astype(np.float32).astype(np.float64))
    rng = np.random.default_rng(930101)
    ids = rng.integers(0, 60, size=32)
    checks.exact("input_factor_rng", data["true_factor_id"], ids)
    likelihood = np.zeros((32, 60), dtype=np.float64)
    for m in range(4):
        reference = data[f"templates_{m}"]
        visible = data["visible_modality"] == m
        draws = reference[ids] + .30*rng.normal(size=(32, reference.shape[1]))
        expected = np.zeros_like(draws)
        expected[visible] = draws[visible]
        checks.close("input_noise_rng", data[f"observation_{m}"], expected, 1e-14)
        for request in np.flatnonzero(visible):
            for target in range(60):
                delta = data[f"observation_{m}"][request]-reference[target]
                likelihood[request, target] = -float(np.dot(delta, delta))/.18
    checks.close("gaussian_log_likelihood", data["log_likelihood"], likelihood, 2e-11)
    # Normalize separately per conditioning input; no pooling across requests.
    posterior = np.empty_like(likelihood)
    for request, row in enumerate(likelihood):
        weights = [math.exp(float(x-max(row))) for x in row]
        posterior[request] = np.asarray(weights)/math.fsum(weights)
    checks.close("posterior", data["posterior"], posterior, 2e-13)
    checks.close("posterior_mass", data["posterior"].sum(axis=1), np.ones(32), 3e-15)
    checks.truth("posterior_positive", bool((data["posterior"] > 0).all()))
    directions = np.asarray([[math.cos((m+1)*(j+.5)*math.pi/12)*math.sqrt(1/6)
                              for j in range(12)] for m in range(4)])
    checks.close("directions_formula", data["directions"], directions, 2e-15)
    checks.close("directions_orthonormal", data["directions"]@data["directions"].T, np.eye(4), 3e-15)
    entropy = -np.sum(data["posterior"]*np.log(data["posterior"]), axis=1)
    report = [{"visible_modality": m, "requests": 8,
               "mean_entropy_nats": float(entropy[m*8:(m+1)*8].mean()),
               "mean_max_probability": float(data["posterior"][m*8:(m+1)*8].max(axis=1).mean())}
              for m in range(4)]
    return data, report

def audit_solution(archive, utility, posterior, nodes, children, profile, budget, sigma, checks):
    eta = PROFILES[profile]
    prefix = f"{profile}_{budget}__"
    fields = ("stop", "value", "action", "feasible", "open_values", "open_legal", "terminals",
              "flat_value", "expected_utility", "expected_net",
              "expected_generation_mac", "maximum_generation_mac")
    saved = {name: archive[prefix+name] for name in fields}
    spend = np.asarray([node["spent"] for node in nodes])
    feasible = INITIAL+spend <= budget
    checks.exact("feasible_nodes", saved["feasible"], feasible)
    checks.truth("action_dtype", np.issubdtype(saved["action"].dtype, np.integer))
    checks.truth("node_shapes", saved["value"].shape == saved["action"].shape == (73, 32))
    stop = np.stack([risk(utility[i], posterior, eta[node["depth"]])
                     for i, node in enumerate(nodes)])
    checks.close("stop_posterior_risk", saved["stop"], stop)
    optimal = stop.copy()
    optimal[~feasible] = 0.
    for index in range(72, -1, -1):
        if not feasible[index] or nodes[index]["depth"] == 2:
            continue
        for choice, cost in enumerate(ACTION):
            if INITIAL+spend[index]+cost <= budget:
                child = children[index, choice]
                q = risk(optimal[child].T, (.5, .5), eta[nodes[index]["depth"]])-PRICE*cost
                optimal[index] = np.maximum(optimal[index], q)
    checks.close("bellman_optimal_values", saved["value"], optimal)
    # Evaluate the actually selected policy separately; it must achieve the reported value.
    policy = stop.copy()
    policy[~feasible] = 0.
    exact_replay_mismatches, near_tie_mismatches = 0, 0
    for index in range(72, -1, -1):
        actual_action = saved["action"][index]
        if not feasible[index]:
            checks.exact("infeasible_sentinel", actual_action, np.full(32, -2))
            continue
        if nodes[index]["depth"] == 2:
            checks.exact("terminal_stop", actual_action, np.full(32, -1))
            continue
        scores = np.full((32, 5), -np.inf)
        scores[:, 0] = saved["stop"][index]
        for choice, cost in enumerate(ACTION):
            mask = actual_action == choice
            if INITIAL+spend[index]+cost > budget:
                checks.truth("chosen_action_feasible", not bool(mask.any()))
                continue
            child = children[index, choice]
            q = risk(policy[child].T, (.5, .5), eta[nodes[index]["depth"]])-PRICE*cost
            policy[index, mask] = q[mask]
            scores[:, choice+1] = receipt_risk(saved["value"][child].T, eta[nodes[index]["depth"]])-PRICE*cost
        checks.truth("action_domain", bool(np.all((actual_action >= -1) & (actual_action <= 3))))
        replay = scores.argmax(axis=1)-1
        mismatches = replay != actual_action
        exact_replay_mismatches += int(mismatches.sum())
        chosen = scores[np.arange(32), actual_action+1]
        gap = scores.max(axis=1)-chosen
        checks.truth("recorded_score_argmax", bool(np.all(gap <= TOL)),
                     f"largest saved-score regret {float(gap.max())}")
        near_tie_mismatches += int((mismatches & (gap <= TOL)).sum())
    checks.close("selected_policy_values", saved["value"], policy)
    # Directly unroll all 21 committed paths; no recursive call to the runner.
    committed = np.zeros((32, 21))
    legal = np.asarray([INITIAL+sum(ACTION[a] for a in path) <= budget for path in PATHS])
    for column, path in enumerate(PATHS):
        if not legal[column]:
            continue
        if len(path) == 0:
            value = stop[0]
        elif len(path) == 1:
            value = risk(stop[children[0, path[0]]].T, (.5, .5), eta[0])-PRICE*ACTION[path[0]]
        else:
            branches = []
            for child in children[0, path[0]]:
                continuation = stop[children[child, path[1]]].T
                branches.append(risk(continuation, (.5, .5), eta[1])-PRICE*ACTION[path[1]])
            value = risk(np.stack(branches, axis=1), (.5, .5), eta[0])-PRICE*ACTION[path[0]]
        committed[:, column] = value-PRICE*INITIAL
    checks.exact("committed_path_mask", saved["open_legal"], legal)
    checks.close("committed_path_values", saved["open_values"], committed)
    # Exhaust all 1+4*5*5 deterministic H2 policies, retaining only pathwise-legal ones.
    enum_best = stop[0]-PRICE*INITIAL
    enumerated = 1
    for first, first_cost in enumerate(ACTION):
        if INITIAL+first_cost > budget:
            continue
        allowed = [-1] + [second for second, cost in enumerate(ACTION)
                          if INITIAL+first_cost+cost <= budget]
        branch_values = []
        for child in children[0, first]:
            values = {-1: stop[child]}
            for second in allowed[1:]:
                values[second] = (risk(stop[children[child, second]].T, (.5, .5), eta[1])
                                  -PRICE*ACTION[second])
            branch_values.append(values)
        for left, right in itertools.product(allowed, repeat=2):
            q = risk(np.stack([branch_values[0][left], branch_values[1][right]], axis=1),
                     (.5, .5), eta[0])-PRICE*(INITIAL+first_cost)
            enum_best = np.maximum(enum_best, q)
            enumerated += 1
    total = optimal[0]-PRICE*INITIAL
    checks.close("all_policy_enumeration", saved["value"][0]-PRICE*INITIAL, enum_best)
    checks.truth("enumerated_policy_count", enumerated == {13872: 3, 17376: 21, 25184: 101}[budget])
    best_committed = committed[:, legal].max(axis=1)
    checks.truth("feedback_dominates_committed", bool(np.all(total+TOL >= best_committed)))
    if sigma == 0:
        checks.close("zero_noise_no_feedback_value", total, best_committed)
    # Follow all realized coin prefixes, without looking at hidden target or future coins.
    terminals = np.empty((32, 4), dtype=np.int16)
    for request in range(32):
        for column, bits in enumerate(itertools.product((0, 1), repeat=2)):
            current = 0
            for bit in bits:
                chosen = int(saved["action"][current, request])
                if chosen == -1:
                    break
                checks.truth("trace_legal_action", 0 <= chosen < 4)
                current = int(children[current, chosen, bit])
            terminals[request, column] = current
    checks.exact("chosen_terminal_nodes", saved["terminals"], terminals)
    costs = INITIAL+spend[terminals]
    checks.truth("every_coin_path_budget", bool(np.all(costs <= budget)))
    realized = utility[terminals, np.arange(32)[:, None], :]
    returns = realized-PRICE*costs[:, :, None]
    weights = np.broadcast_to(posterior[:, None, :]/4, returns.shape)
    checks.close("terminal_probability_mass", weights.sum(axis=(1, 2)), np.ones(32), 3e-15)
    flat = risk(returns.reshape(32, -1), weights.reshape(32, -1), eta[0])
    checks.close("recorded_flat_evaluation", saved["flat_value"], flat)
    if eta[0] == eta[1] == eta[2]:
        checks.close("constant_eta_tower", total, flat)
    expected_u = np.einsum("nkh,nkh->n", realized, weights)
    expected_net = np.einsum("nkh,nkh->n", returns, weights)
    checks.close("expected_quality", saved["expected_utility"], expected_u)
    checks.close("expected_net", saved["expected_net"], expected_net)
    checks.close("expected_mac", saved["expected_generation_mac"], costs.mean(axis=1), 0.)
    checks.exact("maximum_mac", saved["maximum_generation_mac"], costs.max(axis=1))
    baseline_correction = None
    if profile in ("neutral", "constant"):
        baseline = np.broadcast_to(np.asarray(utility[0], dtype=np.float64)[:, None, :]-PRICE*INITIAL, returns.shape)
        improvement = returns-baseline
        p = weights.reshape(32, -1)
        original_ce_gain = total-risk(baseline.reshape(32, -1), p, eta[0])
        naive_gain = risk(improvement.reshape(32, -1), p, eta[0])
        tilted = p*np.exp(-eta[0]*(baseline.reshape(32, -1)-baseline.min(axis=(1, 2))[:, None]))
        tilted /= tilted.sum(axis=1, keepdims=True)
        correct_gain = risk(improvement.reshape(32, -1), tilted, eta[0])
        checks.close("random_baseline_tilted_identity", original_ce_gain, correct_gain)
        if eta[0] == 0:
            checks.close("mean_baseline_linear_identity", original_ce_gain, naive_gain)
        baseline_correction = {
            "maximum_naive_ce_delta_error": float(np.abs(naive_gain-original_ce_gain).max()),
            "opposite_sign_requests": int(((naive_gain > TOL) & (original_ce_gain < -TOL)
                                          | (naive_gain < -TOL) & (original_ce_gain > TOL)).sum()),
            "tilted_measure_max_error": float(np.abs(correct_gain-original_ce_gain).max())}
    summary = dict(
        mean_value=float(total.mean()),
        feedback_minus_conditional_openloop=float((total-best_committed).mean()),
        flatten_difference_max=float(np.abs(total-flat).max()),
        mean_terminal_utility=float(expected_u.mean()),
        mean_terminal_net=float(expected_net.mean()),
        mean_generation_mac=float(costs.mean()), maximum_generation_mac=int(costs.max()),
        root_action_counts=np.bincount(saved["action"][0]+1, minlength=5).tolist())
    extra = dict(
        enumerated_feasible_policies=enumerated,
        requests_with_positive_feedback_value=int((total-best_committed > TOL).sum()),
        maximum_feedback_value=float((total-best_committed).max()),
        exact_float_replay_action_mismatches=exact_replay_mismatches,
        numerically_equivalent_tie_mismatches=near_tie_mismatches,
        random_baseline_correction=baseline_correction)
    return summary, extra

def audit_directory(args, checks):
    root = Path(args.results)
    result_path, manifest_path = root/"result.json", root/"artifact-manifest.json"
    result, manifest = json.loads(result_path.read_text()), json.loads(manifest_path.read_text())
    checks.truth("source_hash", sha(args.source) == SOURCE_SHA == result["source_sha256"])
    checks.truth("protocol_hash", sha(args.protocol) == PROTOCOL_SHA == result["protocol_sha256"])
    checks.truth("run_complete", result.get("complete") is True and "failure" not in result)
    checks.truth("protocol_name", result["protocol"] == "neural-conditional-recursive-v1")
    checks.truth("reported_cuda", result["device"] == "cuda" and bool(result["device_name"]))
    checks.truth("zero_training", result["training_steps"] == 0)
    checks.truth("profiles", result["profiles"] == {key: list(value) for key, value in PROFILES.items()})
    checks.truth("budgets", result["budgets"] == list(BUDGETS))
    checks.truth("perturbations", result["noise_norms"] == [0., .05, .2])
    checks.truth("fixed_paths", result["paths"] == [list(p) for p in PATHS])
    checks.truth("initial_cost", result["initial_mac"] == INITIAL)
    checks.truth("action_costs", result["action_macs"] == list(ACTION))
    checks.truth("absolute_price", result["kappa"] == PRICE)
    checks.truth("request_count", result["requests"] == 32)
    bindings = {}
    for entry in manifest["files"]:
        name = entry["path"]
        if Path(name).name != name or name in bindings:
            raise ValueError("noncanonical or duplicate manifest path")
        path = root/name
        checks.truth("manifest_bytes", path.stat().st_size == entry["bytes"], name)
        checks.truth("manifest_sha256", sha(path) == entry["sha256"], name)
        bindings[name] = entry
    checks.truth("manifest_member_count", len(bindings) == 38)
    checks.truth("data_binding", sha(root/"conditional_data.npz") == result["data_sha256"])
    nodes, children = declared_graph()
    checks.truth("declared_nodes", result["nodes"] == nodes)
    data, information = data_audit(root/"conditional_data.npz", nodes, children, checks)
    rows, seen, noise_files, anchors = [], set(), set(), {}
    total_macs = total_calls = 0
    enumeration_seconds = 0.
    forward_per_tree = 32*(INITIAL+18*sum(ACTION))
    expected_fields = ("stop", "value", "action", "feasible", "open_values", "open_legal",
                       "terminals", "flat_value", "expected_utility", "expected_net",
                       "expected_generation_mac", "maximum_generation_mac")
    for run in result["runs"]:
        key = (run["seed"], run["mode"], run["arm"])
        checks.truth("unique_model", key not in seen)
        seen.add(key)
        checks.truth("tensor_hash_format", len(run["tensor_sha256"]) == 64)
        checks.truth("noise_run_count", len(run["noise_runs"]) == 3)
        checks.truth("noise_order", [r["noise_norm"] for r in run["noise_runs"]] == [0., .05, .2])
        for noise_run in run["noise_runs"]:
            sigma, name = noise_run["noise_norm"], noise_run["tree_file"]
            expected_name = f"tree_{key[0]}_{key[1]}_{key[2]}_{str(sigma).replace('.', 'p')}.npz"
            checks.truth("tree_name", name == expected_name and name not in noise_files)
            noise_files.add(name)
            checks.truth("tree_binding", name in bindings and sha(root/name) == noise_run["tree_sha256"])
            checks.truth("tree_bytes", (root/name).stat().st_size == noise_run["tree_bytes"])
            meter = noise_run["enumeration"]
            checks.truth("tree_forward_macs", meter["forward_dense_macs"] == forward_per_tree)
            checks.truth("tree_linear_calls", meter["linear_calls"] == 18+72*9)
            checks.truth("tree_no_training_macs", meter["training_dense_macs"] == 0)
            checks.truth("tree_elapsed", math.isfinite(meter["seconds"]) and meter["seconds"] >= 0)
            enumeration_seconds += meter["seconds"]
            checks.truth("zero_identity_macs",
                         noise_run["zero_noise_identity_mac"] == (32*sum(ACTION) if sigma == 0 else 0))
            checks.truth("planning_per_input", noise_run["enumerated_forward_mac_per_input"] == forward_per_tree/32)
            checks.truth("planner_over_budget",
                         noise_run["planning_forward_alone_exceeds_all_generation_budgets"] is True)
            with np.load(root/name, allow_pickle=False) as archive:
                expected_keys = {"utility"} | {
                    f"{profile}_{budget}__{field}"
                    for profile, budget, field in itertools.product(PROFILES, BUDGETS, expected_fields)}
                checks.truth("tree_array_keys", set(archive.files) == expected_keys)
                utility = archive["utility"]
                checks.truth("utility_shape", utility.shape == (73, 32, 60))
                checks.truth("utility_bounds", bool(np.isfinite(utility).all() and
                                                    np.all((utility >= 0) & (utility <= 1))))
                base_key = key[:2]
                if base_key in anchors:
                    checks.exact("frozen_initial_anchor", utility[0], anchors[base_key])
                else:
                    anchors[base_key] = utility[0].copy()
                if sigma == 0:
                    grouped = {}
                    paths = [()]
                    for index, node in enumerate(nodes):
                        if index:
                            paths.append(paths[node["parent"]] + (node["action"],))
                        path = paths[index]
                        if path in grouped:
                            checks.exact("zero_noise_duplicate_states", utility[index], utility[grouped[path]])
                        else:
                            grouped[path] = index
                summaries = {(r["profile"], r["budget"]): r for r in noise_run["summaries"]}
                checks.truth("summary_count", len(noise_run["summaries"]) == len(summaries) == 9)
                for profile, budget in itertools.product(PROFILES, BUDGETS):
                    summary, extra = audit_solution(archive, utility, data["posterior"], nodes,
                                                     children, profile, budget, sigma, checks)
                    for field, value in summary.items():
                        if field == "root_action_counts":
                            checks.exact("summary_action_counts", summaries[(profile, budget)][field], value)
                        else:
                            checks.close("summary_"+field, summaries[(profile, budget)][field], value)
                    rows.append(dict(seed=key[0], mode=key[1], arm=key[2], noise_norm=sigma,
                                     profile=profile, budget=budget, **summary, **extra))
        final_meter = run["meter_final"]
        expected_mac = 3*forward_per_tree+32*sum(ACTION)
        expected_calls = 3*(18+72*9)+4*9
        checks.truth("model_total_forward", final_meter["forward_dense_macs"] == expected_mac)
        checks.truth("model_total_calls", final_meter["linear_calls"] == expected_calls)
        checks.truth("model_total_training", final_meter["training_dense_macs"] == 0)
        total_macs += final_meter["forward_dense_macs"]
        total_calls += final_meter["linear_calls"]
    checks.truth("all_twelve_models", seen == set(itertools.product((11, 23, 37),
                                                                 ("hepta", "ordinary"),
                                                                 ("latest", "initial_only"))))
    checks.truth("all_tree_files", len(noise_files) == 36)
    checks.truth("manifest_complete_set", set(bindings) == noise_files | {"result.json", "conditional_data.npz"})
    checks.truth("all_summaries", len(rows) == 324)
    checks.truth("elapsed_contains_phases", result["elapsed_seconds"]+.01 >= enumeration_seconds)
    return dict(input_result_sha256=sha(result_path), input_manifest_sha256=sha(manifest_path),
                source_sha256=SOURCE_SHA, protocol_sha256=PROTOCOL_SHA,
                source_reported_device=result["device_name"], posterior_by_input_modality=information,
                actual_recorded_forward_macs=total_macs, actual_recorded_linear_calls=total_calls,
                recorded_enumeration_seconds=enumeration_seconds,
                reference_forward_macs_per_input=forward_per_tree/32,
                summaries=rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source", default=str(Path(__file__).with_name("run_recursive_neural.py")))
    parser.add_argument("--protocol", default=str(Path(__file__).with_name("PROTOCOL.md")))
    args = parser.parse_args()
    checks, started = Checks(), time.perf_counter()
    report = dict(schema="neural-recursive-independent-audit-v1", complete=False,
                  analyzer_sha256=sha(__file__), python=platform.python_version(),
                  numpy=np.__version__, platform=platform.system())
    try:
        report.update(audit_directory(args, checks))
        report["complete"] = not checks.failures
    except Exception as error:
        report["exception"] = type(error).__name__+": "+str(error)
    report.update(check_counts=checks.counts, maximum_absolute_errors=checks.maximum_error,
                  failures=checks.failures, seconds=time.perf_counter()-started,
                  limits=[
                      "Finite recorded-payoff reference, not a learned or deployable controller.",
                      "U tables are not regenerated from Torch checkpoints in this audit.",
                      "Input weight loading and unchanged tensors are frozen-source assertions, not repeated here.",
                      "Reported accelerator identity requires the external runtime receipt.",
                      "Linear MAC omits nonlinear functions, risk/posterior work and data movement.",
                      "The full enumerating planner exceeds every stated generation-only budget.",
                      "Floating point numerical checks are not directed-rounding proofs.",
                      "Variable eta uses immediate STOP settlement; raw values across profiles are not capability scores.",
                      "Known synthetic prior and utility are not calibrated real-world preferences."])
    Path(args.output).write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(dict(complete=report["complete"], failures=len(checks.failures),
                          exception=report.get("exception"), seconds=report["seconds"])))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
