"""SOURCE_ONLY fixed16 qualifier; caller retains the complete dict on failure.

No file or process lifecycle here. Candidate and independent reference work are
separate. INCONCLUSIVE is not PASS. The frozen16 recipes are not changed.
"""
from fractions import Fraction

from dyadic_interval import IntervalFailure
from r381_general_h_bridge import enclose_h, inverse_enclosure
from r381_h_bridge_cases import fixed_cases
from r381_h_journal_audit import AuditFailure, audit_journal, check
from r381_h_positive_reference import PositiveReference, ReferenceInconclusive
from r381_h_positive_reference import original_coefficients


def _coefficients(case, report, row):
    spec = case["spec"]
    if spec.target in ("SOURCE_COEFFICIENT_REAL_LIFT", "PROFILE_PARAMETER_REAL_LIFT"):
        a, b = original_coefficients(spec.target)
    elif case["id"] == "E05":
        a, b = Fraction(3, 2), Fraction(-1, 4)
    elif case["id"] == "E06":
        a, b = Fraction(3, 2), Fraction(0)
    else:
        raise AuditFailure("unexpected normal reference target")
    check(report, row, (spec.a, spec.b) == (a, b),
          case["id"] + ".independent_coefficient_identity")
    return a, b


def _reference_case(case, row, report, reference):
    a, b = _coefficients(case, report, row)
    result = row["candidate_journal"]["result"]
    record = dict(status="STARTED", root_indices=[], root_bands=[],
                  point_indices=[], point_bands=[], endpoint_certified=False)
    row["reference"] = record
    if case["id"] in ("E06", "E07"):
        check(report, row, result["bracket"] == case["exact_bracket"],
              case["id"] + ".reference_exact_root")
        record.update(status="CERTIFIED", endpoint_certified=True,
                      method="EXACT_RATIONAL_OR_ZERO")
        return

    def point(x, suffix):
        record["point_indices"].append(len(reference.journal["points"]))
        band = reference.point(a, b, x, case["id"] + "_" + suffix)
        record["point_bands"].append(band)
        return band

    if case["mode"] == "POINT":
        band = point(case["arguments"][0], "INDEPENDENT_POINT")
        low, high = result["interval"]
        check(report, row, max(low, band[0]) <= min(high, band[1]),
              case["id"] + ".point_reference_consistency")
        if not (low <= band[0] <= band[1] <= high):
            raise ReferenceInconclusive("finite reference does not certify candidate point endpoints")
        record.update(status="CERTIFIED", endpoint_certified=True,
                      method="INDEPENDENT_POINT_CONTAINMENT")
        return

    domains = {"E03": (Fraction(-4), Fraction(4)),
               "E04": (Fraction(0), Fraction(1)),
               "E05": (Fraction(-1), Fraction(0)),
               "E08": (Fraction(-1), Fraction(0))}
    rhs_low, rhs_high = case["arguments"]
    requests = (rhs_low,) if rhs_low == rhs_high else (rhs_low, rhs_high)
    for ordinal, rhs in enumerate(requests):
        record["root_indices"].append(len(reference.journal["roots"]))
        band = reference.inverse(a, b, rhs, domains[case["id"]],
                                 case["id"] + "_ROOT_" + str(ordinal))
        record["root_bands"].append(band)
        low, high = result["bracket"]
        check(report, row, max(low, band[0]) <= min(high, band[1]),
              case["id"] + ".root_reference_consistency." + str(ordinal))
    low, high = result["bracket"]
    if case["id"] == "E08":
        check(report, row, -1 <= low <= high <= 0, "E08.small_reference_domain")
    lower_h = point(low, "RETURNED_LOW")
    upper_h = point(high, "RETURNED_HIGH")
    record["endpoint_tests"] = dict(lower=(lower_h[1], rhs_low),
                                   upper=(rhs_high, upper_h[0]))
    if not (lower_h[1] <= rhs_low and rhs_high <= upper_h[0]):
        raise ReferenceInconclusive("finite reference does not certify candidate inverse endpoints")
    record.update(status="CERTIFIED", endpoint_certified=True,
                  method="INDEPENDENT_ENDPOINT_H_INEQUALITIES")


