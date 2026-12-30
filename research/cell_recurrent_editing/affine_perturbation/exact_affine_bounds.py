#!/usr/bin/env python3
"""Exact finite-alphabet affine contraction checks for one frozen HCSN fixture.

Hexadecimal matrix entries are parsed directly as rational numbers. No Torch,
transcendental evaluation, floating-point trajectory, or word enumeration is used.
"""

import argparse
import hashlib
import json
import re
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EXPECTED_FIXTURE_SHA256 = "cd93047002eeefbe2880db5fc4af70f337e32fcac43dfe0a9a21f4f1ce6ae381"
HEX = re.compile(r"([+-]?)0x([0-9a-fA-F]+)(?:\.([0-9a-fA-F]*))?p([+-]?[0-9]+)")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_hex(text):
    require(isinstance(text, str), "hexadecimal value must be a string")
    match = HEX.fullmatch(text)
    require(match is not None, "invalid finite hexadecimal rational")
    sign, whole, fractional, exponent = match.groups()
    fractional = fractional or ""
    value = Q(int(whole + fractional, 16), 16 ** len(fractional))
    if sign == "-":
        value = -value
    return value * Q(2) ** int(exponent)


def decode_matrix(values, rows, cols):
    require(len(values) == rows and all(len(row) == cols for row in values), "matrix shape mismatch")
    return [[exact_hex(x) for x in row] for row in values]


def encoded(values):
    return [[str(x) for x in row] for row in values]


def approximate(q):
    with localcontext() as context:
        context.prec = 32
        return str(Decimal(q.numerator) / Decimal(q.denominator))


def row_interval(row, constant):
    return (constant + sum((min(x, 0) for x in row), Q(0)),
            constant + sum((max(x, 0) for x in row), Q(0)))


def norm_inf(matrix):
    return max(sum((abs(x) for x in row), Q(0)) for row in matrix)


def matmul(a, b):
    return [[sum((a[i][k] * b[k][j] for k in range(len(b))), Q(0))
             for j in range(len(b[0]))] for i in range(len(a))]


def matvec(a, b):
    return [sum((v * w for v, w in zip(row, b)), Q(0)) for row in a]


def all_zero(matrix):
    return all(x == 0 for row in matrix for x in row)


def error_bound(q, steps, initial_error, per_step_error):
    """Conditional exact bound; caller must establish the actual per-step error."""
    q, initial_error, per_step_error = map(Q, (q, initial_error, per_step_error))
    require(isinstance(steps, int) and not isinstance(steps, bool) and steps >= 0,
            "steps must be a nonnegative integer")
    require(0 <= q < 1 and initial_error >= 0 and per_step_error >= 0,
            "invalid contraction or error parameters")
    power = q ** steps
    return power * initial_error + per_step_error * (1 - power) / (1 - q)


