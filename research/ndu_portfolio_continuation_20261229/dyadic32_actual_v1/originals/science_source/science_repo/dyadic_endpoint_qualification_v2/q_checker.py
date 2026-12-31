"""Independent postseal constraints and exactly eight original backend admissions."""
import hashlib
from .q_anchors import candidate_work_and_refusals, positive_anchor
from .q_calls import backend_one
from .q_contract import CASE_IDS, POSITIVE_IDS, ATTEMPT_SUM_LIMIT, BACKEND_WORK_LIMIT
from .q_decode import check_wires
from .q_io import Failure, identity, read_bytes, safe_error
from .q_semantics import Checks, semantic_check
from .q_snapshot import snapshot


def category_delta(check, before):
    return {name: count - before.get(name, 0) for name, count in sorted(check.categories.items())
            if count != before.get(name, 0)}


def work_view(row, check):
    work = row["work"]
    kinds = work["by_kind"]
    check(type(kinds) is list and all(type(x) is list and len(x) == 3 for x in kinds),
          "work.record_kind_shape")
    check(all(type(x[0]) is str and type(x[1]) is int and type(x[2]) is int for x in kinds),
          "work.record_kind_types")
    check(all(type(work[key]) is int for key in (
        "attempts", "completed", "operation_limit", "elapsed_ns", "deadline_ns",
        "maximum_integer_bits_observed")) and type(work["expired"]) is bool,
          "work.record_scalar_types")
    return {**work, "by_kind": tuple(tuple(x) for x in kinds)}


def check_candidate_records(cases, rows, writer, check):
    check(tuple(x["case_id"] for x in cases) == CASE_IDS and
          tuple(x["case_id"] for x in rows) == CASE_IDS, "records.case_order")
    original_cases, original_records = [], []
    for case, row in zip(cases, rows):
        check(type(row["call_keywords"]) is dict and
              set(row["call_keywords"]) == {"deadline_ns", "operation_limit"}, "records.call_keywords")
        check(type(row["call_keywords"]["deadline_ns"]) is int and
              type(row["call_keywords"]["operation_limit"]) is int, "records.call_keyword_types")
        status = "RETURN" if row["status"] == "RETURNED" else row["status"]
        original_cases.append((case["case_id"], case["request"], case["keywords"], case["expected_error"]))
        original_records.append({"kind": status, "actual_code": row.get("error", {}).get("code"),
                                 "declared_deadline_ns": row["call_keywords"]["deadline_ns"],
                                 "work": work_view(row, check)})
    attempts = candidate_work_and_refusals(tuple(original_cases), original_records, check)
    writer.write("postseal/REFUSAL_CHECKS.json", {
        "schema": "hepta.dyadic-qualification.work-refusals.v2", "checked_candidate_records": 24,
        "checked_expected_refusals": 16, "candidate_attempts": attempts,
        "assertions_so_far": check.count, "categories": dict(sorted(check.categories.items())),
        "record_adapter": "field renaming and list-to-tuple only; original files remain sealed",
        "records": [{"case_id": row["case_id"], "status": row["status"],
                     "actual_code": row.get("error", {}).get("code"),
                     "pin": identity(writer.root / ("candidate/" + row["case_id"] + ".json"))}
                    for row in rows]})
    return attempts


def direction_shapes(backend, n, y, check):
    from joint_mass_trainable_critic_v1.contract import JointDirection
    check(type(backend) is JointDirection, "backend.nominal_type")
    check(type(backend.belief_direction) is tuple and len(backend.belief_direction) == n,
          "direction.belief_shape")
    for cube, a, b, c in ((backend.kernel_direction, n, n, y),
                          (backend.critic_direction, y, n, n)):
        check(type(cube) is tuple and len(cube) == a, "direction.cube_shape")
        for matrix in cube:
            check(type(matrix) is tuple and len(matrix) == b, "direction.matrix_shape")
            for row in matrix:
                check(type(row) is tuple and len(row) == c, "direction.row_shape")


def original_bytes(value, pin, writer, check, code):
    raw = read_bytes(writer.root / pin["path"])
    check((len(raw), hashlib.sha256(raw).hexdigest()) == (pin["bytes"], pin["sha256"]),
          code + ".file_identity")
    check(snapshot(value) == raw, code + ".typed_bytes")


