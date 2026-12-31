"""One necessary >32-dimensional coupled-prior attachment check; no model."""
from dataclasses import fields, replace
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

ROOT = Path(__file__).resolve().parent
BRIDGE = ROOT.parent
sys.path.insert(0, str(BRIDGE / "references" / "typed"))
sys.path.insert(0, str(BRIDGE))
sys.path.insert(0, str(BRIDGE.parent / "protected_solver"))
from independent_checks import check_sharded_solution
from records import SharedBindings
from protected_reduction import reduce_protected_l2, array_identity, digest_object, problem_descriptor
from typed_block_composition import (frozen_contract, make_pair_contributions,
                                    aggregate_pair_contributions, solve_block_spd)


def expected_rejection(function):
    try:
        function()
    except ValueError as error:
        return {"rejected": True, "error_type": type(error).__name__, "error": str(error)}
    raise AssertionError("Required rejection did not occur")


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    # Forty observed protected directions, plus four invisible feasible prior
    # directions and four protected directions. Dense T introduces cross blocks.
    d, n, q = 48, 40, 40
    h = np.zeros((d, n), dtype=np.float64)
    h[:q] = np.diag(np.arange(1, q+1, dtype=np.float64)/8)
    h[44:] = (np.arange(4*n, dtype=np.float64).reshape(4, n) % 7)/16
    k = np.zeros((d, 4), dtype=np.float64)
    k[44:] = np.diag(np.arange(1, 5, dtype=np.float64))
    target = ((np.arange(n, dtype=np.float64) % 9)-4)/4
    weights = np.arange(1, n+1, dtype=np.float64)/1024
    physical_prior = np.arange(1, d+1, dtype=np.float64)/64
    transform = np.eye(q, dtype=np.float64) + np.ones((q, q), dtype=np.float64)/16
    regularizer = 0.75
    problem, reduction = reduce_protected_l2(h, k, target, weights, physical_prior,
                                             regularizer, rank_atol=1e-12, rank_rtol=1e-12,
                                             coordinate_map=transform)
    assert problem.observation.shape == (n, q) and q > 32
    assert reduction["prior_outside_retained_feature_span_norm"] > 1
    assert np.linalg.norm(problem.prior_point) > 0
    assert np.linalg.norm(problem.metric-np.diag(np.diag(problem.metric))) > 1
    labels = {field.name: digest_object({"synthetic_frozen_binding": field.name})
              for field in fields(SharedBindings) if field.name != "version"}
    labels.update(basis=array_identity(problem.basis), variable_metric=array_identity(problem.metric),
                  batch_measure=array_identity(problem.global_weights),
                  features=problem.provenance["source_arrays"]["features"],
                  protection=problem.provenance["source_arrays"]["protection"],
                  objective=digest_object(problem_descriptor(problem)))
    binding = SharedBindings(**labels, version=1)
    axis = tuple("coordinate-%02d" % i for i in range(q))
    partitions = (("worker-a.logical-0", tuple("row-%02d" % i for i in range(20))),
                  ("worker-b.logical-0", tuple("row-%02d" % i for i in range(20, n))))
    contract = frozen_contract(problem, binding, axis, partitions)
    admitted = digest_object(contract)
    creation, aggregation, solving = {}, {}, {}
    contributions = make_pair_contributions(problem, binding, contract, admitted, creation)
    groups, upper, rhs = aggregate_pair_contributions(problem, binding, contract, admitted, contributions, aggregation)
    point = solve_block_spd(groups, upper, rhs, solving)
    delta = problem.offset + problem.basis @ point
    # Independent full feasible-coordinate augmented least squares, not Gram
    # construction, block elimination, the reduced prior, or the returned stats.
    null = np.eye(d, dtype=np.float64)[:, :44]
    augmented = np.vstack([np.sqrt(weights)[:, None]*(h.T @ null), np.sqrt(regularizer)*null])
    augmented_target = np.concatenate([np.sqrt(weights)*target, np.sqrt(regularizer)*physical_prior])
    full_point = np.linalg.lstsq(augmented, augmented_target, rcond=None)[0]
    independent_delta = null @ full_point
    delta_error = float(np.max(np.abs(delta-independent_delta)))
    gradient = h @ (weights*(h.T @ delta-target)) + regularizer*(delta-physical_prior)
    projected_gradient = float(np.max(np.abs(null.T @ gradient)))
    protection_residual = float(np.max(np.abs(k.T @ delta)))
    objective = lambda value: float((np.dot(weights, (h.T @ value-target)**2)
                                    + regularizer*np.dot(value-physical_prior, value-physical_prior))/2)
    full_objective_error = abs(objective(delta)-objective(independent_delta))
    original_checker = check_sharded_solution(problem.basis, point, k, h,
                                              problem.target[None, :], weights,
                                              problem.prior_point, regularizer,
                                              1e-10, 1e-10, 1e6)
    assert original_checker["accepted_raw_quadratic_checks"]
    assert delta_error < 1e-10 and projected_gradient < 1e-10
    assert protection_residual < 1e-12 and full_objective_error < 1e-10
    # These two ablations are checks of the information that cannot be dropped.
    diagonal_only = {pair: value.copy() if pair[0] == pair[1] else np.zeros_like(value)
                     for pair, value in upper.items()}
    wrong_point = solve_block_spd(groups, diagonal_only, rhs, {})
    wrong_delta = problem.offset + problem.basis @ wrong_point
    missing_cross_gap = objective(wrong_delta)-objective(independent_delta)
    duplicate_prior_upper = {pair: value + regularizer*problem.metric[np.ix_(groups[pair[0]], groups[pair[1]])]
                             for pair, value in upper.items()}
    prior_vector = problem.metric @ problem.prior_point
    duplicate_prior_rhs = {i: value + regularizer*prior_vector[list(groups[i])] for i, value in rhs.items()}
    duplicate_point = solve_block_spd(groups, duplicate_prior_upper, duplicate_prior_rhs, {})
    duplicate_gap = objective(problem.offset + problem.basis @ duplicate_point)-objective(independent_delta)
    assert missing_cross_gap > 1e-4 and duplicate_gap > 1e-4
    missing_pair = expected_rejection(lambda: aggregate_pair_contributions(
        problem, binding, contract, admitted, contributions[:-1], {}))
    foreign = replace(contributions[0], context=replace(contributions[0].context,
                      binding=replace(binding, parent=digest_object({"other_parent": 1}))))
    foreign_parent = expected_rejection(lambda: aggregate_pair_contributions(
        problem, binding, contract, admitted, (foreign,)+contributions[1:], {}))
    duration = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}
    source_files = [ROOT/"protected_reduction.py", ROOT/"typed_block_composition.py", Path(__file__),
                    BRIDGE/"row_to_typed_data.py", BRIDGE.parent/"protected_solver"/"independent_checks.py"]
    report = {"scope": "one_coupled_q40_nonzero_prior_numerical_integration_check",
              "successful": True, "physical_model_calls": 0, "physical_workers_executed": 0,
              "torch_imported": "torch" in sys.modules, "HIA_binding_completed": False,
              "dimensions": {"physical": d, "full_protected_nullity": 44, "reduced": q,
                             "observations": n, "coordinate_atom_widths": list(map(len, groups))},
              "reduction": reduction, "comparison": {
                  "physical_delta_max_abs_error": delta_error,
                  "original_projected_gradient_max_abs": projected_gradient,
                  "original_protection_max_abs": protection_residual,
                  "full_physical_objective_abs_difference": full_objective_error,
                  "cross_blocks_removed_objective_gap": missing_cross_gap,
                  "global_prior_duplicated_objective_gap": duplicate_gap,
                  "original_independent_checker": original_checker},
              "rejections": {"missing_pair": missing_pair, "foreign_parent": foreign_parent},
              "cost": {"typed_records": creation["data_records"],
                       "coordinate_pair_contexts": creation["pair_count"],
                       "context_and_statistic_canonical_bytes": creation["context_and_statistic_canonical_bytes"],
                       "create_wall_seconds": creation["wall_seconds"],
                       "verify_aggregate_wall_seconds": aggregation["wall_seconds"],
                       "block_solve_wall_seconds": solving["wall_seconds"], **duration},
              "source_sha256": {str(path.relative_to(BRIDGE.parent)): hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in source_files},
              "timing_scope": "this integration and its specified negative controls, excluding process start/imports; not a model cost comparison"}
    (ROOT/"Q40_QUALIFICATION.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    (ROOT/"Q40_EXECUTION_TRACE.json").write_text(json.dumps({"creation": creation, "aggregation": aggregation, "solving": solving}, indent=2)+"\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert "torch" not in sys.modules


if __name__ == "__main__":
    main()
