"""Finite qualification of affine_admission.py; no training or trajectory replay."""

import argparse
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction as F
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import uuid

from affine_admission import (
    AffineContract, AffineMap, AdmissionInputError, admit_affine_edit,
    json_value, MAX_DIMENSION, MAX_INPUT_BITS, MAX_CLOCK,
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def contract(**changes):
    values = dict(name="scalar-v1", coordinates=("x",), weights=(1,),
                  radius=2, gain_upper=((F(1, 2),),), H=1, D=0, P=0,
                  epsilon=0, error_budget=1)
    values.update(changes)
    return AffineContract(**values)


def maps(c, source_matrix=None, source_bias=None,
         candidate_matrix=None, candidate_bias=None):
    a = ((F(1, 4),),) if source_matrix is None else source_matrix
    b = (0,) if source_bias is None else source_bias
    d = a if candidate_matrix is None else candidate_matrix
    e = (F(1, 4),) if candidate_bias is None else candidate_bias
    source = AffineMap(c.identity, c.coordinates, 0, None, a, b)
    candidate = AffineMap(c.identity, c.coordinates, 1, source.identity, d, e)
    return source, candidate


def evaluated(c, **kwargs):
    source, candidate = maps(c, **kwargs)
    return admit_affine_edit(c, source, candidate)


def output(v):
    return json_value(v)


def expect_input(code, thunk):
    try:
        thunk()
    except AdmissionInputError as error:
        require(error.code == code, "wrong input rejection: " + error.code)
        return {"expected_code": code, "observed_code": error.code,
                "exception": type(error).__name__, "detail": str(error)}
    raise AssertionError("malformed input was accepted")


def exact_budget_equality():
    v = evaluated(contract())
    require(v.accepted, "exact equality must pass")
    require(v.nu_pair == F(1, 4) and v.nu_max == F(1, 4), "exact drift/cap")
    require(v.computed_pair_floor == 1, "exact floor")
    return output(v)


def just_over_budget():
    v = evaluated(contract(), candidate_bias=(F(257, 1024),))
    require(not v.accepted and v.rejection_codes == ("drift_budget_exceeded",),
            "only drift must fail")
    require(v.nu_pair - v.nu_max == F(1, 1024), "one rational step above cap")
    return output(v)


def map_staleness_changes_budget():
    zero = evaluated(contract(P=0))
    stale = evaluated(contract(P=2))
    require(zero.accepted and not stale.accepted, "P changes admission")
    require(stale.nu_max == F(1, 8), "P=2 cap")
    require(stale.computed_pair_floor == 2, "P=2 conservative floor")
    return {"P0": output(zero), "P2": output(stale)}


def negative_budget_rejects_noop():
    v = evaluated(contract(epsilon=F(1, 4), error_budget=F(1, 4)),
                  candidate_bias=(0,))
    require(v.nu_pair == 0, "no-op")
    require(v.budget_numerator == -F(1, 16), "negative numerator")
    require(not v.accepted and v.rejection_codes == ("infeasible_error_budget",),
            "infeasible even for no-op")
    require(v.nu_max is None, "negative cap must not be exposed as feasible")
    return output(v)


def zero_budget_boundary():
    c = contract(epsilon=F(1, 4), error_budget=F(1, 2))
    noop = evaluated(c, candidate_bias=(0,))
    edited = evaluated(c, candidate_bias=(F(1, 1024),))
    require(noop.accepted and noop.nu_max == 0, "zero cap accepts no-op")
    require(not edited.accepted and
            edited.rejection_codes == ("drift_budget_exceeded",),
            "zero cap rejects positive drift")
    return {"noop": output(noop), "positive": output(edited)}


def zero_gain_delay_independence():
    first = contract(gain_upper=((0,),), H=2, D=7, P=1,
                     epsilon=F(1, 16), error_budget=F(1, 2))
    second = contract(gain_upper=((0,),), H=2, D=0, P=1,
                      epsilon=F(1, 16), error_budget=F(1, 2))
    result = []
    for c in (first, second):
        v = evaluated(c, source_matrix=((0,),), candidate_bias=(F(7, 48),))
        require(v.accepted and v.alpha == 0 and v.nu_max == F(7, 48),
                "zero gain exact boundary")
        require(v.computed_pair_floor == F(1, 2), "zero gain floor")
        result.append(output(v))
    return {"D7_and_D0": result}


def gain_violations_are_checked_on_both_maps():
    c = contract(error_budget=8)
    candidate_bad = evaluated(c, candidate_matrix=((F(3, 4),),),
                              candidate_bias=(0,))
    source_bad = evaluated(c, source_matrix=((F(3, 4),),),
                           candidate_matrix=((F(1, 4),),), candidate_bias=(0,))
    require(candidate_bad.rejection_codes == ("candidate_gain_exceeds_common_upper",),
            "candidate gain check")
    require(source_bad.rejection_codes == ("source_gain_exceeds_common_upper",),
            "source gain check")
    for v in (candidate_bad, source_bad):
        require(v.nu_pair <= v.nu_max, "budget must pass in isolated gain failure")
        require(all(row.physical_error_margin >= 0 for row in v.invariance_rows),
                "box must pass in isolated gain failure")
    return {"candidate_bad": output(candidate_bad), "source_bad": output(source_bad)}


def noncontractive_declared_upper():
    v = evaluated(contract(gain_upper=((1,),)), source_matrix=((0,),),
                  candidate_bias=(0,))
    require(not v.accepted and v.rejection_codes == ("common_upper_not_contractive",),
            "do not silently substitute observed gains for declared upper")
    require(v.nu_max is None and v.computed_pair_floor is None, "no singular division")
    return output(v)


def ordinary_invariance_on_both_maps():
    c = contract(error_budget=16)
    candidate_bad = evaluated(c, source_matrix=((F(1, 2),),),
                              candidate_bias=(2,))
    source_bad = evaluated(c, source_matrix=((F(1, 2),),), source_bias=(2,),
                           candidate_bias=(0,))
    require("candidate_not_box_invariant" in candidate_bad.rejection_codes,
            "candidate domain rejection")
    require("source_not_box_invariant" in source_bad.rejection_codes,
            "source domain rejection")
    for v in (candidate_bad, source_bad):
        require(v.nu_pair <= v.nu_max and not v.gain_violations,
                "drift and gains pass")
    return {"candidate_bad": output(candidate_bad), "source_bad": output(source_bad),
            "witness": {"input": "2/1", "map_output": "3/1", "box_limit": "2/1"}}


def physical_error_invariance_is_separate():
    v = evaluated(contract(radius=1, epsilon=F(3, 5), error_budget=2),
                  source_matrix=((F(1, 2),),), candidate_bias=(F(1, 10),))
    require(not v.accepted and v.nu_pair <= v.nu_max, "physical-error rejection")
    require(all(row.ordinary_margin >= 0 for row in v.invariance_rows),
            "unperturbed maps must be invariant")
    require(v.rejection_codes == ("source_physical_error_not_box_invariant",
                                  "candidate_physical_error_not_box_invariant"),
            "only robust invariance fails")
    return {"verdict": output(v),
            "witness": {"input": "1/1", "candidate_output": "3/5",
                        "allowed_physical_error": "3/5",
                        "actual_next_state": "6/5", "box_limit": "1/1"}}


def physical_error_boundary_equality():
    v = evaluated(contract(radius=1, epsilon=F(1, 4), error_budget=F(3, 2)),
                  source_matrix=((F(1, 2),),), candidate_bias=(F(1, 4),))
    require(v.accepted, "robust boundary equality must pass")
    require(v.invariance_rows[1].physical_error_margin == 0, "zero exact margin")
    require(v.nu_pair == v.nu_max == F(1, 4), "drift equality simultaneously")
    return output(v)


def weighted_supremum_by_all_corners():
    c = contract(name="weighted-v1", coordinates=("a", "b"), weights=(1, 2),
                 radius=2, gain_upper=((F(1, 4), F(1, 8)),
                                       (F(1, 4), F(1, 4))),
                 H=2, D=1, P=1, epsilon=F(1, 32), error_budget=8)
    source, candidate = maps(
        c, source_matrix=((F(1, 8), -F(1, 16)), (F(1, 8), F(1, 8))),
        source_bias=(0, F(1, 16)),
        candidate_matrix=((F(1, 4), 0), (-F(1, 8), F(1, 4))),
        candidate_bias=(F(1, 8), -F(1, 16)))
    v = admit_affine_edit(c, source, candidate)
    corners = []
    corner_maximum = F(0)
    for signs in itertools.product((-1, 1), repeat=2):
        x = tuple(signs[j] * c.radius * c.weights[j] for j in range(2))
        outputs = []
        for m in (source, candidate):
            outputs.append(tuple(m.bias[i] + sum(
                (m.matrix[i][j] * x[j] for j in range(2)), F(0)) for i in range(2)))
        difference = tuple(outputs[1][i] - outputs[0][i] for i in range(2))
        observed = max(abs(difference[i]) / c.weights[i] for i in range(2))
        corner_maximum = max(corner_maximum, observed)
        corners.append({"x": json_value(x), "difference": json_value(difference),
                        "weighted_norm": json_value(observed)})
    require(corner_maximum == F(5, 8) == v.nu_pair, "independent corner enumeration")
    require(v.alpha == F(1, 2) and v.nu_max == F(127, 192), "weighted budget")
    require(v.accepted and v.computed_pair_floor == F(121, 16), "weighted admission")
    return {"verdict": output(v), "corners": corners}


def micro_edits_require_aggregate_clock_check():
    c = contract()
    source, middle = maps(c)
    last = AffineMap(c.identity, c.coordinates, 2, middle.identity,
                     middle.matrix, (F(1, 2),))
    first_verdict = admit_affine_edit(c, source, middle)
    second_verdict = admit_affine_edit(c, middle, last)
    # The endpoint exposed as the NEXT state-transition map is generation 1 here.
    aggregate = AffineMap(c.identity, c.coordinates, 1, source.identity,
                         last.matrix, last.bias)
    aggregate_verdict = admit_affine_edit(c, source, aggregate)
    require(first_verdict.accepted and second_verdict.accepted, "two micro-edits")
    require(aggregate_verdict.nu_pair == F(1, 2), "aggregate doubles drift")
    require(aggregate_verdict.rejection_codes == ("drift_budget_exceeded",),
            "pair success does not certify aggregated clock transition")
    return {"first": output(first_verdict), "second": output(second_verdict),
            "aggregate_same_clock_step": output(aggregate_verdict)}


def coordinate_checks():
    c = contract()
    source, candidate = maps(c)
    unknown = AffineMap(c.identity, ("unknown",), 1, source.identity,
                        candidate.matrix, candidate.bias)
    c2 = contract(coordinates=("a", "b"), weights=(1, 1),
                  gain_upper=((0, 0), (0, 0)))
    s2 = AffineMap(c2.identity, c2.coordinates, 0, None, ((0, 0), (0, 0)), (0, 0))
    reordered = AffineMap(c2.identity, ("b", "a"), 1, s2.identity,
                         ((0, 0), (0, 0)), (0, 0))
    return {
        "unknown": expect_input("coordinate_mismatch",
                                lambda: admit_affine_edit(c, source, unknown)),
        "reordered": expect_input("coordinate_mismatch",
                                  lambda: admit_affine_edit(c2, s2, reordered)),
        "duplicate": expect_input("duplicate_coordinate",
                                  lambda: contract(coordinates=("a", "a"))),
    }


def exact_numeric_types():
    c = contract(coordinates=("a", "b"), weights=(1, 1),
                 gain_upper=((0, 0), (0, 0)))
    results = {}
    for label, value in (("bool", True), ("float", 0.25),
                         ("string", "1/4"), ("decimal", Decimal("0.25"))):
        results[label] = expect_input("exact_numeric_type_required",
                                     lambda value=value: contract(epsilon=value))
    results["mixed_weight_bool"] = expect_input(
        "exact_numeric_type_required",
        lambda: contract(coordinates=("a", "b"), weights=(1, True),
                         gain_upper=((0, 0), (0, 0))))
    results["mixed_matrix_bool"] = expect_input(
        "exact_numeric_type_required",
        lambda: AffineMap(c.identity, c.coordinates, 0, None,
                          ((0, True), (0, 0)), (0, 0)))
    return results


def integer_and_range_checks():
    c = contract()
    return {
        "bool_H": expect_input("integer_type_required", lambda: contract(H=True)),
        "zero_H": expect_input("integer_range", lambda: contract(H=0)),
        "negative_D": expect_input("integer_range", lambda: contract(D=-1)),
        "large_P": expect_input("integer_range", lambda: contract(P=MAX_CLOCK + 1)),
        "bool_generation": expect_input(
            "integer_type_required",
            lambda: AffineMap(c.identity, c.coordinates, True, None, ((0,),), (0,))),
        "zero_weight": expect_input("nonpositive_weight", lambda: contract(weights=(0,))),
        "zero_radius": expect_input("nonpositive_radius", lambda: contract(radius=0)),
        "negative_A": expect_input("negative_gain_upper",
                                  lambda: contract(gain_upper=((-1,),))),
        "negative_epsilon": expect_input("negative_error_parameter",
                                        lambda: contract(epsilon=-1)),
    }


def generator_rejected_before_consumption():
    consumed = {"coordinates": 0, "matrix": 0}

    def coordinate_generator():
        consumed["coordinates"] += 1
        yield "x"

    def matrix_generator():
        consumed["matrix"] += 1
        yield (0,)

    c = contract()
    first = expect_input("concrete_sequence_required",
                         lambda: contract(coordinates=coordinate_generator()))
    second = expect_input(
        "concrete_sequence_required",
        lambda: AffineMap(c.identity, c.coordinates, 0, None, matrix_generator(), (0,)))
    require(consumed == {"coordinates": 0, "matrix": 0}, "generator was consumed")
    return {"coordinates": first, "matrix": second, "consumed": consumed}


def shape_and_dimension_limits():
    c = contract()
    n = MAX_DIMENSION
    zero = tuple(tuple(0 for j in range(n)) for i in range(n))
    coordinates = tuple("x" + str(i) for i in range(n))
    largest = contract(coordinates=coordinates, weights=tuple(1 for i in range(n)),
                       gain_upper=zero, error_budget=0)
    source = AffineMap(largest.identity, coordinates, 0, None, zero,
                       tuple(0 for i in range(n)))
    candidate = AffineMap(largest.identity, coordinates, 1, source.identity, zero,
                          tuple(0 for i in range(n)))
    verdict = admit_affine_edit(largest, source, candidate)
    require(verdict.accepted and len(verdict.invariance_rows) == 2 * n, "n=64 valid")
    return {
        "maximum_dimension": {
            "n": n, "construction": "all weights=1; all matrix,bias entries=0",
            "accepted": verdict.accepted, "alpha": json_value(verdict.alpha),
            "nu_pair": json_value(verdict.nu_pair),
            "contract_identity": largest.identity, "source_identity": source.identity,
            "candidate_identity": candidate.identity,
        },
        "too_many": expect_input(
            "dimension_range",
            lambda: contract(coordinates=tuple("x" + str(i) for i in range(n + 1)))),
        "short_matrix_row": expect_input(
            "shape_mismatch",
            lambda: AffineMap(c.identity, c.coordinates, 0, None, ((),), (0,))),
        "long_bias": expect_input(
            "shape_mismatch",
            lambda: AffineMap(c.identity, c.coordinates, 0, None, ((0,),), (0, 0))),
    }


def rational_bit_limits():
    boundary = 1 << (MAX_INPUT_BITS - 1)
    accepted = []
    for value in (boundary, F(1, boundary)):
        c = contract(radius=value, gain_upper=((0,),), error_budget=0)
        v = evaluated(c, source_matrix=((0,),), candidate_bias=(0,))
        require(v.accepted, "256-bit normalized rational accepted")
        accepted.append({"radius": json_value(c.radius), "identity": c.identity,
                         "accepted": v.accepted})
    return {
        "accepted_256_bits": accepted,
        "numerator_257_bits": expect_input(
            "input_bits_exceeded", lambda: contract(radius=1 << MAX_INPUT_BITS)),
        "denominator_257_bits": expect_input(
            "input_bits_exceeded", lambda: contract(radius=F(1, 1 << MAX_INPUT_BITS))),
    }


def full_contract_binding():
    old = contract()
    changed = contract(epsilon=F(1, 1024))
    source, candidate = maps(old)
    require(old.name == changed.name and old.identity != changed.identity,
            "same name is not full policy equality")
    return expect_input("contract_identity_mismatch",
                        lambda: admit_affine_edit(changed, source, candidate))


def parent_and_generation_checks():
    c = contract()
    source, candidate = maps(c)
    wrong_parent = AffineMap(c.identity, c.coordinates, 1, "0" * 64,
                             candidate.matrix, candidate.bias)
    skipped = AffineMap(c.identity, c.coordinates, 2, source.identity,
                        candidate.matrix, candidate.bias)
    p = admit_affine_edit(c, source, wrong_parent)
    g = admit_affine_edit(c, source, skipped)
    require(p.rejection_codes == ("parent_identity_mismatch",), "wrong parent")
    require(g.rejection_codes == ("generation_not_successor",), "skipped generation")
    return {"wrong_parent": output(p), "skipped_generation": output(g)}


def immutable_snapshots_and_boundary_revalidation():
    coordinates = ["x"]
    weights = [1]
    gain = [[F(1, 2)]]
    c = contract(coordinates=coordinates, weights=weights, gain_upper=gain)
    matrix = [[F(1, 4)]]
    bias = [0]
    source = AffineMap(c.identity, c.coordinates, 0, None, matrix, bias)
    candidate = AffineMap(c.identity, c.coordinates, 1, source.identity,
                         matrix, [F(1, 4)])
    identities = (c.identity, source.identity, candidate.identity)
    coordinates[0] = "changed"
    weights[0] = 99
    gain[0][0] = 99
    matrix[0][0] = 99
    bias[0] = 99
    require(identities == (c.identity, source.identity, candidate.identity),
            "original mutable aliases leaked")
    v = admit_affine_edit(c, source, candidate)
    require(v.accepted and type(v.verified_inputs) is tuple, "immutable snapshots")
    for checked in v.verified_inputs:
        require(type(checked.coordinates) is tuple, "coordinate tuple")
    require(type(c.gain_upper) is tuple and type(c.gain_upper[0]) is tuple,
            "deep tuple conversion")
    frozen = []
    for value, field, replacement in ((c, "H", 7), (source, "bias", (1,)),
                                       (v, "accepted", False)):
        try:
            setattr(value, field, replacement)
        except FrozenInstanceError:
            frozen.append(type(value).__name__)
        else:
            raise AssertionError("frozen object allowed ordinary assignment")
    # Python reflection is not an isolation boundary. Revalidate at the public call.
    object.__setattr__(candidate, "bias", (True,))
    tampering = expect_input("exact_numeric_type_required",
                            lambda: admit_affine_edit(c, source, candidate))
    return {"before_tampering_verdict": output(v), "frozen": frozen,
            "reflection_tampering_rejected": tampering}


CASES = (
    exact_budget_equality,
    just_over_budget,
    map_staleness_changes_budget,
    negative_budget_rejects_noop,
    zero_budget_boundary,
    zero_gain_delay_independence,
    gain_violations_are_checked_on_both_maps,
    noncontractive_declared_upper,
    ordinary_invariance_on_both_maps,
    physical_error_invariance_is_separate,
    physical_error_boundary_equality,
    weighted_supremum_by_all_corners,
    micro_edits_require_aggregate_clock_check,
    coordinate_checks,
    exact_numeric_types,
    integer_and_range_checks,
    generator_rejected_before_consumption,
    shape_and_dimension_limits,
    rational_bit_limits,
    full_contract_binding,
    parent_and_generation_checks,
    immutable_snapshots_and_boundary_revalidation,
)


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    data = path.read_bytes()
    return {"path": path.name, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=True)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    folder = Path(args.output)
    folder.mkdir(parents=False, exist_ok=False)
    root = Path(__file__).resolve().parent
    started = utc()
    token = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = "f83-affine-admission-mac-" + token + "-" + uuid.uuid4().hex[:8]
    identities = [digest(root / name) for name in ("affine_admission.py", "qualify.py")]
    plan = {
        "schema": "f83-affine-admission-qualification-v1",
        "run_id": run_id, "created_utc": started,
        "cases": [case.__name__ for case in CASES],
        "source_identity": identities,
        "expected_case_count": len(CASES),
        "purpose": "Finite exact boundary checks, not training, speed or utility evidence.",
        "previous_trajectory_rows_replayed": 0,
    }
    write_json(folder / "PLAN.json", plan)
    begin = time.perf_counter_ns()
    records = []
    for case in CASES:
        case_begin = time.perf_counter_ns()
        record = {"case": case.__name__, "started_utc": utc()}
        try:
            record["result"] = case()
            record["status"] = "passed"
        except Exception as error:
            record["status"] = "failed"
            record["exception"] = type(error).__name__
            record["message"] = str(error)
            record["traceback"] = traceback.format_exc()
        record["elapsed_ns"] = time.perf_counter_ns() - case_begin
        records.append(record)
    elapsed = time.perf_counter_ns() - begin
    failures = sum(record["status"] != "passed" for record in records)
    results = {
        "run_id": run_id, "case_count": len(records),
        "passed": len(records) - failures, "failed": failures,
        "all_results_retained": True, "records": records,
        "interpretation": "Expected input/policy rejections count as passing tests; "
                          "not every submitted edit is admitted.",
    }
    write_json(folder / "RESULTS.json", results)
    exit_code = 1 if failures else 0
    run = {
        "run_id": run_id, "started_utc": started, "finished_utc": utc(),
        "command_argv": [sys.executable] + sys.argv,
        "cwd": os.getcwd(), "python": sys.version, "platform": platform.platform(),
        "source_identity": identities, "planned_exit_code": exit_code,
        "cases_evaluation_ns": elapsed,
        "timing_scope": "Case execution including small result conversion; "
                        "excludes process startup and final JSON writing. Not a benchmark.",
        "training_performed": False, "prior_trajectory_replayed": False,
        "independent_author_review": False,
    }
    write_json(folder / "RUN.json", run)
    inventory = [digest(folder / name)
                 for name in ("PLAN.json", "RESULTS.json", "RUN.json")]
    write_json(folder / "ARTIFACT_INVENTORY.json",
               {"run_id": run_id, "files": inventory,
                "self_excluded": True})
    print(json.dumps({"run_id": run_id, "cases": len(records),
                      "passed": len(records) - failures, "failed": failures,
                      "output": str(folder), "exit_code": exit_code}))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