def backend_work(row, check):
    work, kinds = row["work"], row["work"]["by_kind"]
    check(type(kinds) is list and all(type(x) is list and len(x) == 2 and
          type(x[0]) is str and type(x[1]) is int for x in kinds), "backend.work_kinds")
    check(kinds == sorted(kinds) and len({x[0] for x in kinds}) == len(kinds),
          "backend.work_kind_order")
    check(sum(x[1] for x in kinds) == work["attempts"] and
          all(x[1] > 0 for x in kinds), "backend.work_sum")
    check(1 <= work["attempts"] <= BACKEND_WORK_LIMIT and
          work["operation_limit"] == BACKEND_WORK_LIMIT and work["expired"] is False and
          work["elapsed_ns"] >= 0 and work["deadline_ns"] > 0, "backend.work_bounds")
    check(work["completed_branches"] == 0 and dict(kinds).get("finish") == 1,
          "backend.validate_only")
    check((row["validate_calls"], row["finish_calls"], row["directional_moments_calls"]) == (1, 1, 0),
          "backend.recorded_calls")
    return work["attempts"]


def check_all(root, cases, values, rows, input_pins, writer, checkpoint):
    check = Checks(checkpoint)
    check(len(cases) == len(rows) == 24 and tuple(values) == POSITIVE_IDS,
          "postseal.fixed_sets")
    candidate_attempts = check_candidate_records(cases, rows, writer, check)
    row_by_name = {row["case_id"]: row for row in rows}
    backend_attempts, completed, checks_pins = 0, 0, []
    for case in cases[:8]:
        checkpoint()
        name, request = case["case_id"], case["request"]
        value, row = values[name], row_by_name[name]
        before, start = dict(check.categories), check.count
        failure, backend_row = Failure(), None
        try:
            original_bytes(request, input_pins[name]["input"], writer, check, "input")
            original_bytes(value, row["originals"]["result"], writer, check, "result.before")
            n, y = len(request.base.belief), len(request.outcome_ids)
            direction_shapes(value.backend, n, y, check)
            semantic_check(request, value, check)
            check_wires(name, request, value, {"raw": row["originals"]}, writer, check)
            positive_anchor(name, request, value, check)
            dimensions, backend_row = backend_one(name, value.backend, writer, checkpoint)
            check(dimensions == (n, y), "backend.actual_dimensions")
            backend_attempts += backend_work(backend_row, check)
            completed += 1
            original_bytes(value, row["originals"]["result"], writer, check, "result.after")
            original_bytes(request, input_pins[name]["input"], writer, check, "input.after")
            pin = writer.write("postseal/" + name + ".checks.json", {
                "schema": "hepta.dyadic-qualification.independent-case.v2", "case_id": name,
                "status": "PASSED", "assertions": check.count - start,
                "categories": category_delta(check, before), "expected_dimensions": [n, y],
                "backend_record": identity(writer.root / ("postseal/" + name + ".backend.json")),
                "input_unchanged": True, "candidate_typed_result_unchanged": True,
                "wire_source_and_evidence_exact": True, "hand_anchor": name[:3],
                "posterior_floor_verified": False, "rust_count_law_qualified": False})
            checks_pins.append(pin)
        except BaseException as exc:
            failure.remember(exc, "independent_postseal_case")
            failure.attempt("independent_postseal_case_retention", lambda: writer.write(
                "postseal/" + name + ".checks.json", {
                    "case_id": name, "status": "FAILED", "primary": safe_error(failure.error),
                    "assertions": check.count - start, "categories": category_delta(check, before),
                    "backend_record_returned": backend_row is not None,
                    "completed_backend_validations_so_far": completed}, emergency=True))
        failure.reraise()
        checkpoint()
    check(completed == 8 and candidate_attempts + backend_attempts <= ATTEMPT_SUM_LIMIT,
          "postseal.total_work")
    return {"status": "PASSED", "independent_assertions": check.count,
            "categories": dict(sorted(check.categories.items())), "case_checks": checks_pins,
            "candidate_attempts": candidate_attempts, "backend_attempts": backend_attempts,
            "total_attempts": candidate_attempts + backend_attempts,
            "declared_attempt_cap_including_first_overlimit": ATTEMPT_SUM_LIMIT,
            "backend_validate_calls": completed, "work_finish_calls": completed,
            "directional_moments_calls": 0, "independent_reference": "constraints plus fixed hand anchors",
            "quantizer_sort_or_wire_helpers_used_as_reference": False,
            "backend_definition_import_is_not_a_scientific_reference_call": True,
            "q_floor_verified": False, "calibration_error": None, "physical_cost": None}
