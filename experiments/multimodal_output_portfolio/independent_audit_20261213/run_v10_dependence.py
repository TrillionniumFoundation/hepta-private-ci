"""Registered equal-MAC dependence sensitivity on a verified frozen V10 cache.

Planning functions never accept terminal loss. Actual loss is read only after
legal prefix-based continuation paths have been selected for every first group.
Mixed performance is an exact offline expectation, not a sampled deployment.
"""

import argparse
import json
import os
from pathlib import Path
import time

import numpy as np
import scipy

from export_v10_scenarios import choose_from_cache, sha
from joint_dependence import analyze_payoffs, continuation_tables


METHODS = ("original_independent_bellman", "robust_pure_fixed_marginals",
           "robust_mixed_common_ex_ante_coupling")
ETA = 1.5
PRICE = .004 / (32 * 964)


def plan_groups(values, pairs, groups, total):
    """The first-stage plan sees forecasts and the original fixed cost menu."""
    mean = values.mean(1)
    expected = mean[0, pairs[:, 0]] + mean[1, pairs[:, 1]]
    allowed = np.flatnonzero(total <= 160000)
    base = allowed[np.argmax(expected[allowed])]
    reserved = int(total[base])
    legal = (total <= 160000) & (total == reserved)
    path_values = (values[0].T[pairs[:, 0], :, None]
                   + values[1].T[pairs[:, 1], None, :])
    labels, table = continuation_tables(path_values, groups, legal)
    analysis = analyze_payoffs(table)
    initial = int(np.flatnonzero(labels == groups[base])[0])
    independent = np.asarray(analysis["independent_values"])
    best = int(np.argmax(independent))
    # Match the published planner's incumbent-preserving numerical tie rule.
    selected = best if independent[best] > independent[initial] + 1e-13 else initial
    weights = np.asarray(analysis["robust_mixed"]["weights"])
    fixed = np.maximum(weights, 0.)
    fixed /= fixed.sum()
    correction = float(np.max(np.abs(fixed - weights)))
    if correction > 1e-10:
        raise ArithmeticError("mixed strategy requires an unregistered correction")
    analysis["weight_correction"] = correction
    menus = [pairs[legal & (groups == label)] for label in labels]
    return labels, menus, selected, int(analysis["robust_pure_group"]), fixed, reserved, analysis


def continue_groups(menus, early, late, first_actions, last_actions, path_mac, reserved):
    """Each counterfactual group exposes only its own legally active late block."""
    selected = []
    for menu in menus:
        first = first_actions[menu[0]]
        paths = choose_from_cache(early, late, first, menu, last_actions)
        assert any(np.array_equal(paths, pair) for pair in menu)
        assert int(path_mac[paths].sum()) == reserved
        selected.append(paths)
    return np.asarray(selected)


def score_selected(terminal_loss, chosen_paths, increment):
    """Terminal truth is isolated here, after all continuation choices are fixed."""
    paid = terminal_loss[np.arange(2)[None, :], chosen_paths]
    raw = paid - PRICE * increment[chosen_paths]
    return np.c_[np.exp(ETA * paid).mean(1), np.exp(ETA * raw).mean(1)]


def compare(left, right, draw):
    delta = np.log(left[draw].mean(1) / right[draw].mean(1)) / ETA
    return dict(left=float(np.log(left.mean()) / ETA), right=float(np.log(right.mean()) / ETA),
                delta=float(np.log(left.mean() / right.mean()) / ETA),
                ci=np.quantile(delta, [.025, .975]).tolist(), wins=int((left < right).sum()))


def summarize(moments, counts, model_keys):
    if (counts <= 0).any():
        raise ValueError("missing model/pairing/actor cell")
    by_cell = moments / counts[..., None, None]
    actors = by_cell.mean((0, 1))
    draw = np.random.default_rng(412513).integers(27, size=(9999, 27))

    def tests(block):
        return {METHODS[j]: {"priced": compare(block[:, j, 0], block[:, 0, 0], draw),
                              "unpriced": compare(block[:, j, 1], block[:, 0, 1], draw)}
                for j in (1, 2)}

    report = dict(primary=tests(actors), ce=(np.log(actors.mean(0)) / ETA).tolist(),
                  method_order=list(METHODS), objective_order=["priced", "unpriced"],
                  actor_count=27, bootstrap_replicates=9999, bootstrap_seed=412513)
    report["owner"] = {}
    for owner in ("feedback", "committed"):
        take = np.array([str(key).startswith(owner + "-") for key in model_keys])
        report["owner"][owner] = tests(by_cell[take].mean((0, 1)))
    report["pairing"] = {str(seed): tests(by_cell[:, j].mean(0))
                         for j, seed in enumerate((412513, 412514, 412515))}
    return report, actors