def _input_record(case):
    spec = case["spec"]
    return dict(id=case["id"], mode=case["mode"],
                spec=dict(target=spec.target, a=spec.a, b=spec.b,
                          domain=(spec.domain_low, spec.domain_high)),
                arguments=case["arguments"], precision=case["precision"],
                expected=case["expected"], exact_error=case.get("error"))


def _one(case, row, report, reference):
    journal = row["candidate_journal"]
    report["candidate_entered"] += 1
    row["candidate_entered"] = True
    caught = None
    try:
        if case["mode"] == "POINT":
            result = enclose_h(case["spec"], case["arguments"][0],
                               case["precision"], journal)
        else:
            result = inverse_enclosure(case["spec"], case["arguments"][0],
                                       case["arguments"][1], case["precision"], journal)
        row["candidate_returned"] = True
        report["candidate_returned"] += 1
    except BaseException as error:
        caught = error
        row["candidate_exception"] = dict(type=type(error).__name__, message=str(error))
        if not (case["expected"] == "REFUSED" and type(error) is IntervalFailure and
                str(error) == case["error"]):
            raise
    if case["expected"] == "REFUSED":
        check(report, row, caught is not None, case["id"] + ".refusal_required")
        report["candidate_expected_refusals"] += 1
    else:
        check(report, row, caught is None and row["candidate_returned"] and
              result is journal["result"], case["id"] + ".return_join")
    audit_journal(case, row, report)
    if case["expected"] == "REFUSED":
        row["status"] = "EXPECTED_REFUSAL"
        report["cases_passed"] += 1
        return
    if "exact_rhs_width" in case:
        check(report, row, case["arguments"][1]-case["arguments"][0] ==
              case["exact_rhs_width"], case["id"] + ".fixed_rhs_width")
    if "exact_rhs_width_over_m" in case:
        check(report, row, result["rhs_width_over_m"] == case["exact_rhs_width_over_m"],
              case["id"] + ".fixed_inherited_width")
    try:
        _reference_case(case, row, report, reference)
    except ReferenceInconclusive as error:
        row.update(status="INCONCLUSIVE", reference_inconclusive=dict(
            type=type(error).__name__, message=str(error)))
        if row["reference"] is not None:
            row["reference"]["status"] = "INCONCLUSIVE"
        report["inconclusive_cases"] += 1
        return
    row["status"] = "CERTIFIED"
    report["cases_passed"] += 1


def _totals(report, reference):
    known_h = 0
    known_grid = 0
    unfinished = 0
    for row in report["cases"]:
        journal = row["candidate_journal"]
        if not row["candidate_entered"]:
            continue
        if not isinstance(journal.get("work"), dict):
            unfinished += 1
            continue
        known_h += journal["h_calls_entered"]
        grid = journal["work"]["grid"]
        if grid is not None:
            known_grid += grid["operations"]
    return dict(
        status=report["status"], candidate_entered=report["candidate_entered"],
        candidate_returned=report["candidate_returned"],
        exact_refusals=report["candidate_expected_refusals"],
        cases_passed=report["cases_passed"], inconclusive_cases=report["inconclusive_cases"],
        predicates_entered=report["predicates_entered"],
        predicates_passed=report["predicates_passed"],
        candidate_H_points_known=known_h, candidate_grid_operations_known=known_grid,
        candidate_calls_without_final_work=unfinished,
        reference_H_points_entered=reference.journal["point_entries"],
        reference_H_points_returned=reference.journal["point_returns"],
        reference_roots_entered=reference.journal["root_entries"],
        reference_roots_returned=reference.journal["root_returns"],
        reference_work=reference.metadata(), model_calls=0, provider_calls=0,
        original_machine_inverse_admitted=False, deployed_generator_admitted=False)


