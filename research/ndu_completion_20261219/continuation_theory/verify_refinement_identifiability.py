"""Known finite-law checks of causal refinement value; no model or data access."""
import argparse
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random
import time


@dataclass(frozen=True)
class Atom:
    probability: F
    history: int
    outcome: int
    stop: F
    refine: F
    stop_success: int
    refine_success: int


def observation(atom, level):
    return (0, atom.history // 2, atom.history,
            (atom.history, atom.outcome))[level]


def evaluate(atoms, level, policy, success=False):
    """Complete atom-law summation, independent of conditional-moment formulas."""
    total = F(0)
    for atom in atoms:
        action = policy[observation(atom, level)]
        values = ((atom.stop_success, atom.refine_success) if success
                  else (atom.stop, atom.refine))
        total += atom.probability * values[action]
    return total


def enumerate_policies(atoms, level):
    groups = sorted({observation(atom, level) for atom in atoms})
    return [dict(zip(groups, bits, strict=True))
            for bits in itertools.product((0, 1), repeat=len(groups))]


def conditional(atoms, level):
    result = {}
    for atom in atoms:
        key = observation(atom, level)
        row = result.setdefault(key, {"mass": F(0), "difference_mass": F(0),
                                     "success_mass": [F(0), F(0)]})
        row["mass"] += atom.probability
        row["difference_mass"] += atom.probability * (atom.stop - atom.refine)
        row["success_mass"][0] += atom.probability * atom.stop_success
        row["success_mass"][1] += atom.probability * atom.refine_success
    for row in result.values():
        row["difference"] = row["difference_mass"] / row["mass"]
    return result


def check_model(atoms, rng):
    assert sum((atom.probability for atom in atoms), F(0)) == 1
    assert all(atom.probability > 0 and min(atom.stop, atom.refine) > 0
               for atom in atoms)
    baseline = sum((atom.probability * atom.stop for atom in atoms), F(0))
    opportunity, absolute_conditional, minima, counts = [], [], [], []
    equalities, regret_rows = [], []
    for level in range(4):
        grouped = conditional(atoms, level)
        policies = enumerate_policies(atoms, level)
        actual_minimum = min(evaluate(atoms, level, policy) for policy in policies)
        best_success = max(evaluate(atoms, level, policy, success=True)
                           for policy in policies)
        gain = sum((max(row["difference_mass"], F(0))
                    for row in grouped.values()), F(0))
        absolute = sum((abs(row["difference_mass"])
                        for row in grouped.values()), F(0))
        assert actual_minimum == baseline - gain > 0
        assert best_success == sum((max(row["success_mass"])
                                    for row in grouped.values()), F(0))
        opportunity.append(gain)
        absolute_conditional.append(absolute)
        minima.append(actual_minimum)
        counts.append(len(policies))

        errors = {key: F(rng.randrange(-4, 5), 16) for key in grouped}
        predicted = {key: int(row["difference"] + errors[key] > 0)
                     for key, row in grouped.items()}
        actual_regret = evaluate(atoms, level, predicted) - actual_minimum
        exact_regret = sum((row["mass"] * abs(row["difference"])
                            for key, row in grouped.items()
                            if ((row["difference"] > 0 and predicted[key] == 0)
                                or (row["difference"] < 0 and predicted[key] == 1))), F(0))
        epsilon = max(map(abs, errors.values()))
        boundary_mass = sum((row["mass"] for row in grouped.values()
                             if 0 < abs(row["difference"]) <= epsilon), F(0))
        mean_error = sum((row["mass"] * abs(errors[key])
                          for key, row in grouped.items()), F(0))
        assert actual_regret == exact_regret <= epsilon * boundary_mass
        assert actual_regret <= mean_error

        lower = {key: row["difference"] - epsilon for key, row in grouped.items()}
        upper = {key: row["difference"] + epsilon for key, row in grouped.items()}
        safe_policy = {key: int(value > 0) for key, value in lower.items()}
        safe_gain = baseline - evaluate(atoms, level, safe_policy)
        lower_gain = sum((row["mass"] * max(lower[key], F(0))
                          for key, row in grouped.items()), F(0))
        upper_gain = sum((row["mass"] * max(upper[key], F(0))
                          for key, row in grouped.items()), F(0))
        assert 0 <= lower_gain <= safe_gain <= gain <= upper_gain
        regret_rows.append({"level": level, "exact_regret": str(actual_regret),
                            "uniform_error": str(epsilon),
                            "margin_bound": str(epsilon * boundary_mass),
                            "robust_gain_lower": str(lower_gain),
                            "robust_policy_gain": str(safe_gain),
                            "attainable_success": str(best_success)})

    for level in range(3):
        assert opportunity[level] <= opportunity[level + 1]
        assert opportunity[level + 1] - opportunity[level] == (
            absolute_conditional[level + 1] - absolute_conditional[level]) / 2
        fine = conditional(atoms, level + 1)
        signs = {}
        for atom in atoms:
            coarse_key, fine_key = observation(atom, level), observation(atom, level + 1)
            difference = fine[fine_key]["difference"]
            signs.setdefault(coarse_key, set()).add((difference > 0) - (difference < 0))
        cancellation = any(-1 in values and 1 in values for values in signs.values())
        assert (opportunity[level + 1] > opportunity[level]) == cancellation
        equalities.append(not cancellation)
    return {"stop_value": str(baseline), "information_values": list(map(str, minima)),
            "refinement_opportunities": list(map(str, opportunity)),
            "zero_information_loss": equalities, "policy_counts": counts,
            "regret_checks": regret_rows}


