"""Independent saved scalar-arithmetic review; no financial or ODE imports."""
import argparse
import hashlib
import itertools
import json
import math
import sys
import time
import traceback
import uuid
from fractions import Fraction as F
from pathlib import Path

CORE_SHA = "2e6a16d3f010b821b8bdeb5af568edcdc0bf2d7af7ce64d519b67daac24201f6"
CONSUMER_SHA = "8f67a412aa5fcd77b67670a47b891abd6671cdcaf86ca64b2ac7bb16ccf74192"
QUALIFIER_SHA = "37d3af23a5e66c9b4200f8ca7cf0d2f317d0dd62b0428044443cd3a1acebe478"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
RESULTS_SHA = "199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492"
REQUEST_ID = "hcsn-financial-shooting-reset-20261230-v1"
EXPECTED_DELTA = F("233722393278571782707581640931536012069243139376636674638254080536399915895399350799747223774992974401496438307997760244437961107006639237942707521217685045358547359005213189596055421779489247892754161661997447207433836693351608848795151399884724704801282538506530727133183/1189613526782217997525951827875978810668449497061811265687400909508398478356979072053693743999173489795744776517148063650043776082377062448671712421913319692002721265324737364967205143786091489791908533802824301377127667586487837702072995127291105052059255811779691297641717915243773952")


def ratio(value):
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("Nonfinite saved value")
        return F.from_float(value)
    if type(value) in (str, int):
        return F(value)
    raise ValueError("Unsupported saved numeric type")