def inspect_system(key, system):
    require(len(system["alphabet"]) == len(system["maps_hex"]) == 2, "expected two symbols")
    initial = [exact_hex(x) for x in system["initial_hex"]]
    require(len(initial) == 5 and initial[4] == 1, "invalid affine initial state")
    require(all(0 <= x <= 1 for x in initial[:4]), "initial dynamic state outside unit box")
    parameters = system["parameters_hex"]
    require(parameters["heads.score.weight"]["shape"] == [1, 2], "score weight shape changed")
    require(parameters["heads.score.bias"]["shape"] == [1], "score bias shape changed")
    score_weight = [exact_hex(x) for x in parameters["heads.score.weight"]["values"]]
    score_bias = exact_hex(parameters["heads.score.bias"]["values"][0])
    require(len(score_weight) == 2, "score weight size changed")
    edit = [Q(1, 32), -Q(1, 32)]
    symmetry_basis = [[Q(1), Q(0)], [Q(1), Q(0)], [Q(0), Q(1)], [Q(0), Q(1)]]
    symmetry_rows = [[Q(1), -Q(1), Q(0), Q(0)], [Q(0), Q(0), Q(1), -Q(1)]]
    symmetry_initial = all(x == 0 for x in matvec(symmetry_rows, initial[:4]))
    maps, all_row_norms, all_margins = [], [], []
    hidden_ranges, score_ranges = [], []
    hidden_gains, score_gains, edit_gains = [], [], []
    symmetry_preserved = symmetry_initial
    edit_vanishes_on_symmetry = True
    for symbol, item in enumerate(system["maps_hex"]):
        a = decode_matrix(item["A"], 5, 5)
        c_full = decode_matrix(item["C"], 3, 5)
        require(a[4] == [0, 0, 0, 0, 1], "constant affine coordinate is not fixed")
        require(c_full[2] == [0, 0, 0, 0, 1], "feature constant coordinate changed")
        b, constant = [row[:4] for row in a[:4]], [row[4] for row in a[:4]]
        require(all(x >= 0 for row in b for x in row), "dynamic matrix has negative entries")
        row_norms = [sum((abs(x) for x in row), Q(0)) for row in b]
        intervals = [row_interval(row, offset) for row, offset in zip(b, constant)]
        require(all(0 <= lo <= hi <= 1 for lo, hi in intervals), "unit box is not invariant")
        row_margins = [min(lo, 1 - hi) for lo, hi in intervals]
        all_row_norms.extend(row_norms)
        all_margins.extend(row_margins)
        h = [row[:4] for row in c_full[:2]]
        h_constant = [row[4] for row in c_full[:2]]
        h_intervals = [row_interval(row, offset) for row, offset in zip(h, h_constant)]
        hidden_ranges.extend(h_intervals)
        hidden_gains.append(norm_inf(h))
        score_dynamic = [sum((score_weight[k] * h[k][j] for k in range(2)), Q(0))
                         for j in range(4)]
        score_constant = score_bias + sum((score_weight[k] * h_constant[k] for k in range(2)), Q(0))
        score_interval = row_interval(score_dynamic, score_constant)
        score_ranges.append(score_interval)
        score_gains.append(sum(map(abs, score_dynamic), Q(0)))
        edit_dynamic = [sum((edit[k] * h[k][j] for k in range(2)), Q(0)) for j in range(4)]
        edit_constant = sum((edit[k] * h_constant[k] for k in range(2)), Q(0))
        edit_gains.append(sum(map(abs, edit_dynamic), Q(0)))
        symmetry_linear = matmul(matmul(symmetry_rows, b), symmetry_basis)
        symmetry_constant = matvec(symmetry_rows, constant)
        preserves = all_zero(symmetry_linear) and all(x == 0 for x in symmetry_constant)
        symmetry_preserved = symmetry_preserved and preserves
        edit_on_symmetry = matmul([edit_dynamic], symmetry_basis)
        edit_vanishes = all_zero(edit_on_symmetry) and edit_constant == 0
        edit_vanishes_on_symmetry = edit_vanishes_on_symmetry and edit_vanishes
        maps.append({
            "symbol_index": symbol,
            "dynamic_B": encoded(b), "constant_c": list(map(str, constant)),
            "dynamic_row_norms_inf": list(map(str, row_norms)),
            "unit_box_image_intervals": [[str(lo), str(hi)] for lo, hi in intervals],
            "unit_box_perturbation_margins": list(map(str, row_margins)),
            "full_augmented_A_norm_inf": str(norm_inf(a)),
            "hidden_dynamic_H": encoded(h), "hidden_constant": list(map(str, h_constant)),
            "hidden_box_intervals": [[str(lo), str(hi)] for lo, hi in h_intervals],
            "score_dynamic": list(map(str, score_dynamic)), "score_constant": str(score_constant),
            "score_box_interval": list(map(str, score_interval)),
            "edit_dynamic_DC": list(map(str, edit_dynamic)), "edit_constant": str(edit_constant),
            "paired_symmetry_linear_residual": encoded(symmetry_linear),
            "paired_symmetry_constant_residual": list(map(str, symmetry_constant)),
            "paired_symmetry_preserved": preserves,
            "edit_on_symmetry_residual": encoded(edit_on_symmetry),
        })
    q, margin = max(all_row_norms), min(all_margins)
    require(0 <= q < 1, "no strict common infinity-norm contraction")
    hidden_bound = max(abs(x) for interval in hidden_ranges for x in interval)
    return {
        "source_key": key, "label": "asymmetric" if key == "False" else "symmetric",
        "alphabet_rationals": [[str(Q(x)) for x in row] for row in system["alphabet"]],
        "initial_dynamic": list(map(str, initial[:4])), "initial_in_unit_box": True,
        "dynamic_dimension": 4, "augmented_constant_coordinate": "1",
        "unit_box_positive_invariant": True, "common_q": str(q), "q_decimal_display": approximate(q),
        "one_minus_q": str(1 - q), "disturbance_gain": str(1 / (1 - q)),
        "gain_decimal_display": approximate(1 / (1 - q)),
        "unit_box_robust_invariance_eta_limit": str(margin),
        "hidden_norm_inf_bound": str(hidden_bound),
        "augmented_feature_norm_inf_bound": str(max(hidden_bound, Q(1))),
        "hidden_state_error_gain": str(max(hidden_gains)),
        "score_box_interval": [str(min(x[0] for x in score_ranges)), str(max(x[1] for x in score_ranges))],
        "score_state_error_gain": str(max(score_gains)),
        "head_edit": ["1/32", "-1/32", "0"],
        "head_edit_state_error_gain": str(max(edit_gains)),
        "head_edit_hidden_error_gain": str(sum(map(abs, edit), Q(0))),
        "paired_symmetry_initial": symmetry_initial,
        "paired_symmetry_preserved": symmetry_preserved,
        "symmetry_supports_all_word_nominal_edit_protection": symmetry_preserved and edit_vanishes_on_symmetry,
        "maps": maps,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=ROOT / "upstream" / "fixtures.json")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence" / "exact_bounds.json")
    args = parser.parse_args()
    raw = args.fixture.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == EXPECTED_FIXTURE_SHA256, "fixture hash differs from the reviewed source")
    manifest_bytes = (ROOT / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    for entry in manifest["sources"]:
        data = (ROOT / entry["frozen_path"]).read_bytes()
        require(len(data) == entry["bytes"] and hashlib.sha256(data).hexdigest() == entry["sha256"],
                "frozen source bytes changed: " + entry["frozen_path"])
    fixture_data = json.loads(raw, parse_float=str)
    require(set(fixture_data) == {"False", "True"}, "system identifiers changed")
    systems = [inspect_system(key, fixture_data[key]) for key in ("False", "True")]
    common_q = max(Q(item["common_q"]) for item in systems)
    report = {
        "schema": "hepta.research.frozen-affine-perturbation.v1",
        "fixture_sha256": digest, "source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_manifest_verified": True,
        "arithmetic": "exact Fraction from hexadecimal entries, without float parsing",
        "scope": "Four frozen affine maps; arbitrary symbol words; conditional bounded additive step disturbance",
        "common_q_for_both_systems": str(common_q), "common_disturbance_gain": str(1 / (1 - common_q)),
        "uniform_state_bound": "e_t <= q^t e_0 + eta (1-q^t)/(1-q)",
        "protected_head_gap_bound": "3/16 e_t + 1/16 tau + rho_old + rho_new, conditional on shared actual hidden and exact stored D",
        "machine_error_constants": {"eta": None, "tau": None, "rho_old": None, "rho_new": None},
        "checked_maps": 4, "word_enumerations": 0, "actual_torch_invocations": 0,
        "systems": systems,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"fixture_sha256": digest,
                      "systems": [{k: item[k] for k in ("source_key", "common_q", "disturbance_gain",
                                                        "unit_box_positive_invariant", "hidden_norm_inf_bound",
                                                        "symmetry_supports_all_word_nominal_edit_protection")}
                                  for item in systems]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
