"""Only synthetic exact Fraction controls; no models or external data."""
import argparse
from dataclasses import asdict, is_dataclass, replace
from fractions import Fraction as F
import hashlib
from itertools import permutations
import json
from pathlib import Path
import platform
import time
from masked_value_reference import Contract, Observation, accumulate, data_sse, fit, merge
from masked_value_reference import normal_equations, objective, solve

ROOT = Path(__file__).resolve().parent


def encode(value):
    if isinstance(value, F):
        return str(value)
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, frozenset):
        return sorted(value)
    raise TypeError(type(value).__name__)


def rejected(call):
    try:
        call()
    except ValueError as error:
        return str(error)
    raise AssertionError("required rejection did not occur")


def scalar_contract():
    return Contract("synthetic.constant-h.v1", ("dimensionless",), "reward-unit", ("A", "B", "C"), F(1), ((F(0),),) * 3)


def selective_counterexample():
    c = scalar_contract()
    rows = [Observation(f"selected-{i}", "A" if i < 90 else "B", (F(1),), F(1 if i < 90 else 2)) for i in range(100)]
    summary = accumulate(c, rows)
    fitted = {a: fit(summary, a) for a in c.actions}
    assert fitted["A"].weights == (F(90, 91),)
    assert fitted["B"].weights == (F(20, 11),)
    assert fitted["B"].weights[0] > fitted["A"].weights[0]
    assert fitted["C"].weights is None
    # Deliberately wrong: fabricate zeros for every unselected action.
    wrong = {a: (summary.moments[c.actions.index(a)].rhs[0] / (F(100) + c.ridge),) for a in ("A", "B")}
    assert wrong == {"A": (F(90, 101),), "B": (F(20, 101),)}
    assert wrong["A"][0] > wrong["B"][0]
    return {"synthetic_rows": 100, "h": [F(1)], "ridge": c.ridge,
            "moments": dict(zip(c.actions, summary.moments, strict=True)),
            "masked_fit": fitted, "masked_ranking": ["B", "A"],
            "incorrect_zero_filled_fit": wrong, "incorrect_ranking": ["A", "B"],
            "conditional_empirical_rewards": {"A": F(1), "B": F(2)}}


def affine_fixture():
    c = Contract("synthetic.frozen-affine-h.v1", ("dimensionless", "dimensionless"), "reward-unit",
                 ("A", "B", "C"), F(3, 2),
                 ((F(1, 3), F(-1, 2)), (F(-1, 4), F(2, 3)), (F(2), F(-1))))
    entries = [("A", -2, F(-1)), ("B", -1, F(3)), ("A", 0, F(1)),
               ("B", 1, F(-1)), ("A", 3, F(4)), ("B", 2, F(-5, 2)),
               ("A", -1, F(0)), ("A", 5, None), ("C", 1, None)]
    rows = [Observation(f"affine-{i}", a, (F(1), F(x)), y) for i, (a, x, y) in enumerate(entries)]
    return c, rows


def direct_objective(c, rows, action, w):
    # Independent raw-row expression: does not read sufficient statistics.
    residuals = sum((sum(x * y for x, y in zip(row.features, w, strict=True)) - row.outcome) ** 2
                    for row in rows if row.selected_action == action and row.outcome is not None)
    prior = c.prior[c.actions.index(action)]
    return residuals + c.ridge * sum((x - y) ** 2 for x, y in zip(w, prior, strict=True))


def centralized_and_sharded():
    c, rows = affine_fixture()
    central = accumulate(c, rows)
    shards = [accumulate(c, rows[offset::3]) for offset in range(3)]
    for order in permutations(range(3)):
        combined = merge(merge(shards[order[0]], shards[order[1]]), shards[order[2]])
        assert combined == central
    assert merge(shards[0], merge(shards[1], shards[2])) == central
    assert merge(central, accumulate(c, [])) == central
    fitted = {a: fit(central, a) for a in c.actions}
    assert fitted["A"].weights == (F(9, 11), F(53, 62))
    assert fitted["B"].weights == (F(151, 476), F(-137, 119))
    assert fitted["C"].status == "unlearned_no_observed_outcomes"
    probes = {"A": (F(-2, 3), F(5, 4)), "B": (F(7, 5), F(-3, 2)), "C": (F(0), F(0))}
    objectives = {}
    for a in c.actions:
        # Unlearned C's prior is only an objective-evaluation point.
        w = fitted[a].weights if fitted[a].weights is not None else c.prior[c.actions.index(a)]
        for candidate in (w, probes[a]):
            assert objective(central, a, candidate) == direct_objective(c, rows, a, candidate)
            assert objective(combined, a, candidate) == objective(central, a, candidate)
            assert data_sse(central, a, candidate) >= 0
        objectives[a] = {"at_fit_or_unlearned_prior": objective(central, a, w), "at_fixed_probe": objective(central, a, probes[a])}
    wrong_prior = {}
    for a in ("A", "B"):
        systems = [normal_equations(shard, a) for shard in shards]
        matrix = tuple(tuple(sum(system[0][i][j] for system in systems) for j in range(c.width)) for i in range(c.width))
        rhs = tuple(sum(system[1][i] for system in systems) for i in range(c.width))
        wrong_prior[a] = solve(matrix, rhs)
        assert wrong_prior[a] != fitted[a].weights
    return {"contract": c, "raw_synthetic_rows": rows,
            "shards": [sorted(s.seen_event_ids) for s in shards],
            "central_moments": dict(zip(c.actions, central.moments, strict=True)),
            "exact_merge_permutations_checked": 6, "associativity_and_empty_shard_checked": True,
            "fits": fitted, "absolute_objectives": objectives,
            "raw_row_and_moment_objectives_equal_at_fit_and_probe": True,
            "incorrect_sum_of_three_regularized_normal_equations": wrong_prior,
            "prior_added_once_in_correct_solver": True}


