"""One fixed16 nonlinear-history qualification, with caller-owned full evidence.

This module owns no files or processes. Candidate and reference calls are
separate. Only a complete strict endpoint check is CERTIFIED; overlap alone
can at most be INCONCLUSIVE. Old qualification menus are not called.
"""
from dataclasses import fields, is_dataclass
from fractions import Fraction as F
from r381_h_journal_audit import AuditFailure, check
from r381_h_positive_reference import ReferenceInconclusive
from nonlinear_history_kernel import analyze
from nonlinear_history_cases import normal_cases, refusal_cases
from nonlinear_history_reference import Independent, original_coefficients
from nonlinear_history_saved_audit import (
    audit_backups, audit_compressions, audit_h_calls, audit_roots,
)
from nonlinear_history_policy_audit import audit_policy
from nonlinear_history_expectations import fixed_assertions, reference_scenarios

H_COUNTS = (4, 4, 4, 4, 8, 8, 4, 4, 0, 0, 2, 0, 2, 0, 0, 0)
ROOT_COUNTS = (1, 1, 0, 2, 0, 0, 0, 0)+(0,)*8
COMPRESSION_COUNTS = (3, 3, 3, 3, 6, 6, 3, 3, 0, 0, 1, 0, 1, 0, 0, 0)
BACKUP_COUNTS = (7, 7, 3, 3, 3, 3, 2, 2)+(0,)*8
REFUSALS = (
    "global monotone payoff span exceeded", "H strict global positive slope",
    "whole-action H root domain not certified",
    "rhs_grid_bits: bounded integer precision",
    "whole-action H root domain not certified", "full history child identity mismatch",
    "original nonlinear H coefficient mismatch", "NonlinearProfile required",
)


def snapshot(value):
    if is_dataclass(value) and not isinstance(value, type):
        return dict(type=type(value).__name__, fields={
            f.name: snapshot(getattr(value, f.name)) for f in fields(value)})
    if type(value) in (list, tuple):
        return [snapshot(x) for x in value]
    if type(value) is dict:
        return {k: snapshot(v) for k, v in value.items()}
    if value is None or type(value) in (F, str, int, bool):
        return value
    raise AuditFailure("unsupported fixed recipe input snapshot")


def totals(report, independent):
    entered = returned = grid = points = steps = roots = compression = backups = 0
    unknown = domain_points = inverse_calls = exact_inverses = lp_rows = 0
    for row in report["cases"]:
        j = row["candidate_journal"]
        if not row["candidate_entered"]:
            continue
        entered += j.get("h_entered", 0)
        returned += j.get("h_returned", 0)
        roots += j.get("isqrt_started", 0)
        compression += len(j.get("rhs_compressions", ()))
        backups += len(j.get("backups", ()))
        lp_rows += sum(len(x.get("lp", ())) for x in j.get("backups", ()))
        lp_rows += sum(len(x.get("lp", ())) for x in j.get("gain_rows", ()))
        for call in j.get("h_calls", ()):
            hj = call["h_journal"]
            domain_points += int(call["mode"] == "POINT")
            inverse_calls += int(call["mode"] == "INVERSE")
            result = hj.get("result")
            exact_inverses += int(isinstance(result, dict) and result.get("method") in
                                  ("EXACT_ZERO_ROOT", "EXACT_AFFINE_H"))
            points += hj.get("h_calls_entered", 0)
            steps += len(hj.get("steps", ()))
            work = hj.get("work")
            if not isinstance(work, dict):
                unknown += 1
            elif work["grid"] is not None:
                grid += work["grid"]["operations"]
    ref = independent.journal if independent is not None else {}
    h = ref.get("h", {})
    return dict(status=report["status"], cases_entered=report["candidate_entered"],
                cases_returned=report["candidate_returned"], cases_passed=report["cases_passed"],
                expected_refusals=report["expected_refusals"],
                inconclusive_cases=report["inconclusive_cases"],
                predicates_entered=report["predicates_entered"],
                predicates_passed=report["predicates_passed"],
                H_public_entered=entered, H_public_returned=returned,
                H_external_domain_points=domain_points, H_inverse_calls=inverse_calls,
                H_exact_inverse_calls=exact_inverses, candidate_LP_rows=lp_rows,
                retained_independent_LP_rows=sum(len(x["independent_lps"]) for x in report["cases"]),
                candidate_H_points=points, candidate_H_steps=steps,
                candidate_grid_operations=grid, H_calls_without_final_work=unknown,
                risk_isqrt_calls=roots, RHS_compressions=compression, backups=backups,
                reference_H_entered=h.get("point_entries", 0),
                reference_H_returned=h.get("point_returns", 0),
                reference_roots=h.get("root_entries", 0),
                reference_work=independent.h.metadata() if independent is not None else None,
                independent_rational_root_count=len(ref.get("root_bisections", ())),
                independent_rational_bisections=sum(len(x["steps"]) for x in ref.get("root_bisections", ())),
                direct_moment_scenarios=len(ref.get("scenario_rows", ())),
                old_affine_qualification_calls=0, old_general_H_qualification_calls=0,
                reference_isqrt_calls=0, model_calls=0, provider_calls=0,
                actual_R381_operator_admitted=False, machine_FP_bridge_established=False)


