#!/usr/bin/env python3
"""Revalue frozen neural payoff trees under fixed-T STOP settlement.

This diagnostic is not training and does not rerun the neural generator.
Run only after the manifest-bound independent original audit has passed.
The protocol was frozen before the actual payoff tables were inspected.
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

RUNNER_SHA = "047a55c954ef0aee7e0748e07202e4f2026cb68cb5f13fed21961f4c8efb13f6"
ORIGINAL_PROTOCOL_SHA = "11679094e2819c2e166eb786633f675b55296760682c98a1e92dfa16fe9330f4"
AUDITOR_SHA = "30aa563d8c523ba50204b0687d74875df4b7891d176e1d7b6d3584bd970e79c6"
FIXED_PROTOCOL_BLOB = "ae5fde87bfacf4285436d01f590f35ccb3c07cb7"
INITIAL, ACTION, PRICE = 10368, (3504, 3504, 3600, 5328), .01/18336
BUDGETS = (13872, 17376, 25184)
PROFILES = {"neutral": (0., 0., 0.), "constant": (4., 4., 4.), "increasing": (2., 4., 8.)}
PATHS = [()] + [(a,) for a in range(4)] + list(itertools.product(range(4), repeat=2))
TOL = 3e-12


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def blob_sha(path):
    raw = Path(path).read_bytes()
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


class Checks:
    def __init__(self):
        self.counts, self.maximum_error, self.failures = {}, {}, []

    def truth(self, group, condition, detail=""):
        self.counts[group] = self.counts.get(group, 0)+1
        if not bool(condition):
            self.failures.append({"group": group, "detail": detail})
            if len(self.failures) >= 20:
                raise ValueError("twenty validation failures; stopped")

    def close(self, group, actual, expected, tolerance=TOL):
        a, b = np.asarray(actual), np.asarray(expected)
        self.truth(group+"_shape", a.shape == b.shape, f"{a.shape} != {b.shape}")
        if a.shape != b.shape:
            return
        error = float(np.max(np.abs(a.astype(np.float64)-b.astype(np.float64)))) if a.size else 0.
        self.maximum_error[group] = max(self.maximum_error.get(group, 0.), error)
        self.truth(group, bool(np.isfinite(a).all() and np.isfinite(b).all()
                              and error <= tolerance), f"error={error}, tolerance={tolerance}")

    def leq(self, group, lower, upper, tolerance=TOL):
        a, b = np.broadcast_arrays(np.asarray(lower, dtype=np.float64),
                                   np.asarray(upper, dtype=np.float64))
        violation = max(0., float(np.max(a-b))) if a.size else 0.
        self.maximum_error[group] = max(self.maximum_error.get(group, 0.), violation)
        self.truth(group, bool(np.isfinite(a).all() and np.isfinite(b).all()
                              and violation <= tolerance), f"order_violation={violation}")


def risk(values, probabilities, eta):
    x = np.asarray(values, dtype=np.float64)
    p = np.broadcast_to(np.asarray(probabilities, dtype=np.float64), x.shape)
    if eta == 0:
        return np.einsum("...h,...h->...", p, x)
    anchor = x.min(axis=-1)
    moment = np.einsum("...h,...h->...", p, np.exp(-eta*(x-anchor[..., None])))
    return anchor-np.log(moment)/eta


def graph():
    nodes = [dict(parent=-1, action=-1, sign=0, depth=0, spent=0)]
    children = np.full((73, 4, 2), -1, dtype=np.int16)
    for i in range(1, 73):
        parent, offset, depth = (0, i-1, 1) if i <= 8 else (1+(i-9)//8, (i-9)%8, 2)
        action, bit = divmod(offset, 2)
        children[parent, action, bit] = i
        nodes.append(dict(parent=parent, action=action, sign=(-1, 1)[bit], depth=depth,
                          spent=nodes[parent]["spent"]+ACTION[action]))
    return nodes, children


def committed_values(stop, children, eta, budget):
    """Direct unrolling of the 21 paths, independent of optimizing the DP."""
    n = stop.shape[1]
    values = np.zeros((n, len(PATHS)), dtype=np.float64)
    legal = np.asarray([INITIAL+sum(ACTION[a] for a in path) <= budget for path in PATHS])
    for column, path in enumerate(PATHS):
        if not legal[column]:
            continue
        if not path:
            v = stop[0]
        elif len(path) == 1:
            v = risk(stop[children[0, path[0]]].T, (.5, .5), eta[0])-PRICE*ACTION[path[0]]
        else:
            branches = [risk(stop[children[c, path[1]]].T, (.5, .5), eta[1])
                        -PRICE*ACTION[path[1]] for c in children[0, path[0]]]
            v = risk(np.stack(branches, axis=1), (.5, .5), eta[0])-PRICE*ACTION[path[0]]
        values[:, column] = v-PRICE*INITIAL
    return values, legal


def exhaustive_policy_value(stop, children, eta, budget):
    """Enumerate all legal root/left/right deterministic policies."""
    best, count = stop[0]-PRICE*INITIAL, 1
    for first, price in enumerate(ACTION):
        if INITIAL+price > budget:
            continue
        second = [-1]+[a for a, cost in enumerate(ACTION) if INITIAL+price+cost <= budget]
        branch = []
        for child in children[0, first]:
            choices = {-1: stop[child]}
            for a in second[1:]:
                choices[a] = risk(stop[children[child, a]].T, (.5, .5), eta[1])-PRICE*ACTION[a]
            branch.append(choices)
        for left, right in itertools.product(second, repeat=2):
            v = risk(np.stack([branch[0][left], branch[1][right]], axis=1),
                     (.5, .5), eta[0])-PRICE*(INITIAL+price)
            best = np.maximum(best, v)
            count += 1
    return best, count


def evaluate_actions(stop, actions, nodes, children, eta, feasible, checks):
    value = stop.copy()
    value[~feasible] = 0.
    for index in range(72, -1, -1):
        if not feasible[index]:
            checks.truth("policy_infeasible_sentinel", bool(np.all(actions[index] == -2)))
            continue
        checks.truth("policy_action_domain", bool(np.all((actions[index] >= -1) & (actions[index] <= 3))))
        if nodes[index]["depth"] == 2:
            checks.truth("policy_leaf_stop", bool(np.all(actions[index] == -1)))
            continue
        for a, price in enumerate(ACTION):
            mask = actions[index] == a
            if not mask.any():
                continue
            child = children[index, a]
            checks.truth("policy_child_feasible", bool(feasible[child].all()))
            q = risk(value[child].T, (.5, .5), eta[nodes[index]["depth"]])-PRICE*price
            value[index, mask] = q[mask]
    return value


def trace(actions, utility, posterior, nodes, children, eta, budget, checks):
    n = utility.shape[1]
    terminals = np.empty((n, 4), dtype=np.int16)
    for request in range(n):
        for column, bits in enumerate(itertools.product((0, 1), repeat=2)):
            current = 0
            for bit in bits:
                a = int(actions[current, request])
                if a == -1:
                    break
                checks.truth("trace_action", 0 <= a < 4)
                current = int(children[current, a, bit])
            terminals[request, column] = current
    spent = np.asarray([node["spent"] for node in nodes])
    depth = np.asarray([node["depth"] for node in nodes])
    cost = INITIAL+spent[terminals]
    checks.truth("trace_budget", bool(np.all(cost <= budget)))
    u = np.asarray(utility[terminals, np.arange(n)[:, None], :], dtype=np.float64)
    net = u-PRICE*cost[:, :, None]
    weights = np.broadcast_to(posterior[:, None, :]/4, net.shape)
    checks.close("terminal_mass", weights.sum(axis=(1, 2)), np.ones(n), 3e-15)
    return dict(terminals=terminals,
                flat_value=risk(net.reshape(n, -1), weights.reshape(n, -1), eta[0]),
                expected_utility=np.einsum("nkh,nkh->n", weights, u),
                expected_net=np.einsum("nkh,nkh->n", weights, net),
                expected_generation_mac=cost.mean(axis=1),
                maximum_generation_mac=cost.max(axis=1),
                generation_mac_by_coin=cost,
                action_count_by_coin=depth[terminals])


def solve_contract(utility, posterior, nodes, children, eta, budget, fixed, checks):
    if fixed:
        stop = risk(utility, posterior[None, :, :], eta[-1])
    else:
        stop = np.stack([risk(utility[i], posterior, eta[node["depth"]])
                         for i, node in enumerate(nodes)])
    spent = np.asarray([node["spent"] for node in nodes])
    feasible = INITIAL+spent <= budget
    n = utility.shape[1]
    value, actions = stop.copy(), np.full((73, n), -1, dtype=np.int8)
    value[~feasible], actions[~feasible] = 0., -2
    for index in range(72, -1, -1):
        if not feasible[index] or nodes[index]["depth"] == 2:
            continue
        scores = np.full((n, 5), -np.inf)
        scores[:, 0] = stop[index]
        for a, price in enumerate(ACTION):
            if INITIAL+spent[index]+price <= budget:
                scores[:, a+1] = (risk(value[children[index, a]].T, (.5, .5),
                                      eta[nodes[index]["depth"]])-PRICE*price)
        chosen = scores.argmax(axis=1)
        actions[index] = chosen-1
        value[index] = scores[np.arange(n), chosen]
    selected = evaluate_actions(stop, actions, nodes, children, eta, feasible, checks)
    checks.close("selected_policy_value", value, selected)
    paths, legal = committed_values(stop, children, eta, budget)
    exhaustive, count = exhaustive_policy_value(stop, children, eta, budget)
    total = value[0]-PRICE*INITIAL
    checks.close("exhaustive_policy_optimum", total, exhaustive)
    checks.truth("exhaustive_policy_count", count == {13872: 3, 17376: 21, 25184: 101}[budget])
    checks.leq("feedback_dominates_committed", paths[:, legal].max(axis=1), total)
    out = dict(stop=stop, value=value, action=actions, feasible=feasible,
               open_values=paths, open_legal=legal)
    out.update(trace(actions, utility, posterior, nodes, children, eta, budget, checks))
    if eta[0] == eta[1] == eta[2]:
        checks.close("constant_eta_tower", out["flat_value"], total)
    return out


def contract_summary(solution):
    legal = solution["open_legal"]
    paths = solution["open_values"][:, legal]
    legal_ids = np.flatnonzero(legal)
    means = paths.mean(axis=0)
    best_id = int(legal_ids[means.argmax()])
    by_input = paths.max(axis=1)
    total = solution["value"][0]-PRICE*INITIAL
    fixed, conditioned, dynamic = float(means.max()), float(by_input.mean()), float(total.mean())
    advantage = total-by_input
    return dict(F_empirical_fixed_path_oracle=fixed, C_conditional_path_oracle=conditioned,
                D_feedback_oracle=dynamic, empirical_fixed_path_id=best_id,
                empirical_fixed_path=list(PATHS[best_id]),
                contextual_input_adaptation=conditioned-fixed,
                future_generation_feedback=dynamic-conditioned,
                full_adaptation=dynamic-fixed,
                optimistic_extra_mac_ceiling_vs_conditional=(dynamic-conditioned)/PRICE,
                optimistic_extra_mac_ceiling_vs_empirical_fixed=(dynamic-fixed)/PRICE,
                requests_with_positive_feedback=int((advantage > TOL).sum()),
                maximum_feedback_value=float(advantage.max()),
                mean_terminal_utility=float(solution["expected_utility"].mean()),
                mean_terminal_net=float(solution["expected_net"].mean()),
                mean_generation_mac=float(solution["expected_generation_mac"].mean()),
                maximum_generation_mac=int(solution["maximum_generation_mac"].max()),
                mean_action_count=float(solution["action_count_by_coin"].mean()),
                root_action_counts=np.bincount(solution["action"][0]+1, minlength=5).tolist(),
                flatten_difference_max=float(np.abs(total-solution["flat_value"]).max()))


def compare_contracts(original, fixed, utility, posterior, nodes, children,
                      eta, budget, sigma, checks):
    feasible, legal = fixed["feasible"], fixed["open_legal"]
    checks.truth("unchanged_feasible", np.array_equal(feasible, original["feasible"]))
    checks.truth("unchanged_path_mask", np.array_equal(legal, original["open_legal"]))
    if eta[0] == eta[1] == eta[2]:
        for field in ("stop", "value", "open_values"):
            checks.close("unchanged_"+field, fixed[field], original[field])
    else:
        checks.leq("fixed_stop_nonincreasing", fixed["stop"], original["stop"])
        checks.leq("fixed_dp_nonincreasing", fixed["value"][feasible], original["value"][feasible])
        checks.leq("fixed_path_nonincreasing", fixed["open_values"][:, legal],
                   original["open_values"][:, legal])
    for label, solution in (("original", original), ("fixed", fixed)):
        total = solution["value"][0]-PRICE*INITIAL
        best = solution["open_values"][:, legal].max(axis=1)
        checks.leq(label+"_dominates_committed", best, total)
        if sigma == 0:
            checks.close(label+"_zero_noise_no_feedback", total, best)
    # Separate repricing the same old policy from optimizing under the new contract.
    repriced = evaluate_actions(fixed["stop"], original["action"], nodes, children,
                                eta, feasible, checks)
    checks.leq("repriced_old_policy_not_better_than_fixed_optimum",
               repriced[feasible], fixed["value"][feasible])
    if eta[0] == eta[1] == eta[2]:
        checks.close("unchanged_old_policy_valuation", repriced, original["value"])
    else:
        checks.leq("same_old_policy_repricing_nonpositive",
                   repriced[feasible], original["value"][feasible])
    changes = (fixed["action"] != original["action"]) & feasible[:, None]
    local_regret = np.zeros_like(fixed["value"])
    for index, node in enumerate(nodes):
        if not feasible[index] or node["depth"] == 2:
            continue
        old_score = fixed["stop"][index].copy()
        for a, price in enumerate(ACTION):
            selected = original["action"][index] == a
            if selected.any():
                child = children[index, a]
                checks.truth("old_policy_child_legal", bool(feasible[child].all()))
                q = risk(fixed["value"][child].T, (.5, .5), eta[node["depth"]])-PRICE*price
                old_score[selected] = q[selected]
        local_regret[index] = fixed["value"][index]-old_score
    if eta[0] == eta[1] == eta[2]:
        checks.leq("unchanged_contract_only_numeric_tie_changes", local_regret[feasible], TOL, 0.)
    old_summary, new_summary = contract_summary(original), contract_summary(fixed)
    for label, row in (("original", old_summary), ("fixed", new_summary)):
        checks.close(label+"_adaptation_identity", row["full_adaptation"],
                     row["contextual_input_adaptation"]+row["future_generation_feedback"])
        checks.leq(label+"_nonnegative_contextual_adaptation", 0., row["contextual_input_adaptation"])
        checks.leq(label+"_nonnegative_future_feedback", 0., row["future_generation_feedback"])
    differences = {key: new_summary[key]-old_summary[key] for key in (
        "F_empirical_fixed_path_oracle", "C_conditional_path_oracle", "D_feedback_oracle",
        "contextual_input_adaptation", "future_generation_feedback", "full_adaptation",
        "mean_terminal_utility", "mean_terminal_net", "mean_generation_mac", "mean_action_count")}
    repricing = repriced[0]-original["value"][0]
    reoptimization = fixed["value"][0]-repriced[0]
    checks.close("repricing_reoptimization_identity",
                 fixed["value"][0]-original["value"][0], repricing+reoptimization)
    differences.update(root_action_changes=int(changes[0].sum()),
                       feasible_node_action_changes=int(changes.sum()),
                       root_changes_with_strict_local_regret=int((changes[0] & (local_regret[0] > TOL)).sum()),
                       root_changes_with_numeric_tie=int((changes[0] & (local_regret[0] <= TOL)).sum()),
                       maximum_old_action_local_regret=float(local_regret[feasible].max()),
                       mean_same_old_policy_repricing=float(repricing.mean()),
                       mean_reoptimization_gain_under_fixed_contract=float(reoptimization.mean()))
    extra = dict(original_policy_fixed_value=repriced,
                 original_action_local_regret_under_fixed=local_regret,
                 selected_action_changes=changes,
                 original_root_value=original["value"][0]-PRICE*INITIAL,
                 original_best_committed=original["open_values"][:, legal].max(axis=1),
                 same_old_policy_repricing=repricing, fixed_contract_reoptimization_gain=reoptimization)
    return dict(immediate_settlement=old_summary, fixed_T_settlement=new_summary,
                fixed_minus_immediate=differences), extra

def audited_inputs(args, checks):
    root = Path(args.results)
    result_path, manifest_path = root/"result.json", root/"artifact-manifest.json"
    original_audit = json.loads(Path(args.original_audit).read_text())
    result = json.loads(result_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    checks.truth("frozen_diagnostic_protocol", blob_sha(args.protocol) == FIXED_PROTOCOL_BLOB)
    checks.truth("original_audit_schema", original_audit.get("schema") == "neural-recursive-independent-audit-v1")
    checks.truth("original_audit_complete", original_audit.get("complete") is True
                 and not original_audit.get("failures") and not original_audit.get("exception"))
    checks.truth("original_auditor_binding", original_audit.get("analyzer_sha256") == AUDITOR_SHA
                 and sha(args.auditor_source) == AUDITOR_SHA)
    checks.truth("original_runner_binding", original_audit.get("source_sha256") == RUNNER_SHA
                 and result.get("source_sha256") == RUNNER_SHA)
    checks.truth("original_protocol_binding", original_audit.get("protocol_sha256") == ORIGINAL_PROTOCOL_SHA
                 and result.get("protocol_sha256") == ORIGINAL_PROTOCOL_SHA)
    checks.truth("same_result_as_audited", original_audit.get("input_result_sha256") == sha(result_path))
    checks.truth("same_manifest_as_audited", original_audit.get("input_manifest_sha256") == sha(manifest_path))
    bindings = {}
    for entry in manifest["files"]:
        name = entry["path"]
        if Path(name).name != name or name in bindings:
            raise ValueError("noncanonical or duplicate input manifest path")
        checks.truth("input_manifest_bytes", (root/name).stat().st_size == entry["bytes"], name)
        checks.truth("input_manifest_sha256", sha(root/name) == entry["sha256"], name)
        bindings[name] = entry
    checks.truth("input_manifest_count", len(bindings) == 38)
    if checks.failures:
        raise ValueError("original audit or frozen input binding failed")
    nodes, children = graph()
    checks.truth("same_declared_graph", result["nodes"] == nodes)
    with np.load(root/"conditional_data.npz", allow_pickle=False) as data:
        posterior = data["posterior"]
        checks.close("posterior_mass", posterior.sum(axis=1), np.ones(32), 3e-15)
        checks.truth("posterior_shape_and_domain", posterior.shape == (32, 60)
                     and bool(np.isfinite(posterior).all() and np.all(posterior > 0)))
        checks.truth("same_child_graph", np.array_equal(children, data["children"]))
    return result, posterior, nodes, children, dict(
        input_result_sha256=sha(result_path),
        input_manifest_sha256=sha(manifest_path),
        original_audit_sha256=sha(args.original_audit),
        original_auditor_sha256=AUDITOR_SHA,
        original_runner_sha256=RUNNER_SHA,
        original_protocol_sha256=ORIGINAL_PROTOCOL_SHA,
        fixed_protocol_sha256=sha(args.protocol),
        fixed_protocol_git_blob=FIXED_PROTOCOL_BLOB)


def aggregate_rows(rows):
    groups = []
    for profile, sigma, budget in itertools.product(PROFILES, (0., .05, .2), BUDGETS):
        subset = [row for row in rows if row["profile"] == profile
                  and row["noise_norm"] == sigma and row["budget"] == budget]
        entry = dict(profile=profile, noise_norm=sigma, budget=budget, models=len(subset))
        for contract in ("immediate_settlement", "fixed_T_settlement"):
            entry[contract] = {}
            for metric in ("D_feedback_oracle", "contextual_input_adaptation",
                           "future_generation_feedback", "full_adaptation",
                           "optimistic_extra_mac_ceiling_vs_conditional",
                           "optimistic_extra_mac_ceiling_vs_empirical_fixed",
                           "mean_terminal_utility", "mean_terminal_net", "mean_generation_mac"):
                values = np.asarray([row[contract][metric] for row in subset], dtype=np.float64)
                entry[contract][metric] = dict(mean=float(values.mean()), minimum=float(values.min()),
                                                maximum=float(values.max()))
        entry["fixed_minus_immediate"] = {}
        for metric in ("D_feedback_oracle", "future_generation_feedback", "mean_terminal_utility",
                       "mean_terminal_net", "mean_generation_mac", "mean_same_old_policy_repricing",
                       "mean_reoptimization_gain_under_fixed_contract"):
            values = np.asarray([row["fixed_minus_immediate"][metric] for row in subset])
            entry["fixed_minus_immediate"][metric] = dict(mean=float(values.mean()),
                                                         minimum=float(values.min()), maximum=float(values.max()))
        entry["root_action_changes"] = sum(row["fixed_minus_immediate"]["root_action_changes"] for row in subset)
        groups.append(entry)
    return groups


def diagnose(args, checks):
    result, posterior, nodes, children, report = audited_inputs(args, checks)
    output = Path(args.output_dir)
    rows, files, seen = [], [], set()
    original_fields = ("stop", "value", "action", "feasible", "open_values", "open_legal")
    expected_models = set(itertools.product((11, 23, 37), ("hepta", "ordinary"), ("latest", "initial_only")))
    for run in result["runs"]:
        key = (run["seed"], run["mode"], run["arm"])
        checks.truth("unique_model", key not in seen)
        seen.add(key)
        checks.truth("all_noise_norms", [x["noise_norm"] for x in run["noise_runs"]] == [0., .05, .2])
        for noise_run in run["noise_runs"]:
            sigma, filename = noise_run["noise_norm"], noise_run["tree_file"]
            arrays = {}
            with np.load(Path(args.results)/filename, allow_pickle=False) as archive:
                utility = archive["utility"]
                checks.truth("utility_shape_and_domain", utility.shape == (73, 32, 60)
                             and bool(np.isfinite(utility).all() and np.all((utility >= 0) & (utility <= 1))))
                for profile, eta in PROFILES.items():
                    for budget in BUDGETS:
                        prefix = f"{profile}_{budget}__"
                        original = {field: archive[prefix+field] for field in original_fields}
                        original.update(trace(original["action"], utility, posterior, nodes, children,
                                              eta, budget, checks))
                        # All recomputed original trace quantities remain bound to the audited table.
                        for field in ("terminals", "flat_value", "expected_utility", "expected_net",
                                      "expected_generation_mac", "maximum_generation_mac"):
                            checks.close("original_trace_"+field, original[field], archive[prefix+field])
                        reference = solve_contract(utility, posterior, nodes, children, eta, budget,
                                                   False, checks)
                        for field in ("stop", "value", "open_values"):
                            checks.close("original_reference_"+field, reference[field], original[field])
                        fixed = solve_contract(utility, posterior, nodes, children, eta, budget,
                                               True, checks)
                        comparison, extra = compare_contracts(original, fixed, utility, posterior,
                                                               nodes, children, eta, budget, sigma, checks)
                        rows.append(dict(seed=key[0], mode=key[1], arm=key[2], noise_norm=sigma,
                                         profile=profile, budget=budget, **comparison))
                        arrays.update({prefix+field: value for field, value in fixed.items()})
                        arrays.update({prefix+field: value for field, value in extra.items()})
            name = "fixed_settlement_"+filename
            destination = output/name
            np.savez_compressed(destination, **arrays)
            files.append(dict(path=name, bytes=destination.stat().st_size, sha256=sha(destination),
                              source_tree=filename, source_tree_sha256=noise_run["tree_sha256"]))
    checks.truth("all_models", seen == expected_models)
    checks.truth("all_groups", len(rows) == 324)
    checks.truth("all_output_arrays", len(files) == 36)
    report.update(summaries=rows, descriptive_groups=aggregate_rows(rows), array_files=files,
                  group_count=len(rows), array_file_count=len(files),
                  source_reported_device=result["device_name"],
                  new_training_steps=0, new_neural_forward_calls=0,
                  reference_planner_forward_macs_per_input=INITIAL+18*sum(ACTION),
                  posterior_and_controller_costs="Not free; not a deployed budget certificate.",
                  uncertainty="Finite deterministic diagnostic; model-group ranges are not confidence intervals.")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--original-audit", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--protocol", default=str(Path(__file__).with_name("FIXED_SETTLEMENT_PROTOCOL.md")))
    parser.add_argument("--auditor-source", default=str(Path(__file__).with_name("analyze_recursive_neural.py")))
    args = parser.parse_args()
    output = Path(args.output_dir)
    if output.resolve() == Path(args.results).resolve():
        raise ValueError("diagnostic output must be separate from frozen input")
    if output.exists() and any(output.iterdir()):
        raise ValueError("refusing to overwrite a nonempty diagnostic directory")
    output.mkdir(parents=True, exist_ok=True)
    started, checks = time.perf_counter(), Checks()
    report = dict(schema="neural-recursive-fixed-settlement-diagnostic-v1", complete=False,
                  analyzer_sha256=sha(__file__), python=platform.python_version(), numpy=np.__version__,
                  tolerance=TOL, fixed_terminal_stage=2, eta_profiles=PROFILES,
                  cash_price_per_linear_mac=PRICE)
    try:
        report.update(diagnose(args, checks))
        report["complete"] = not checks.failures
    except Exception as error:
        report["exception"] = type(error).__name__+": "+str(error)
    report.update(check_counts=checks.counts, maximum_absolute_errors=checks.maximum_error,
                  failures=checks.failures, seconds=time.perf_counter()-started,
                  limitations=[
                      "Revaluation of frozen U tables, not training or a new generator-quality result.",
                      "Original immediate-settlement artifacts remain unchanged.",
                      "Fixed T has no new information, no future generation after STOP, and no modeled waiting cost.",
                      "Raw values under different eta profiles are not capability scores.",
                      "F is an empirical fixed-path oracle on these same 32 inputs, not a held-out trained baseline.",
                      "The MAC ceiling assumes a deterministic additional query cost and is optimistic.",
                      "Paid querying changes the remaining feasible generation set.",
                      "Full enumeration costs 297216 Linear MAC per input, above every generation-only budget.",
                      "Nonlinear operations, posterior computation, CE arithmetic, latency and memory are unpriced.",
                      "Float64 tolerances are not outward-rounded formal certificates."])
    result_path = output/"analysis.json"
    result_path.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    members = [dict(path=row["path"], bytes=row["bytes"], sha256=row["sha256"])
               for row in report.get("array_files", [])]
    members.append(dict(path=result_path.name, bytes=result_path.stat().st_size, sha256=sha(result_path)))
    manifest_path = output/"artifact-manifest.json"
    manifest_path.write_text(json.dumps(dict(schema="fixed-settlement-artifacts-v1", files=members),
                                        indent=2, allow_nan=False)+"\n")
    print(json.dumps(dict(complete=report["complete"], failures=len(checks.failures),
                          exception=report.get("exception"), seconds=report["seconds"],
                          groups=report.get("group_count"), analysis_sha256=sha(result_path),
                          manifest_sha256=sha(manifest_path))))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
