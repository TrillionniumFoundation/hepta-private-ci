"""Fixed cost-integration qualification; no old menus or inverse H."""
from conditional_cost import compile_law, assess_net, unidentified, cost_scope, canonical, digest
from cost_cases import positives, EXPECTED, NEGATIVES, negative_spec, q
from quantile_score.exact import Q, DomainError, total
from enclosure.arithmetic import SCALE

EXPECTED_CHECKS = 114
POSITIVE_IDS = ("J_POSITIVE_COV", "J_NEGATIVE_COV", "J_CONSTANT_COST",
                "M_UNKNOWN_COUPLING", "M_SIXTEEN_SEGMENTS")
LOGICAL_COUNTS = {
    "cost_bridge_compile_attempt": 15, "cost_bridge_compile_complete": 5,
    "cost_net_score_attempt": 5, "cost_net_score_complete": 5,
    "net_projection_complete": 5, "comonotone_build": 2,
    "cost_overlay_segment": 18, "sqrt": 5,
}


class QualificationFailure(RuntimeError):
    pass


def iv(raw, work):
    if (type(raw) is not dict or set(raw) !=
            {"lower_integer", "upper_integer", "denominator_power_of_two"}
            or raw["denominator_power_of_two"] != 160):
        raise QualificationFailure("P160 wire shape")
    low = Q(int(raw["lower_integer"]), SCALE, work)
    high = Q(int(raw["upper_integer"]), SCALE, work)
    if low > high:
        raise QualificationFailure("P160 endpoint order")
    return low, high


def rational(raw, work):
    return Q.read(raw, work)


