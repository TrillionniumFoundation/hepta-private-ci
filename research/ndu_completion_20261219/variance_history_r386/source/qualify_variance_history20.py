"""Fixed20 SOURCE_ONLY qualification. Root must approve before execution."""
from dataclasses import asdict
from fractions import Fraction as F
from variance_history_cases import normal_cases, refusal_cases
from variance_history_kernel import analyze


def encode(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if type(value) in (tuple, list):
        return [encode(x) for x in value]
    if type(value) is dict:
        return {k: encode(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise ValueError("reference wire type")


def decode(pair):
    if type(pair) is not list or len(pair) != 2 or not all(type(x) is str for x in pair):
        raise ValueError("reference rational pair")
    value = F(int(pair[0]), int(pair[1]))
    if encode(value) != pair:
        raise ValueError("noncanonical reference rational pair")
    return value


class Audit:
    def __init__(self, report):
        self.report = report

    def check(self, condition, label):
        self.report["checks_attempted"] += 1
        if not condition:
            raise AssertionError(label)
        self.report["checks_passed"] += 1


def reference_sqrt(value, audit, rows):
    """Independent integer bisection, not candidate isqrt or interval helpers."""
    bits = 100
    scaled = value.numerator << (2 * bits)
    denominator = value.denominator
    lower = 0
    upper = 1 << (bits + (value.numerator.bit_length() + 1) // 2 + 1)
    row = {"input": encode(value), "bits": bits, "steps": [],
           "status": "STARTED"}
    rows.append(row)
    audit.report["reference_sqrt_calls"] += 1
    audit.check(lower * lower * denominator <= scaled
                < upper * upper * denominator, "reference initial bracket")
    while upper - lower > 1:
        mid = (lower + upper) // 2
        predicate = mid * mid * denominator <= scaled
        row["steps"].append({"lower": str(lower), "upper": str(upper),
                             "midpoint": str(mid), "below_or_equal": predicate})
        if predicate:
            lower = mid
        else:
            upper = mid
        audit.check(len(row["steps"]) <= 112, "reference fixed-menu bisection cap")
    audit.check(lower * lower * denominator <= scaled
                < (lower + 1) * (lower + 1) * denominator,
                "reference final square bracket")
    lo = F(lower, 1 << bits)
    hi = lo if lower * lower * denominator == scaled else F(lower + 1, 1 << bits)
    row.update({"lower": encode(lo), "upper": encode(hi), "status": "COMPLETE"})
    return lo, hi


def reference_backup(probabilities, payoffs, beta, delta, audit, record):
    audit.report["reference_moment_calls"] += 1
    row = {"p": encode(probabilities), "Y": encode(payoffs),
           "beta": encode(beta), "delta": encode(delta), "roots": [],
           "status": "STARTED"}
    record["reference"].append(row)
    audit.check(sum(probabilities, F(0)) == 1, "reference normalized law")
    mean = sum((p * y for p, y in zip(probabilities, payoffs)), F(0))
    variance = sum((p * (y - mean) ** 2 for p, y in zip(probabilities, payoffs)), F(0))
    if beta == 0 or variance == 0:
        lo = hi = mean / 2
    else:
        root_lo, root_hi = reference_sqrt(1 + variance / delta, audit, row["roots"])
        lo = (mean - beta * delta * (root_hi - 1)) / 2
        hi = (mean - beta * delta * (root_lo - 1)) / 2
    row.update({"mean": encode(mean), "central_variance": encode(variance),
                "value": {"lo": encode(lo), "hi": encode(hi)}, "status": "COMPLETE"})
    return lo, hi


def in_band(enclosure, pair):
    return decode(enclosure["lo"]) <= pair[0] <= pair[1] <= decode(enclosure["hi"])


def root_action_band(journal, action):
    rows = [row for row in journal["backups"] if row["history"] == "root"
            and row["action"] == action and row["phase"] == "BASELINE_CONTINUATION"]
    if len(rows) != 1:
        raise AssertionError("one retained root action band")
    return rows[0]["result"]


def check_roots(journal, audit):
    audit.check(journal["isqrt_started"] == journal["isqrt_returned"]
                == len(journal["roots"]), "candidate root counts")
    for row in journal["roots"]:
        value, bits = decode(row["radicand"]), row["bits"]
        k = int(row["integer_root"])
        scaled = value.numerator << (2 * bits)
        den = value.denominator
        audit.check(row["status"] == "COMPLETE", "completed candidate root")
        audit.check(int(row["integer_quotient"]) == scaled // den,
                    "root quotient independently checked")
        audit.check(k * k * den <= scaled < (k + 1) * (k + 1) * den,
                    "candidate integer squares independently checked")
        audit.check(int(row["scaled_numerator"]) == scaled
                    and int(row["scaled_lower_square"]) == k * k * den
                    and int(row["scaled_next_square"]) == (k + 1) * (k + 1) * den,
                    "retained square witnesses")
        lo, hi = decode(row["result"]["lo"]), decode(row["result"]["hi"])
        audit.check(lo == F(k, 1 << bits) and lo * lo <= value <= hi * hi,
                    "outward candidate root")
        audit.check(hi - lo in (F(0), F(1, 1 << bits)), "dyadic root width")


def normal_reference(case_id, problem, result, record, audit):
    q = lambda p, y: reference_backup(p, y, problem.profile.beta,
                                     problem.profile.delta, audit, record)
    half = (F(1, 2), F(1, 2))
    if case_id in ("P01", "P02", "P03", "P07", "P08", "P09"):
        pair = q(half, (F(-1, 4), F(-1, 2)))
        audit.check(in_band(result["candidate"]["root"], pair), "parent value reference")
        audit.check(result["baseline"]["root"] == {"lo": ["-1", "4"],
                                                    "hi": ["-1", "4"]},
                    "parent fixed baseline")
        actual_gain = (pair[0] + F(1, 4), pair[1] + F(1, 4))
        audit.check(decode(result["initial_gain_lower"]) <= actual_gain[0],
                    "nonlinear propagated lower independently bounded")
        if case_id in ("P01", "P07", "P08", "P09"):
            audit.check(F(15, 256) < actual_gain[0]
                        <= actual_gain[1] < F(1, 16),
                        "affine p-gamma and slope-only overclaims rejected")
        if case_id == "P02":
            audit.check(actual_gain[0] > 0 and result["nonlinear_gain_factor"] == ["0", "1"],
                        "boundary lower zero is conservative")
        if case_id == "P03":
            audit.check(actual_gain == (F(1, 16), F(1, 16)), "beta-zero exact limit")
        if case_id == "P07":
            setup = result["setup_assessment"]
            audit.check(decode(setup["net_gain_lower"]) == F(15, 512)
                        and setup["conditional_positive"], "common setup cancellation")
        if case_id == "P08":
            setup = result["setup_assessment"]
            audit.check(decode(setup["net_gain_lower"]) == F(-1, 512)
                        and decode(setup["net_gain_upper"]) < 0
                        and not setup["conditional_positive"]
                        and setup["proved_worse_with_declared_extra_fee"],
                        "new fee eliminates improvement")
    elif case_id == "P04":
        enclosure = root_action_band(record["journal"], "C")
        audit.check(enclosure == {"lo": ["-1", "2"], "hi": ["-1", "4"]},
                    "negative continuation uses upper discount for lower")
        for discount in (F(1, 2), F(1)):
            audit.check(in_band(enclosure, q((F(1),), (-discount,))), "discount endpoint")
    elif case_id == "P05":
        audit.check(result["nonlinear_gain_factor"] == ["29", "64"],
                    "joint uncertainty nonlinear factor")
        for p in (F(1, 4), F(3, 4)):
            for left_discount in (F(1, 2), F(1)):
                for right_discount in (F(1, 2), F(1)):
                    old = q((p, 1 - p), (-left_discount / 2, -right_discount / 2))
                    new = q((p, 1 - p), (-left_discount / 4, -right_discount / 2))
                    audit.check(in_band(result["baseline"]["root"], old)
                                and in_band(result["candidate"]["root"], new),
                                "joint uncertainty corner values")
                    audit.check(F(29, 2048) <= new[0] - old[1],
                                "p-gamma joint uncertainty propagated lower")
    elif case_id == "P06":
        enclosure = root_action_band(record["journal"], "C")
        row = next(x for x in record["journal"]["backups"] if x["history"] == "root"
                   and x["action"] == "C" and x["phase"] == "BASELINE_CONTINUATION")
        audit.check(row["payoffs"] == [
            {"lo": ["-1", "1"], "hi": ["-1", "1"]},
            {"lo": ["0", "1"], "hi": ["0", "1"]}],
            "same-event cost (1/4,0) stays inside the joint law")
        for p in (F(1, 4), F(1, 2), F(3, 4)):
            audit.check(in_band(enclosure, q((p, 1 - p), (F(-1), F(0)))),
                        "probability sample")
        audit.check(decode(enclosure["lo"]) < F(-3, 10) < decode(enclosure["hi"])
                    and result["selected_policy"]["root"] == "F",
                    "overlap is not false improvement")
    elif case_id == "P10":
        audit.check(in_band(result["candidate"]["root"], q((F(1),), (F(-1),))),
                    "WAIT exact backup")
        audit.check(result["baseline"]["root"] == {"lo": ["-1", "1"], "hi": ["-1", "1"]},
                    "STOP is direct and separate")
def run_fixed(report):
    if type(report) is not dict or report:
        raise ValueError("fresh qualification report required")
    report.update({"schema": "hepta.variance-history.fixed20.v1",
                   "status": "STARTED", "first_error": None,
                   "candidate_entered": 0, "candidate_returned": 0,
                   "expected_refusals": 0, "checks_attempted": 0, "checks_passed": 0,
                   "reference_moment_calls": 0, "reference_sqrt_calls": 0,
                   "records": [], "new_model_calls": 0, "provider_calls": 0,
                   "existing_H_evaluator_calls": 0,
                   "actual_generator_admitted": False})
    audit = Audit(report)
    try:
        for case_id, problem, expected_gain, expected_policy in normal_cases():
            record = {"id": case_id, "expected": "RETURN", "input": encode(asdict(problem)),
                      "journal": {}, "reference": [], "candidate_attempted": False,
                      "candidate_returned": False, "status": "STARTED"}
            report["records"].append(record)
            record["candidate_attempted"] = True
            report["candidate_entered"] += 1
            result = analyze(problem, record["journal"])
            record["candidate_returned"] = True
            report["candidate_returned"] += 1
            record["result"] = result
            audit.check(record["journal"]["calls_returned"] == 1
                        and record["journal"]["status"] == "COMPLETE", "candidate returned")
            audit.check(result["initial_gain_lower"] == encode(expected_gain),
                        case_id + " predeclared propagation lower")
            audit.check(result["selected_policy"]["root"] == expected_policy,
                        case_id + " predeclared root policy")
            audit.check(not result["actual_generator_admitted"]
                        and not result["global_optimum_claimed"]
                        and not result["actual_R381_nonlinear_H_supported"],
                        "scope remains the declared affine-H subclass")
            check_roots(record["journal"], audit)
            normal_reference(case_id, problem, result, record, audit)
            record["status"] = "COMPLETE"
        for case_id, problem, message in refusal_cases():
            record = {"id": case_id, "expected": "ValueError",
                      "expected_message": message, "input": encode(asdict(problem)),
                      "journal": {}, "candidate_attempted": False,
                      "candidate_returned": False, "status": "STARTED"}
            report["records"].append(record)
            report["candidate_entered"] += 1
            record["candidate_attempted"] = True
            try:
                analyze(problem, record["journal"])
            except ValueError as error:
                record["error"] = {"class": type(error).__name__, "message": str(error)}
                audit.check(str(error) == message, "exact refusal " + case_id)
            else:
                record["candidate_returned"] = True
                report["candidate_returned"] += 1
                raise AssertionError("expected refusal " + case_id)
            journal = record["journal"]
            audit.check(journal["calls_entered"] == 1 and journal["calls_returned"] == 0
                        and journal["status"] == "FAILED", "refusal call prefix")
            audit.check(journal["isqrt_started"] == 0 and journal["backups"] == [],
                        "admission failure precedes numerical work")
            audit.check(journal["first_error"] == record["error"], "retained primary error")
            if case_id == "R05":
                row = journal["admission_rows"][0]
                audit.check(row["status"] == "STARTED" and len(row["outcomes"]) == 2
                            and all(x["status"] == "COMPLETE" for x in row["outcomes"]),
                            "mass rejection preserves both event prefixes")
            elif case_id == "R06":
                item = journal["admission_rows"][0]["outcomes"][0]
                audit.check(item["status"] == "STARTED"
                            and item["whole_domain_payoff"] ==
                            {"lo": ["-3", "4"], "hi": ["-1", "2"]},
                            "outside-box computed payoff retained")
            elif case_id == "R07":
                audit.check(journal["admission_rows"][0]["coarse_image"] ==
                            {"lo": ["-1", "4"], "hi": ["-1", "8"]},
                            "rejected image retained")
            elif case_id == "R09":
                audit.check(journal["current_history"] == "L"
                            and len(journal["admission_rows"]) == 3
                            and all(x["status"] == "COMPLETE"
                                    for x in journal["admission_rows"]),
                            "late baseline refusal preserves completed prefix")
            report["expected_refusals"] += 1
            record["status"] = "EXPECTED_REFUSAL"
        successes = [r for r in report["records"] if r["expected"] == "RETURN"]
        roots = sum(r["journal"]["isqrt_started"] for r in successes)
        backups = sum(len(r["journal"]["backups"]) for r in successes)
        gain_rows = sum(len(r["journal"]["gain_rows"]) for r in successes)
        audit.check(report["candidate_entered"] == 20
                    and report["candidate_returned"] == 10
                    and report["expected_refusals"] == 10, "fixed call menu")
        audit.check(roots == 8 and backups == 58 and gain_rows == 28,
                    "predeclared finite candidate work")
        audit.check(report["reference_moment_calls"] == 28
                    and report["reference_sqrt_calls"] == 18,
                    "independent reference call menu")
        report.update({"status": "COMPLETE", "candidate_isqrt_calls": roots,
                       "candidate_backup_records": backups, "candidate_gain_rows": gain_rows,
                       "synthetic_only": True})
        return report
    except BaseException as error:
        report["first_error"] = {"class": type(error).__name__, "message": str(error)}
        report["status"] = "FAILED"
        raise