def run(args, receipt):
    original = json.loads(args.receipt.read_text())
    protocol = json.loads(args.protocol.read_text())
    protocol_hash = sha(args.protocol)
    assert protocol_hash == args.protocol.with_suffix(".sha256").read_text().split()[0]
    assert original["status"] == "passed" and original["cache_sha256"] == sha(args.cache)
    assert original["protocol_sha256"] == protocol_hash and protocol["methods"] == list(METHODS)
    with np.load(args.cache, allow_pickle=False) as archive:
        data = {key: archive[key] for key in archive.files}
    assert str(data["schema"]) == "frozen_v10_scenario_cache_v1"
    assert str(data["protocol_sha256"]) == protocol_hash
    assert str(data["source_commit"]) == protocol["source_commit"]
    assert len(data["model_keys"]) == 10
    n = len(data["case_index"])
    assert n == original["case_count"]
    assert data["visible_forecast"].shape == (n, 2, 8, 17)
    assert data["stage2_benefits"].shape == (n, 4, 2, 4, 5)
    assert data["scoring_terminal_loss"].shape == (n, 2, 17)
    moments = np.zeros((10, 3, 27, 3, 2))
    counts = np.zeros((10, 3, 27), dtype=np.int64)
    path_counts = np.zeros((3, 17))
    group_paths = np.full((n, 25, 2), -1, dtype=np.int64)
    legal_groups = np.zeros((n, 25), dtype=bool)
    mixture = np.zeros((n, 25))
    bounds = np.zeros((n, 25, 3))
    selected_labels = np.zeros((n, 2), dtype=np.int64)
    per_case = np.zeros((n, 3, 2))
    coupling = np.zeros((n, 8, 8))
    max_certificates = {key: 0. for key in ("primal_residual", "dual_residual", "simplex_residual",
                       "marginal_residual", "complementarity_residual", "duality_gap", "saddle_gap",
                       "normalized_saddle_gap", "weight_correction")}
    total_mac, pure_changed, mixed_change_probability = 0, 0, 0.
    planning_wall, planning_cpu = 0., 0.
    mixed_proxy_gain, pure_proxy_gain = [], []
    for case in range(n):
        wall, cpu = time.perf_counter(), time.process_time()
        labels, menus, independent, pure, weights, reserved, analysis = plan_groups(
            data["visible_forecast"][case], data["pair_paths"], data["pair_group"], data["pair_total"])
        planning_wall += time.perf_counter() - wall
        planning_cpu += time.process_time() - cpu
        assert reserved == int(data["reserved"][case, 0])
        # Planning is complete before the late-observation cache is accessed.
        paths = continue_groups(menus, data["visible_early"][case], data["stage2_benefits"][case],
                                data["path_first"], data["path_last"], data["path_mac"], reserved)
        np.testing.assert_array_equal(paths[independent], data["original_paths"][case, 0, 0])
        # No outcome label or terminal loss has entered either selection function.
        score = score_selected(data["scoring_terminal_loss"][case], paths, data["path_increment"])
        results = np.array([score[independent], score[pure], weights @ score])
        model, pairing, actor = data["case_index"][case]
        assert 0 <= model < 10 and 0 <= pairing < 3 and 0 <= actor < 27
        moments[model, pairing, actor] += results
        counts[model, pairing, actor] += 1
        per_case[case] = results
        legal_groups[case, labels] = True
        group_paths[case, labels] = paths
        mixture[case, labels] = weights
        bounds[case, labels] = np.array([analysis["lower_values"], analysis["independent_values"],
                                        analysis["upper_values"]]).T
        selected_labels[case] = labels[[independent, pure]]
        for method, position in ((0, independent), (1, pure)):
            path_counts[method] += np.bincount(paths[position], minlength=17)
        for weight, route in zip(weights, paths, strict=True):
            path_counts[2] += weight * np.bincount(route, minlength=17)
        certificate = analysis["robust_mixed"]
        assert certificate["certificate_pass"]
        coupling[case] = certificate["worst_coupling"]
        for key in max_certificates:
            value = analysis[key] if key == "weight_correction" else certificate[key]
            max_certificates[key] = max(max_certificates[key], abs(value))
        pure_proxy_gain.append(analysis["robust_pure_value"] - analysis["lower_values"][independent])
        mixed_proxy_gain.append(certificate["value"] - analysis["robust_pure_value"])
        total_mac += reserved
        pure_changed += int(pure != independent)
        mixed_change_probability += 1 - weights[independent]
        if (case + 1) % 500 == 0 or case + 1 == n:
            print(json.dumps(dict(completed_pairs=case + 1, total_pairs=n)), flush=True)
    report, actor_moments = summarize(moments, counts, data["model_keys"])
    for objective, name in enumerate(("primary", "no_price")):
        old_ce = original["replay"]["equal"]["tests"][name]["left"]
        np.testing.assert_allclose(report["ce"][0][objective], old_ce, atol=1e-11, rtol=1e-11)
    assert total_mac == original["replay"]["equal"]["mac"][0]
    np.testing.assert_array_equal(path_counts[0], original["replay"]["equal"]["counts"][0])
    np.testing.assert_allclose(path_counts.sum(1), 2 * n, atol=1e-8, rtol=0.)
    np.testing.assert_allclose(path_counts @ data["path_mac"], total_mac, atol=1e-5, rtol=1e-13)
    target = args.output / "dependence_ledger.npz"
    np.savez_compressed(target, case_index=data["case_index"], model_keys=data["model_keys"],
                        legal_groups=legal_groups, group_paths=group_paths, mixed_weights=mixture,
                        group_bounds=bounds, selected_labels=selected_labels, case_moments=per_case,
                        worst_coupling=coupling, actor_moments=actor_moments,
                        method_names=np.array(METHODS), protocol_sha256=np.asarray(protocol_hash))
    receipt.update(status="passed", schema="frozen_v10_dependence_audit_v1", subset=str(data["subset"]),
                   protocol_sha256=protocol_hash, source_commit=str(data["source_commit"]),
                   source_cache_sha256=sha(args.cache), source_receipt_sha256=sha(args.receipt),
                   runner_sha256=sha(__file__), solver_sha256=sha(Path(__file__).parent / "joint_dependence.py"),
                   chooser_sha256=sha(Path(__file__).parent / "export_v10_scenarios.py"),
                   numerical_replay_passed=True, model_count=10, pairing_count=3, actor_count=27,
                   pair_count=n, request_evaluations=2 * n, report=report,
                   generator_mac_per_method=[total_mac] * 3, mean_mac_per_request=total_mac / (2 * n),
                   path_counts=path_counts.tolist(), pure_changed_pairs=pure_changed,
                   mixed_expected_changed_pairs=mixed_change_probability,
                   mean_pure_proxy_lower_gain=float(np.mean(pure_proxy_gain)),
                   mean_mixed_proxy_lower_gain=float(np.mean(mixed_proxy_gain)),
                   maximum_lp_certificates=max_certificates,
                   planning_wall_seconds=planning_wall, planning_cpu_seconds=planning_cpu,
                   planning_wall_ms_per_pair=planning_wall * 1000 / n,
                   ledger_sha256=sha(target), ledger_bytes=target.stat().st_size,
                   scope=protocol["purpose"], mixed_strategy=protocol["mixed_strategy"],
                   data_status=protocol["data_status"], scenario_observability=protocol["observability"]["approximation"],
                   cost_scope=protocol["budget"]["controller_cost"], not_claimed=protocol["not_claimed"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "receipt", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=Path(__file__).parent / "V10_DEPENDENCE_PROTOCOL.json")
    args = parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(parents=True, exist_ok=False)
    receipt = dict(status="running", numpy_version=np.__version__, scipy_version=scipy.__version__)
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        run(args, receipt)
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__, failure=str(exc))
        (args.output / "dependence_ledger.npz").unlink(missing_ok=True)
        raise
    finally:
        receipt.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
        (args.output / "summary.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