def pair(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("Two saved endpoints required")
    lo, hi = map(ratio, value)
    assert lo <= hi
    return lo, hi


def assert_equal(actual, expected):
    assert ratio(actual) == expected


def scalar_formulas(A, DA, B, DB, r):
    den = 1-r*B
    assert den >= F(11, 61)
    return {"value": A/den, "x0": DA/den,
            "a": r*A*DB/den**2, "h": -r*A*B/den**2}


def verify(summary, calls):
    groups = []
    def ok(name):
        groups.append({"name": name, "passed": True})
    assert summary["request_id"] == REQUEST_ID and summary["accepted"] is True
    assert summary["status"] == "accepted"
    assert summary["source_sha256"] == {"core.py": CORE_SHA,
                "financial_consumer.py": CONSUMER_SHA, "qualify.py": QUALIFIER_SHA}
    assert summary["input_identity"]["field"]["sha256"] == FIELD_SHA
    assert summary["input_identity"]["financial_results"]["sha256"] == RESULTS_SHA
    assert len(summary["checks"]) == 10 and all(c["passed"] for c in summary["checks"])
    assert summary["scientific_financial_calls"] == summary["reference_calls"] == 0
    ok("frozen_source_and_saved_execution_identity")
    queries = summary["queries"]
    assert len(queries) == 2
    assert [ratio(q["x"]) for q in queries] == [F(1, 2), F(17, 20)]
    delta = ratio(summary["field"]["field_error"])
    assert delta == EXPECTED_DELTA and 0 < delta < F(2, 10**13)
    boxes = []
    for row in queries:
        value, derivative = ratio(row["value"]), ratio(row["derivative"])
        en, dn = ratio(row["numeric_value_error"]), ratio(row["numeric_derivative_error"])
        assert 0 <= en <= F(1, 10**13) and 0 <= dn <= F(1, 10**13)
        assert en >= abs(value-ratio(row["real_value"]))
        assert dn >= abs(derivative-ratio(row["real_derivative"]))
        ev, ed = en+F(3, 10)*delta, dn+F(53, 100)*delta
        assert_equal(row["ideal_value_error"], ev)
        assert_equal(row["ideal_derivative_error"], ed)
        assert 0 <= value <= 1
        box = (max(F(0), value-ev), min(F(1), value+ev))
        dbox = (max(F(-3), derivative-ed), min(F(0), derivative+ed))
        assert box[0] <= box[1] and dbox[0] <= dbox[1]
        boxes.append((box, dbox))
    ok("two_core_saved_error_identities")
    reset = summary["reset"]
    assert reset["accepted"] is True
    discount = reset["discount"]
    term = total = F(1)
    for j in range(1, 33):
        term *= F(1, 5*j)
        total += term
    upper = total+term/F(5*33)/(1-F(1, 5*34))
    R = (1/upper, 1/total)
    assert pair(discount["exp_positive_interval"]) == (total, upper)
    assert pair(discount["discount_interval"]) == R
    r = ratio(discount["binary64_discount"])
    assert 0 < R[0] <= R[1] <= F(50, 61) and 0 <= r <= F(50, 61)
    er = max(abs(r-R[0]), abs(r-R[1]))
    assert_equal(discount["actual_discount_error_upper"], er)
    assert er <= F(1, 10**15)
    assert discount["positive_taylor_terms"] == 33 and discount["binary64_exp_calls"] == 1
    assert discount["binary64_discount"].hex() == discount["binary64_discount_hex"]
    ok("independent_positive_Taylor_discount_without_exp_call")
    finite = {"A": boxes[0][0], "DA": boxes[0][1],
              "B": boxes[1][0], "DB": boxes[1][1]}
    tau = F(1, 140**5)
    half = {}
    for name, box in finite.items():
        half[name] = ((box[0]-3*tau, box[1]+3*tau) if name.startswith("D")
                      else (box[0], min(F(1), box[1]+tau)))
    inputs = reset["input_enclosures"]
    for key, expected in finite.items():
        assert pair(inputs["finite"][key]) == expected
        assert pair(inputs["half_line"][key]) == half[key]
    assert_equal(inputs["value_tail_upper"], tau)
    assert_equal(inputs["state_derivative_tail_upper"], 3*tau)
    ok("finite_and_distinct_half_line_tail_inputs")
    stored_inputs = (ratio(queries[0]["value"]), ratio(queries[0]["derivative"]),
                     ratio(queries[1]["value"]), ratio(queries[1]["derivative"]), r)
    exact = scalar_formulas(*stored_inputs)
    binary = reset["binary64"]
    arith = {}
    for name, value in exact.items():
        assert_equal(binary["exact_formula_at_same_stored_inputs"][name], value)
        arith[name] = abs(ratio(binary["actual"][name])-value)
        assert_equal(binary["arithmetic_error"][name], arith[name])
        assert arith[name] <= F(1, 10**12)
        assert binary["actual"][name].hex() == binary["operation_hex"][name]
    ok("four_actual_output_arithmetic_errors")
    vertices = 0
    for region, local in (("finite_domain", finite), ("half_line", half)):
        record = reset[region]
        # Each formula is monotone in each coordinate for a fixed sign of DA/DB;
        # its extrema on this probability box occur at vertices.
        samples = {name: [] for name in exact}
        for values in itertools.product(local["A"], local["DA"], local["B"], local["DB"], R):
            vertices += 1
            forms = scalar_formulas(*values)
            for name, value in forms.items():
                samples[name].append(value)
        for name in exact:
            enclosure = pair(record["true_enclosure"][name])
            assert enclosure[0] <= min(samples[name]) <= max(samples[name]) <= enclosure[1]
            propagated = max(abs(exact[name]-enclosure[0]), abs(exact[name]-enclosure[1]))
            row = record["errors"][name]
            assert_equal(row["propagated_input_error_upper"], propagated)
            assert_equal(row["actual_arithmetic_error"], arith[name])
            assert_equal(row["total_error_upper"], propagated+arith[name])
            direct = max(abs(ratio(binary["actual"][name])-endpoint) for endpoint in enclosure)
            assert_equal(row["direct_center_error_upper"], direct)
            assert direct <= propagated+arith[name]
            gate = F(1, 10**9) if name == "value" else F(1, 10**8)
            assert propagated+arith[name] <= gate
        assert pair(record["true_enclosure"]["denominator"])[0] >= F(11, 61)
    assert vertices == 64
    ok("sixty_four_rational_vertices_and_eight_total_error_gates")
    controls = summary["controls"]
    assert len(controls) == 22
    assert len({c["name"] for c in controls}) == 22
    for row in controls:
        assert row["synthetic"] and row["not_a_core_query"] and row["passed"]
        assert row["before"] == row["after"] and row["no_extra_science"]
    raw = [c for c in controls if c["name"].startswith("raw_probability_outside_")]
    assert len(raw) == 2
    for row in raw:
        returned = row["returned"]
        assert returned["accepted"] is False and returned["discount_exp_calls"] == 0
        assert "binary64" not in returned
    assert summary["custom_real_conversion_calls"] == 0
    ok("saved_rejection_controls_and_zero_extra_science")
    expected_events = {"field_lift_started": 1, "field_lift_completed": 1,
                       "solve_started": 1, "solve_completed": 1,
                       "query_started": 2, "query_completed": 2,
                       "main_reset_started": 1, "main_reset_completed": 1,
                       "exp_started": 1, "exp_completed": 1,
                       "control_started": 22, "control_completed": 22}
    assert {kind: sum(r["kind"] == kind for r in calls) for kind in expected_events} == expected_events
    assert not any(r["kind"].endswith("failed") for r in calls)
    assert summary["field_lift_attempts"] == 5 and summary["field_lifts_completed"] == 1
    assert summary["solve_attempts"] == summary["solves_completed"] == 1
    assert summary["query_attempts"] == summary["queries_completed"] == 2
    assert summary["main_reset_attempts"] == summary["main_resets_completed"] == 1
    assert summary["synthetic_reset_rejection_attempts"] == 15
    assert summary["exp_attempts"] == summary["exp_completed"] == 1
    n = summary["field"]["substeps"]
    assert summary["counts"] == summary["expected_counts"] == {
        "steps": n, "field_transform_terms": 231*n, "rounded_s_coefficients": 48*n,
        "integrated_r_coefficients": 49*n, "recurrence_convolution_terms": 798*n,
        "residual_convolution_terms": 1029*n, "queries": 2}
    ok("call_graph_and_full_operation_counts")
    return groups, vertices


def main():
    if not __debug__ or (sys.float_info.radix, sys.float_info.mant_dig) != (2, 53):
        raise RuntimeError("Unoptimized binary64 Python required for arithmetic review")
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--calls", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Review output must be new")
    start = time.perf_counter()
    receipt = {"schema": "hepta.hcsn.financial-shooting.saved-arithmetic-review.v1",
               "execution_id": str(uuid.uuid4()), "accepted": False, "checks": [],
               "new_financial_calls": 0, "new_ODE_solves": 0, "new_queries": 0,
               "new_exp_calls": 0, "new_references": 0,
               "scope": "Saved scalar containment/error arithmetic and logs only; no new ODE residual validation"}
    try:
        if any(p.is_symlink() or not p.is_file() or p.stat().st_size > 8*1024**2 for p in (args.summary, args.calls)):
            raise ValueError("Saved-data file admission failed")
        data, logs = args.summary.read_bytes(), args.calls.read_bytes()
        if len(data) > 8*1024**2 or len(logs) > 8*1024**2:
            raise ValueError("Saved-data review size limit")
        summary = json.loads(data)
        calls = [json.loads(line) for line in logs.splitlines()]
        receipt["inputs"] = {"summary_sha256": hashlib.sha256(data).hexdigest(),
                            "calls_sha256": hashlib.sha256(logs).hexdigest(),
                            "science_execution_id": summary["execution_id"],
                            "source_commit": summary["source_commit"]}
        receipt["checks"], receipt["rational_formula_vertices"] = verify(summary, calls)
        receipt["accepted"] = True
    except BaseException as error:
        receipt["failure"] = {"type": type(error).__name__, "message": str(error),
                              "traceback": traceback.format_exc()}
    receipt["seconds"] = time.perf_counter()-start
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(json.dumps(receipt, allow_nan=False))
    return 0 if receipt["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