def run_fixed(report):
    if type(report) is not dict or report:
        raise AuditFailure("fresh caller-owned fixed16 report")
    report.update(schema="hepta.r381.real-H-fixed16.v1", status="STARTED",
                  candidate_entered=0, candidate_returned=0,
                  candidate_expected_refusals=0, cases_passed=0, inconclusive_cases=0,
                  predicates_entered=0, predicates_passed=0, cases=[],
                  preflight_checks=[], final_checks=[], reference={}, current_case_index=None,
                  first_error=None, final_retention_error=None, summary=None)
    reference = PositiveReference(report["reference"])
    primary = None
    try:
        source = original_coefficients("SOURCE_COEFFICIENT_REAL_LIFT")
        profile = original_coefficients("PROFILE_PARAMETER_REAL_LIFT")
        preflight = dict(checks=report["preflight_checks"])
        check(report, preflight, source[0] != profile[0] and source[1] == profile[1],
              "independent_original_target_lifts_are_distinct")
        report["independent_decoded_coefficients"] = dict(source=source, profile=profile)
        cases = fixed_cases()
        check(report, preflight, tuple(c["id"] for c in cases) ==
              tuple(["E%02d" % i for i in range(1, 9)] +
                    ["R%02d" % i for i in range(1, 9)]), "fixed_recipe_order")
        for index, case in enumerate(cases):
            row = dict(index=index, id=case["id"], status="STARTED",
                       input=_input_record(case), candidate_entered=False,
                       candidate_returned=False, candidate_exception=None,
                       candidate_journal={}, reference=None, checks=[],
                       reference_point_start=reference.journal["point_entries"],
                       reference_root_start=reference.journal["root_entries"])
            report["cases"].append(row)
            report["current_case_index"] = index
            _one(case, row, report, reference)
            row["reference_point_end"] = reference.journal["point_entries"]
            row["reference_root_end"] = reference.journal["root_entries"]
        final = dict(checks=report["final_checks"])
        check(report, final, report["candidate_entered"] == 16 and
              report["candidate_returned"] == 8 and
              report["candidate_expected_refusals"] == 8, "fixed_candidate_call_totals")
        check(report, final, report["cases_passed"]+report["inconclusive_cases"] == 16,
              "complete_menu_without_promoting_inconclusive")
        negative = report["cases"][0]["candidate_journal"]["result"]["interval"]
        positive = report["cases"][1]["candidate_journal"]["result"]["interval"]
        symmetry = 2*source[0]*Fraction(7, 8)
        check(report, final, positive[0]-negative[1] <= symmetry <= positive[1]-negative[0],
              "source_point_symmetry_compatibility")
        totals = _totals(report, reference)
        check(report, final, totals["candidate_H_points_known"] <= 389 and
              totals["candidate_calls_without_final_work"] == 0 and
              totals["reference_H_points_entered"] <= 1174 and
              totals["reference_roots_entered"] <= 6, "finite_total_work_caps")
        if report["inconclusive_cases"] == 0:
            rj = reference.journal
            nonzero = sum(row["x"] != 0 for row in rj["points"])
            check(report, final, rj["point_entries"] == rj["point_returns"] and
                  rj["root_entries"] == rj["root_returns"] == 6,
                  "independent_all_returns")
            check(report, final, rj["cosh_terms_started"] == rj["cosh_terms_completed"] ==
                  128*nonzero, "independent_cosh_term_counts")
            check(report, final, rj["log_terms_started"] == rj["log_terms_completed"] ==
                  160*(2*nonzero+int(rj["log2"] is not None)),
                  "independent_log_term_counts")
            check(report, final, all(row["status"] == "ENCLOSED" for row in rj["points"]) and
                  all(row["status"] == "ENCLOSED" for row in rj["roots"]) and
                  rj["first_error"] is None, "independent_clean_terminal")
            report["status"] = "PASS"
            rj["status"] = "COMPLETE"
        else:
            report["status"] = "INCONCLUSIVE"
            reference.journal["status"] = "INCONCLUSIVE"
    except BaseException as error:
        primary = error
        try:
            report.update(status="FAILED", first_error=dict(
                type=type(error).__name__, message=str(error)))
        except BaseException as retention_error:
            try:
                error.add_note("qualifier report also failed: " + type(retention_error).__name__)
            except BaseException:
                pass
        raise
    finally:
        try:
            report["summary"] = _totals(report, reference)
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