def missing_and_zero():
    c = replace(scalar_contract(), prior=((F(3),), (F(3),), (F(3),)))
    rows = [Observation("missing-A", "A", (F(1),), None),
            Observation("observed-zero-A", "A", (F(1),), F(0)),
            Observation("missing-B", "B", (F(1),), None)]
    summary = accumulate(c, rows)
    a, b, unused = summary.moments
    assert (a.selected_count, a.observed_count, a.gram, a.target_energy) == (2, 1, ((F(1),),), F(0))
    assert (b.selected_count, b.observed_count, b.gram) == (1, 0, ((F(0),),))
    assert unused.selected_count == unused.observed_count == 0
    assert fit(summary, "A").weights == (F(3, 2),)
    assert fit(summary, "B").weights is None and fit(summary, "C").weights is None
    assert fit(accumulate(c, [rows[0]]), "A").weights is None
    return {"rows": rows, "moments": dict(zip(c.actions, summary.moments, strict=True)),
            "fits": {a: fit(summary, a) for a in c.actions}}


def complete_target_energy():
    c = scalar_contract()
    first = accumulate(c, [Observation(f"spread-{i}", "A", (F(1),), y) for i, y in enumerate((F(0), F(2)))])
    second = accumulate(c, [Observation(f"constant-{i}", "A", (F(1),), F(1)) for i in range(2)])
    a, b = first.moments[0], second.moments[0]
    assert (a.gram, a.rhs, a.observed_count) == (b.gram, b.rhs, b.observed_count)
    assert (a.target_energy, b.target_energy) == (F(4), F(2))
    weights = fit(first, "A").weights
    assert weights == fit(second, "A").weights == (F(2, 3),)
    assert objective(first, "A", weights) - objective(second, "A", weights) == F(2)
    return {"same_gram_rhs_count_and_fit": True, "target_energies": [a.target_energy, b.target_energy],
            "fit": weights, "absolute_objectives": [objective(first, "A", weights), objective(second, "A", weights)]}


def rejection_controls():
    c, rows = affine_fixture()
    one, missing = accumulate(c, [rows[0]]), accumulate(c, [rows[-1]])
    duplicate = {
        "inside_shard": rejected(lambda: accumulate(c, [rows[0], rows[0]])),
        "across_shards": rejected(lambda: merge(one, one)),
        "missing_outcome_event_replayed": rejected(lambda: merge(missing, missing)),
        "same_id_changed_outcome": rejected(lambda: merge(one, accumulate(c, [replace(rows[0], outcome=F(99))]))),
    }
    variants = {
        "representation": replace(c, representation_id="different-frozen-representation"),
        "feature_units": replace(c, feature_units=("changed-unit", "dimensionless")),
        "outcome_units": replace(c, outcome_unit="changed-reward-unit"),
        "prior": replace(c, prior=((F(0), F(0)),) + c.prior[1:]),
        "ridge": replace(c, ridge=F(2)),
        "action_order": replace(c, actions=("B", "A", "C")),
        "width": replace(c, feature_units=c.feature_units + ("dimensionless",), prior=tuple(p + (F(0),) for p in c.prior)),
    }
    mismatch = {name: rejected(lambda contract=other: merge(one, accumulate(contract, []))) for name, other in variants.items()}
    invalid = {
        "unknown_action": rejected(lambda: accumulate(c, [replace(rows[0], selected_action="unknown")])),
        "feature_width": rejected(lambda: accumulate(c, [replace(rows[0], features=(F(1),))])),
        "inexact_float_outcome": rejected(lambda: accumulate(c, [replace(rows[0], outcome=0.1)])),
    }
    assert one == accumulate(c, [rows[0]]) and missing == accumulate(c, [rows[-1]])
    return {"duplicate_rejections": duplicate, "contract_rejections": mismatch,
            "invalid_row_rejections": invalid, "inputs_unchanged_after_rejection": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "run-001")
    args = parser.parse_args()
    began = time.perf_counter()
    result = {
        "experiment_class": "synthetic_exact_fraction_selected_action_value_controls",
        "rational_encoding": "Fraction strings; count fields remain JSON integers",
        "external_data_read": False, "model_or_bp_executed": False,
        "production_rust_or_dense_v1_changed": False,
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (ROOT / "masked_value_reference.py", Path(__file__))},
        "python": platform.python_version(),
        "selective_counterexample": selective_counterexample(),
        "centralized_sharded_objective": centralized_and_sharded(),
        "missing_outcome_and_observed_zero": missing_and_zero(),
        "target_energy_necessity": complete_target_energy(),
        "rejections": rejection_controls(),
        "all_controls_passed": True,
    }
    result["elapsed_seconds_inside_script"] = time.perf_counter() - began
    args.output_dir.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, default=encode, ensure_ascii=False, indent=2) + "\n"
    with (args.output_dir / "RESULTS.json").open("x") as stream:
        stream.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