def one(case, row, report, independent):
    index, j = row["index"], row["candidate_journal"]
    caught, value = None, None
    row["candidate_entered"] = True
    report["candidate_entered"] += 1
    try:
        value = analyze(case["problem"], j)
        row["candidate_returned"] = True
        report["candidate_returned"] += 1
    except BaseException as error:
        caught = error
        row["candidate_exception"] = dict(type=type(error).__name__, message=str(error))
        if not ("error" in case and type(error) is ValueError and str(error) == case["error"]):
            raise
    normal = "error" not in case
    check(report, row, j["calls_entered"] == 1 and j["calls_returned"] == int(normal) and
          j["status"] == ("COMPLETE" if normal else "FAILED"), case["id"]+".candidate_terminal")
    if normal:
        check(report, row, caught is None and row["candidate_returned"] and
              value is j["result"] and j["first_error"] is None, case["id"]+".candidate_return_join")
    else:
        check(report, row, caught is not None and not row["candidate_returned"] and
              j["result"] is None and j["first_error"] == row["candidate_exception"],
              case["id"]+".exact_refusal_prefix")
        report["expected_refusals"] += 1
    check(report, row, len(j["rhs_compressions"]) == COMPRESSION_COUNTS[index] and
          len(j["backups"]) == BACKUP_COUNTS[index], case["id"]+".fixed_prefix_counts")
    roots = audit_roots(case, row, report)
    actual = audit_backups(case, row, report, roots) if normal else {}
    compressed = audit_compressions(case, row, report, actual)
    audit_h_calls(case, row, report, compressed)
    if not normal:
        if case["id"] in ("X03", "X05"):
            check(report, row, j["h_entered"] == 2 and
                  j["rhs_compressions"][0]["status"] == "COMPLETE" and
                  not j.get("whole_domain_admitted", False), case["id"]+".post_H_domain_refusal")
        row["status"] = "EXPECTED_REFUSAL"
        report["cases_passed"] += 1
        return
    audit_policy(case, row, report)
    fixed_assertions(case, row, report)
    reference_scenarios(case, row, report, independent)
    try:
        for call in j["h_calls"]:
            independent.inverse_endpoints(case["id"], call, row)
    except ReferenceInconclusive as error:
        row.update(status="INCONCLUSIVE", reference_inconclusive=dict(
            type=type(error).__name__, message=str(error)))
        report["inconclusive_cases"] += 1
        return
    row["status"] = "CERTIFIED"
    report["cases_passed"] += 1


def output_shape(report):
    """Count occurrence positions, including aliases repeated by JSON."""
    stack, rational, wire_count, nodes, max_bits, max_wire = [(report, 0)], 0, 0, 0, 0, 0
    while stack:
        value, depth = stack.pop()
        nodes += 1
        if depth > 64 or nodes > 800000:
            raise AuditFailure("fixed output structural cap")
        if type(value) is F:
            rational += 1
            max_bits = max(max_bits, abs(value.numerator).bit_length(),
                           value.denominator.bit_length())
        elif type(value) in (list, tuple):
            if (type(value) is list and len(value) == 2 and
                    all(type(x) is str for x in value) and
                    value[0].lstrip("-").isdigit() and value[1].isdigit()):
                if max(map(len, value)) > 2500:
                    raise AuditFailure("fixed rational wire length cap")
                wire_count += 1
                max_wire = max(max_wire, abs(int(value[0])).bit_length(),
                               int(value[1]).bit_length())
            stack.extend((x, depth+1) for x in value)
        elif type(value) is dict:
            stack.extend((x, depth+1) for x in value.values())
        elif value is not None and type(value) not in (str, int, bool):
            raise AuditFailure("fixed output contains unsupported object")
    if rational+wire_count > 40000 or max_bits > 2048 or max_wire > 1024:
        raise AuditFailure("fixed output rational budget")
    return dict(Fraction_occurrences=rational, rational_wire_occurrences=wire_count,
                maximum_fraction_bits=max_bits, maximum_wire_bits=max_wire,
                traversal_nodes=nodes, includes_repeated_serialization_positions=True)