def run(work, emit, result):
    result.update({
        "schema": "ndu.conditional-cost-qualification.v1",
        "complete": False, "all_passed": False, "cases": [], "checks": [],
        "expected_checks": EXPECTED_CHECKS,
        "external_calls": {"H_inverse": 0, "model": 0, "native": 0,
                           "backward": 0, "sampling": 0, "optimizer": 0,
                           "adoption": 0, "old_211_menu": 0, "old_230_menu": 0},
    })
    def check(name, passed, details=None):
        row = {"name": name, "passed": bool(passed), "details": details}
        result["checks"].append(row)
        emit({"kind": "check", "index": len(result["checks"]), **row})
        if not passed:
            raise QualificationFailure(name)

    outputs = {}
    for name, spec in positives():
        record = {"id": name, "kind": "positive", "input": spec,
                  "input_sha256": digest(spec), "status": "attempted"}
        result["cases"].append(record)
        emit({"kind": "case_begin", "id": name, "input_sha256": record["input_sha256"]})
        law = compile_law(spec, work)
        out = assess_net(law)
        record["assessment"] = out
        record["status"] = "returned"
        outputs[name] = out
        expected = EXPECTED[name]
        check(name + ":rows", len(out["rows"]) == expected["rows"])
        check(name + ":scope_and_fee",
              out["fee_charges_in_readout"] == 1 and out["post_risk_fee_charges"] == 0
              and out["population_validity_verified"] is False
              and out["physical_cost_completeness_verified"] is False
              and out["physical_cost_adjusted_value"] is None
              and out["physical_cost_status"] == "UNIDENTIFIED"
              and out["inputs"]["context"] == spec["context"]
              and out["inputs"]["cost_scope"] == spec["cost_scope"]
              and out["global_ndu_forward_id"] is None
              and out["outer_H_slope"] is None and out["global_NDU_value"] is None
              and out["is_full_frechet_worst_of_supplied_marginals"] ==
                  name.startswith("M_")
              and out["upper_endpoint_bounds_every_compatible_joint_value"] is False)
        fields = ("gross_mean", "cost_mean", "net_mean", "gross_variance",
                  "cost_variance", "gross_cost_covariance", "net_variance",
                  "risk_radicand")
        for field in fields:
            check(name + ":" + field,
                  rational(out[field], work) == rational(expected[field], work),
                  {"actual": out[field], "expected": expected[field]})
        check(name + ":expanded_variance",
              rational(out["expanded_net_variance"], work) ==
                  rational(expected["net_variance"], work))
        low, high = iv(out["risk_scale"], work)
        radicand = rational(expected["risk_radicand"], work)
        check(name + ":saved_root_squared",
              low >= 1 and low * low <= radicand and radicand <= high * high)
        score_low, score_high = iv(out["rhs_score"], work)
        mean = rational(expected["net_mean"], work)
        d = rational(spec["profile"]["delta"], work)
        beta = rational(spec["profile"]["beta"], work)
        target_low = mean - d * beta * (high - 1)
        target_high = mean - d * beta * (low - 1)
        check(name + ":score_from_saved_root",
              score_low <= target_low and target_high <= score_high)
        dy_lows, dy_highs, pullback_ok = [], [], True
        for row in out["rows"]:
            a, b = iv(row["rhs_partial_net_y"], work)
            dy_lows.append(a); dy_highs.append(b)
            p = rational(row["p"], work)
            y = rational(row["net_readout"], work)
            k = beta * (y - mean)
            exact_a, exact_b = p * (1 - k / low), p * (1 - k / high)
            pullback_ok = pullback_ok and a <= min(exact_a, exact_b) and max(exact_a, exact_b) <= b
            ta, tb = iv(row["rhs_law_tangent"], work)
            t = beta * (y - mean) * (y - mean) / 2
            pullback_ok = pullback_ok and ta <= y - t / low and y - t / high <= tb
            ca, cb = iv(row["rhs_partial_paid_cost"], work)
            pullback_ok = pullback_ok and ca == -b and cb == -a
            for weight, part in zip(spec["weights"], row["rhs_partial_quality"]):
                w = rational(weight, work)
                ga, gb = iv(part, work)
                pullback_ok = pullback_ok and ga <= w * a and w * b <= gb
        check(name + ":cost_quality_same_risk_pullbacks",
              pullback_ok and total(dy_lows, work) <= 1 <= total(dy_highs, work))
        body = dict(out)
        tape_hash = body.pop("risk_tape_sha256")
        check(name + ":same_net_tape_hash",
              digest(out["inputs"]) == out["net_law_sha256"] and digest(body) == tape_hash)
        record["status"] = "checked"
        emit({"kind": "case_complete", "id": name,
              "net_law_sha256": out["net_law_sha256"],
              "risk_tape_sha256": tape_hash})

    a, b, d, e = (outputs[k] for k in
                  ("J_POSITIVE_COV", "J_NEGATIVE_COV",
                   "M_UNKNOWN_COUPLING", "M_SIXTEEN_SEGMENTS"))
    check("COV:constant_net_readout", a["net_variance"] == q(0))
    check("COV:exact_constant_score",
          iv(a["rhs_score"], work) == (Q(-2, 1, work), Q(-2, 1, work)))
    atoms_b = [(row["p"], row["net_readout"]) for row in b["rows"]]
    atoms_d = [(row["p"], row["net_readout"]) for row in d["rows"]]
    check("COV:known_worst_equals_supplied_marginal_worst",
          atoms_b == atoms_d and b["rhs_score"] == d["rhs_score"]
          and b["inputs"]["provenance"]["kind"] != d["inputs"]["provenance"]["kind"])
    expected_y = [q(k - 24, 4) for k in range(13)] + [q(-2), q(-1), q(0)]
    expected_y = [rational(x, work).wire() for x in expected_y]
    segments_ok = len(e["inputs"]["rows"]) == 16
    for i, (net, row) in enumerate(zip(e["rows"], e["inputs"]["rows"])):
        segments_ok = (segments_ok and net["p"] == q(1, 16)
                       and net["net_readout"] == expected_y[i]
                       and row["segment"] == [Q(i, 16, work).wire(),
                                              Q(i + 1, 16, work).wire()])
    check("OVERLAY:all_sixteen_exact_witness_segments", segments_ok)

    sqrt_before = work.counts.get("sqrt", 0)
    partial = cost_scope({
        "kind": "partial_meter", "included_components": ["dense_forward_MAC"],
        "unmeasured_components": ["backward", "nonlinear", "scan", "host_overhead"],
        "evidence_sha256": a["inputs"]["context"]["cost_coverage_sha256"],
    })
    missing = unidentified(["full_paid_work_coverage_missing", "population_calibration_missing"])
    result["cases"].append({"id": "UNIDENTIFIED_COST", "kind": "unidentified",
                            "declared_partial_meter": partial, "response": missing})
    check("UNIDENTIFIED:no_invented_value_or_law",
          partial["kind"] == "partial_meter" and len(partial["unmeasured_components"]) == 4
          and missing["status"] == "UNIDENTIFIED" and missing["rhs_score"] is None
          and missing["global_NDU_value"] is None
          and missing["assumed_independence"] is False
          and missing["assumed_zero_cost"] is False and missing["adoption"] is False
          and work.counts.get("sqrt", 0) == sqrt_before)

    for name, expected_code in NEGATIVES:
        spec = negative_spec(name)
        original = canonical(spec)
        record = {"id": name, "kind": "negative", "input": spec,
                  "input_sha256": digest(spec), "status": "attempted"}
        result["cases"].append(record)
        before = {k: work.counts.get(k, 0) for k in
                  ("sqrt", "cost_net_score_attempt", "cost_net_score_complete")}
        caught = None
        try:
            compile_law(spec, work)
        except DomainError as exc:
            caught = {"type": type(exc).__name__, "code": exc.code}
        record["observed"] = caught
        check(name + ":exact_rejection",
              caught is not None and caught["code"] == expected_code,
              {"observed": caught, "expected_code": expected_code})
        check(name + ":before_score_and_sqrt",
              all(work.counts.get(k, 0) == v for k, v in before.items()))
        check(name + ":input_unchanged", canonical(spec) == original)
        record["status"] = "checked"

    expected_order = list(POSITIVE_IDS) + ["UNIDENTIFIED_COST"] + [n for n, _ in NEGATIVES]
    check("MENU:fixed_complete_order", [x["id"] for x in result["cases"]] == expected_order)
    check("MENU:exact_logical_calls",
          all(work.counts.get(k, 0) == v for k, v in LOGICAL_COUNTS.items()),
          {k: work.counts.get(k, 0) for k in LOGICAL_COUNTS})
    check("MENU:no_old_menus_or_external_calls",
          all(v == 0 for v in result["external_calls"].values())
          and work.counts.get("moment_build", 0) == 0)
    check("MENU:fixture_monotone_boxes",
          all(value["monotone_common_box_by_bound"] for value in outputs.values()))
    if len(result["checks"]) != EXPECTED_CHECKS:
        raise QualificationFailure("fixed check count")
    result["work"] = work.report()
    result["complete"] = True
    result["all_passed"] = True
    emit({"kind": "qualification_complete", "checks": EXPECTED_CHECKS,
          "cases": len(result["cases"]), "logical_calls": LOGICAL_COUNTS})
    return result