def random_model(rng):
    history_mass = [rng.randrange(1, 5) for _ in range(4)]
    denominator = sum(history_mass)
    terminal_factors = (F(1, 2), F(2, 3), F(3, 4), F(1))
    cost_factors = (F(1), F(9, 8), F(5, 4))
    atoms = []
    for history in range(4):
        first = F(rng.randrange(1, 8), 8)
        sunk = rng.choice(cost_factors)
        for outcome, probability in enumerate((first, 1 - first)):
            stop, refine = rng.choice(terminal_factors), rng.choice(terminal_factors)
            cost = rng.choice(cost_factors)
            atoms.append(Atom(F(history_mass[history], denominator) * probability,
                              history, outcome, sunk * stop, sunk * cost * refine,
                              int(stop <= F(3, 4)), int(refine <= F(3, 4))))
    return atoms


def main(out):
    if out.exists():
        raise ValueError("Refusing to replace an existing result; use a fresh path")
    started = time.perf_counter()
    seed, model_count = 20261220, 128
    rng = random.Random(seed)
    rows = [check_model(random_model(rng), rng) for _ in range(model_count)]
    half = F(1, 2)
    cases = {
        "future_outcome_only": [Atom(half, 0, 0, F(3, 4), half, 1, 1),
                                Atom(half, 0, 1, F(3, 4), F(1), 1, 0)],
        "visible_context_opportunity": [Atom(half, 0, 0, F(3, 4), half, 1, 1),
                                        Atom(half, 1, 0, F(3, 4), F(1), 1, 0)],
        "all_refinements_worse": [Atom(half, 0, 0, half, F(3, 5), 1, 1),
                                  Atom(half, 1, 0, F(3, 4), F(4, 5), 1, 0)],
        "sunk_cost_lost_by_compression": [Atom(half, 0, 0, F(3, 2), F(1), 1, 1),
                                          Atom(half, 1, 0, F(3, 4), F(1), 1, 0)],
        "both_actions_fail_task": [Atom(F(1), 0, 0, F(3, 4), half, 0, 0)],
    }
    canonical = {name: check_model(atoms, rng) for name, atoms in cases.items()}
    assert canonical["future_outcome_only"]["refinement_opportunities"] == ["0", "0", "0", "1/8"]
    assert canonical["visible_context_opportunity"]["refinement_opportunities"] == ["0", "0", "1/8", "1/8"]
    assert canonical["all_refinements_worse"]["refinement_opportunities"] == ["0"] * 4
    assert canonical["sunk_cost_lost_by_compression"]["refinement_opportunities"][0] == "1/8"
    assert all(row["attainable_success"] == "0"
               for row in canonical["both_actions_fail_task"]["regret_checks"])
    result = {
        "schema": "hepta.ndu.refinement-identifiability.v1", "passed": True,
        "date": "2026-12-20", "seed": seed, "random_finite_models": model_count,
        "canonical_models": len(cases),
        "independently_enumerated_policies": sum(sum(row["policy_counts"]) for row in rows)
        + sum(sum(row["policy_counts"]) for row in canonical.values()),
        "levels": ["constant", "history_pair", "full_visible_history", "future_outcome_oracle"],
        "checks": ["conditional positive-part opportunity", "independent exhaustive policy optimum",
                   "information Jensen gap identity", "common-action equality condition",
                   "exact classification regret", "localized margin bound",
                   "valid-band conservative refinement", "task-success attainable envelope"],
        "arithmetic": "fractions.Fraction; all proof-identity checks are exact",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_calls": 0, "natural_data_used": False, "sealed_targets_read": False,
        "empirical_conditional_confidence_bands_estimated": False,
        "canonical_cases": canonical, "random_models": rows,
        "actual_wall_seconds": time.perf_counter() - started,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = ["{"]
    for index, (key, value) in enumerate(sorted(result.items())):
        suffix = "," if index + 1 < len(result) else ""
        prefix = "  " + json.dumps(key) + ": "
        if key == "random_models":
            lines.append(prefix + "[")
            lines.extend("    " + json.dumps(row, sort_keys=True)
                         + ("," if row_index + 1 < len(value) else "")
                         for row_index, row in enumerate(value))
            lines.append("  ]" + suffix)
        elif key == "canonical_cases":
            lines.append(prefix + "{")
            lines.extend("    " + json.dumps(name) + ": " + json.dumps(row, sort_keys=True)
                         + ("," if row_index + 1 < len(value) else "")
                         for row_index, (name, row) in enumerate(sorted(value.items())))
            lines.append("  }" + suffix)
        else:
            lines.append(prefix + json.dumps(value, sort_keys=True) + suffix)
    lines.append("}")
    out.write_text("\n".join(lines) + "\n")
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("canonical_cases", "random_models")}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    main(parser.parse_args().out)