def run_fixed(report):
    if type(report) is not dict or report:
        raise AuditFailure("fresh caller-owned nonlinear fixed16 report")
    report.update(schema="hepta.nonlinear-history.fixed16.v1", status="STARTED",
                  candidate_entered=0, candidate_returned=0, expected_refusals=0,
                  cases_passed=0, inconclusive_cases=0, predicates_entered=0,
                  predicates_passed=0, cases=[], independent={}, preflight_checks=[],
                  final_checks=[], current_case_index=None, first_error=None,
                  final_retention_error=None, summary=None)
    reference, primary = None, None
    try:
        reference = Independent(report)
        cases = normal_cases()+refusal_cases()
        pre = dict(checks=report["preflight_checks"])
        check(report, pre, tuple(c["id"] for c in cases) ==
              tuple(["N%02d" % i for i in range(1, 9)]+["X%02d" % i for i in range(1, 9)]),
              "fixed16_complete_order")
        check(report, pre, tuple(c["h_public_calls"] for c in cases) == H_COUNTS and
              tuple(c.get("isqrt_calls", 0) for c in cases) == ROOT_COUNTS and
              tuple(c["error"] for c in cases[8:]) == REFUSALS, "independent_fixed_counts_and_errors")
        original = original_coefficients("SOURCE_COEFFICIENT_REAL_LIFT")
        parameter = original_coefficients("PROFILE_PARAMETER_REAL_LIFT")
        report["independent_original_lifts"] = dict(source=original, parameter=parameter)
        check(report, pre, original[0] != parameter[0] and original[1] == parameter[1],
              "original_H_lifts_remain_distinct")
        for index, case in enumerate(cases):
            row = dict(index=index, id=case["id"], status="STARTED",
                       input=snapshot(case), candidate_entered=False, candidate_returned=False,
                       candidate_exception=None, candidate_journal={}, checks=[],
                       independent_lps=[], independent_inverse_checks=[],
                       direct_scenario_indices=[], h_audits_completed=0)
            report["cases"].append(row)
            report["current_case_index"] = index
            one(case, row, report, reference)
        final = dict(checks=report["final_checks"])
        check(report, final, report["candidate_entered"] == 16 and
              report["candidate_returned"] == 8 and report["expected_refusals"] == 8 and
              report["cases_passed"]+report["inconclusive_cases"] == 16, "complete_fixed16")
        summary = totals(report, reference)
        check(report, final, summary["H_public_entered"] == summary["H_public_returned"] == 44 and
              summary["risk_isqrt_calls"] == 4 and summary["RHS_compressions"] == 32 and
              summary["backups"] == 30 and summary["H_calls_without_final_work"] == 0 and
              summary["H_external_domain_points"] == 24 and summary["H_inverse_calls"] == 20 and
              summary["H_exact_inverse_calls"] == 7 and summary["candidate_LP_rows"] ==
              summary["retained_independent_LP_rows"] == 59,
              "fixed_actual_operation_counts")
        check(report, final, summary["candidate_H_points"] <= 709 and
              summary["candidate_H_steps"] <= 659 and
              summary["candidate_grid_operations"] <= 2051402 and
              summary["reference_H_entered"] <= 26 and summary["reference_roots"] == 0 and
              summary["reference_work"]["operations"] <= 60010, "fixed_work_upper_bounds")
        roots = reference.journal["root_bisections"]
        check(report, final, len(roots) == 3 and
              {x["radicand"] for x in roots} == {F(65, 64), F(67, 64), F(17, 16)} and
              all(x["status"] == "COMPLETE" and len(x["steps"]) == 192 for x in roots) and
              len(reference.journal["root_cache_requests"]) == 5 and
              summary["direct_moment_scenarios"] == 21, "independent_reference_menu")
        if report["inconclusive_cases"]:
            report["status"] = "INCONCLUSIVE"
            reference.journal["status"] = "INCONCLUSIVE"
        else:
            h = reference.h.journal
            check(report, final, h["point_entries"] == h["point_returns"] == 26 and
                  all(x["status"] == "ENCLOSED" and x["x"] != 0 for x in h["points"]) and
                  h["first_error"] is None and h["cosh_terms_completed"] == h["cosh_terms_started"] == 3328 and
                  h["log_terms_completed"] == h["log_terms_started"] == 8480,
                  "independent_H_global_complete_counts")
            report["status"] = reference.journal["status"] = "PASS"
            h["status"] = "COMPLETE"
        report["current_case_index"] = None
        report["summary"] = totals(report, reference)
        report["output_shape"] = output_shape(report)
    except BaseException as error:
        primary = error
        try:
            report.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        except BaseException as retention_error:
            try:
                error.add_note("nonlinear qualifier prefix also failed: "+type(retention_error).__name__)
            except BaseException:
                pass
        raise
    finally:
        try:
            report["summary"] = totals(report, reference)
        except BaseException as error:
            try:
                record = dict(type=type(error).__name__, message=str(error))
                report.update(status="FAILED", final_retention_error=record)
                if primary is None:
                    report["first_error"] = record
            except BaseException:
                pass
            if primary is None:
                raise
    return report["summary"]
