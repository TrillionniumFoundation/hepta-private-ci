"""Post-seal reader: strict ratios, complete trace relations, and hand anchors."""

from fractions import Fraction
from math import gcd
import re

from .fixtures import EXPECTED_FAILURES

PATTERN = re.compile(r"(?:0|-[1-9a-f][0-9a-f]*|[1-9a-f][0-9a-f]*)\Z")


class Checks:
    def __init__(self):
        self.count = 0

    def require(self, condition, code):
        self.count += 1
        if self.count > 4096 or not condition:
            raise ValueError(code)


def rational(value, bits=8192):
    if type(value) is not dict or set(value) != {"n_hex", "d_hex"}:
        raise ValueError("RATIO_SCHEMA")
    for text in value.values():
        if type(text) is not str or len(text) > (bits + 3) // 4 + 1 or not PATTERN.fullmatch(text):
            raise ValueError("RATIO_HEX")
    n, d = int(value["n_hex"], 16), int(value["d_hex"], 16)
    if d <= 0 or max(abs(n).bit_length(), d.bit_length()) > bits or gcd(abs(n), d) != 1:
        raise ValueError("RATIO_CANONICAL")
    return Fraction(n, d)


def plain(value):
    tag = value["type"]
    if tag == "Fraction":
        rational({"n_hex": value["n_hex"], "d_hex": value["d_hex"]}, 1024)
        return {"n_hex": value["n_hex"], "d_hex": value["d_hex"]}
    if tag in ("GapInput", "CallerScope"):
        return {key: plain(item) for key, item in value["fields"].items()}
    if tag == "tuple":
        return [plain(item) for item in value["items"]]
    if tag == "str":
        return value["value"]
    if tag == "int":
        return int(value["value"])
    if tag == "bool":
        return value["value"]
    raise ValueError("INPUT_TAG")


def reference_input(captured):
    source = plain(captured)
    output = {}
    for key in ("epsilon", "value_lower", "model_value_upper"):
        f = rational(source[key], 512)
        output[key] = (f.numerator, f.denominator)
    for key in ("weights", "gradient_lower", "gradient_upper"):
        output[key] = [(f.numerator, f.denominator)
                       for f in (rational(item, 512) for item in source[key])]
    return output


def inspect_case(case_id, captured, work, outcome):
    c = Checks()
    expected_source = plain(captured)
    for key in ("public_attempts", "public_returns", "attempts", "completed",
                "checkpoint_attempts", "checkpoint_completed"):
        c.require(type(work[key]) is int and work[key] >= 0, "COUNTER_TYPE")
        c.require(work[key] == outcome[key], "COUNTER_CROSSLINK")
    c.require(type(outcome["returned"]) is bool, "OUTCOME_TYPE")
    c.require(outcome["exception"]["secondary"] == []
              and outcome["exception"]["secondary_unrecorded"] == 0, "CLEAN_OBSERVATION")
    c.require(work["public_attempts"] == 1, "PUBLIC_ATTEMPT")
    c.require(work["execution_permission"] == "DENY_ALL", "PERMISSION")
    c.require(all(work[key] is None for key in ("calibration_coverage", "physical_cost",
                                               "physical_model_feasibility")), "UNKNOWN")
    c.require(all(type(x) is int and x > 0 for x in work["by_kind"].values()), "KIND_COUNT_TYPE")
    c.require(len(work["trace"]) == work["completed"] == sum(work["by_kind"].values()), "TRACE_COUNT")
    counts = {}
    for kind, stage, operands, result in work["trace"]:
        c.require(type(stage) is str and type(operands) is list, "TRACE_SCHEMA")
        counts[kind] = counts.get(kind, 0) + 1
    c.require(counts == work["by_kind"], "KINDS")
    if case_id in EXPECTED_FAILURES:
        code, attempts, completed = EXPECTED_FAILURES[case_id]
        c.require(outcome["code"] == code and not outcome["returned"], "EXPECTED_FAILURE")
        c.require(work["status"] == "FAILED" and work["public_returns"] == 0, "FAILED_STATUS")
        c.require((work["attempts"], work["completed"]) == (attempts, completed), "FAILED_WORK")
        if case_id == "R11":
            c.require(work["pending"] == ["mul", "vertex/0/product/0"], "BUDGET_PENDING")
            c.require(work["trace"][-1][1] == "vertex/0/sign/0", "BUDGET_PREFIX")
        if case_id == "R12":
            c.require(work["primary"]["type"] == "FinalCheckpointError", "FINAL_PRIMARY")
            c.require(work["provisional_result"] is not None and work["pending"] is None, "FINAL_PARTIAL")
            c.require(work["checkpoint_attempts"] == 106 and work["checkpoint_completed"] == 105, "FINAL_CHECKPOINT")
        if case_id == "R13":
            c.require(work["expired"] and work["attempts"] == 0, "PREEXPIRED")
        return {"passed": True, "checks": c.count, "reference_required": False}
    k = len(expected_source["weights"])
    count = 4 * k * k + 7 * k + 22
    c.require(outcome["returned"] and outcome["code"] is None, "EXPECTED_RETURN")
    c.require(work["status"] == "RETURNED" and work["public_returns"] == 1, "RETURN_STATUS")
    c.require(work["attempts"] == work["completed"] == count, "SUCCESS_WORK")
    c.require(work["checkpoint_attempts"] == work["checkpoint_completed"] == 2 * count + 2, "CHECKPOINT_COUNT")
    c.require(work["pending"] is None and work["primary"] is None, "SUCCESS_CLEAN")
    c.require(work["input"] == expected_source, "INPUT_LINK")
    result = work["provisional_result"]
    c.require(result["source"] == expected_source, "RESULT_POINT")
    c.require(result["execution_permission"] == "DENY_ALL" and
              all(result[key] is None for key in ("calibration_coverage", "physical_cost",
                                                 "physical_model_feasibility")), "RESULT_SCOPE")
    w = [rational(x, 512) for x in expected_source["weights"]]
    low = [rational(x, 512) for x in expected_source["gradient_lower"]]
    high = [rational(x, 512) for x in expected_source["gradient_upper"]]
    epsilon = rational(expected_source["epsilon"], 512)
    c.require(rational(result["radius"]) == 1 - k * epsilon, "RADIUS")
    c.require(len(result["vertices"]) == k, "ALL_VERTICES")
    totals = []
    for j, row in enumerate(result["vertices"]):
        c.require(row["index"] == j and all(len(row[key]) == k for key in
                  ("vertex", "directions", "selected_gradient", "products", "cumulative")), "VERTEX_SHAPE")
        point = [rational(x) for x in row["vertex"]]
        c.require(sum(point, Fraction(0)) == 1, "VERTEX_SUM")
        total = Fraction(0)
        for i in range(k):
            direction, chosen = rational(row["directions"][i]), rational(row["selected_gradient"][i])
            product, cumulative = rational(row["products"][i]), rational(row["cumulative"][i])
            c.require(direction == point[i] - w[i], "DIRECTION")
            c.require(chosen in (low[i], high[i]), "ENDPOINT")
            c.require((chosen - low[i]) * direction >= 0 and
                      (chosen - high[i]) * direction >= 0, "ENDPOINT_MAXIMUM")
            c.require(product == chosen * direction, "PRODUCT")
            total += product
            c.require(cumulative == total, "PARTIAL_SUM")
        totals.append(total)
    support = rational(result["support_upper"])
    c.require(support == max(totals) and result["maximizing_vertex"] == totals.index(support), "MAXIMUM")
    anchors = {
        "P01": (Fraction(0), Fraction(1, 4)), "P02": (Fraction(0), Fraction(3, 4)),
        "P03": (Fraction(1), Fraction(3, 4)), "P04": (Fraction(3, 4), Fraction(1)),
        "P05": (Fraction(0), Fraction(1, 2)), "P06": (Fraction(0), Fraction(1, 4)),
    }
    if case_id in anchors:
        c.require((support, rational(result["gap_upper"])) == anchors[case_id], "HAND_ANCHOR")
    return {"passed": True, "checks": c.count, "reference_required": True}


def compare_reference(work, reference):
    c = Checks()
    result = work["provisional_result"]
    for key in ("support_upper", "uncapped_value_upper", "value_upper",
                "inner_error_upper", "gap_upper"):
        c.require(result[key] == reference[key], "REFERENCE_" + key)
    c.require(result["maximizing_vertex"] == reference["maximizing_vertex"], "REFERENCE_TIE")
    common = int(reference["common_denominator_hex"], 16)
    for j, row in enumerate(result["vertices"]):
        c.require(row["cumulative"][-1] == reference["vertex_sums"][j], "REFERENCE_VERTEX")
        for i, direction in enumerate(row["directions"]):
            c.require(rational(direction) == Fraction(int(reference["scaled_directions_hex"][j][i], 16), common), "REFERENCE_DIRECTION")
    k = len(result["vertices"])
    c.require(reference["steps"] == 25 + 10 * k + 2 * k * k * (1 + 2**k), "REFERENCE_WORK")
    return {"passed": True, "checks": c.count}
