"""Post-failure, independent high-precision diagnosis of every v1 two-state case.

No Torch imports, model forward, fitting, or change to the qualification.
Uses the closed two-state transition, not SciPy expm or expm_frechet.
Precision agreement is a diagnostic, not an outward-rounded proof.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp

EXPECTED_RESULT = "a0df3ee01f2817cc5908c4b0b4def5f8338d2d02d711fc91918726886ef45b27"
PRECISIONS = (96, 128)


def exact_float(value):
    q = Fraction(float(value))
    return mp.mpf(q.numerator) / q.denominator


def encoded(value):
    return mp.nstr(value, mp.mp.dps)


def l1(left, right):
    return sum(abs(a-b) for a, b in zip(left, right))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path,
                        default=Path(__file__).with_name("TORCH_FIXED_FLOW_RESULTS.v1.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    source = args.input.read_bytes()
    if hashlib.sha256(source).hexdigest() != EXPECTED_RESULT:
        raise ValueError("frozen v1 result identity mismatch")
    raw = json.loads(source)
    cases = [c for c in raw["cases"] if c["dimension"] == 2]
    counts = {"high_precision_product_evaluations": 0, "mp_diff_calls": 0,
              "torch_calls": 0, "scipy_calls": 0, "fitting_calls": 0}
    output = []
    for case in cases:
        precision_records = []
        for precision in PRECISIONS:
            with mp.workdps(precision):
                inp = case["input"]
                p0 = list(map(exact_float, inp["p0"]))
                dp = list(map(exact_float, inp["s0"]))
                left = [exact_float(inp["q0"][0][1]), exact_float(inp["q0"][1][0])]
                right = [exact_float(inp["q1"][0][1]), exact_float(inp["q1"][1][0])]
                dleft = [exact_float(inp["r0"][0][1]), exact_float(inp["r0"][1][0])]
                dright = [exact_float(inp["r1"][0][1]), exact_float(inp["r1"][1][0])]
                zero = [mp.mpf(0), mp.mpf(0)]
                modes = {"combined": (dp, dleft, dright),
                         "left_only": (zero, dleft, zero),
                         "right_only": (zero, zero, dright),
                         "prior_only": (dp, zero, zero)}
                steps = case["steps"]
                h = exact_float(raw["protocol"]["duration"]) / steps

                def product(theta, direction):
                    counts["high_precision_product_evaluations"] += 1
                    ds, dl, dr = direction
                    state = [a + theta*b for a, b in zip(p0, ds)]
                    for k in range(steps):
                        w = mp.mpf(2*k+1) / (2*steps)
                        a, b = [(1-w)*(x+theta*dx)+w*(y+theta*dy)
                                for x, y, dx, dy in zip(left, right, dl, dr)]
                        rate = a+b
                        phi = h if rate == 0 else -mp.expm1(-h*rate)/rate
                        transfer = state[0]*a-state[1]*b
                        state = [state[0]-phi*transfer, state[1]+phi*transfer]
                    return state

                def loss(state):
                    return (-mp.log(state[-1])+sum(x*x for x in state)/8
                            +(state[0]+2*state[1])/32)

                state = product(mp.mpf(0), modes["combined"])
                row = {"precision_decimal_digits": precision,
                       "state": list(map(encoded, state)),
                       "Torch_state_l1_error": encoded(l1(
                           list(map(exact_float, case["state"])), state)),
                       "SciPy_state_l1_error": encoded(l1(
                           list(map(exact_float, case["frozen_midpoint_state"])), state)),
                       "Torch_loss_value_error": encoded(abs(
                           exact_float(case["composite_loss"])-loss(state))),
                       "directions": {}}
                for name, direction in modes.items():
                    tangent = []
                    for j in range(2):
                        counts["mp_diff_calls"] += 1
                        tangent.append(mp.diff(lambda theta: product(theta, direction)[j],
                                               mp.mpf(0)))
                    counts["mp_diff_calls"] += 1
                    derivative = mp.diff(lambda theta: loss(product(theta, direction)),
                                         mp.mpf(0))
                    saved = case["directions"][name]
                    row["directions"][name] = {
                        "tangent": list(map(encoded, tangent)),
                        "loss_derivative": encoded(derivative),
                        "Torch_tangent_l1_error": encoded(l1(
                            list(map(exact_float, saved["BP_tangent"])), tangent)),
                        "SciPy_Frechet_tangent_l1_error": encoded(l1(
                            list(map(exact_float, saved["Frechet_tangent"])), tangent)),
                        "Torch_loss_derivative_error": encoded(abs(
                            exact_float(saved["BP_loss_derivative"])-derivative)),
                        "SciPy_Frechet_loss_derivative_error": encoded(abs(
                            exact_float(saved["Frechet_loss_derivative"])-derivative))}
                precision_records.append(row)
        with mp.workdps(128):
            low, high = precision_records
            discrepancies = [abs(mp.mpf(a)-mp.mpf(b))
                             for a, b in zip(low["state"], high["state"])]
            for name in modes:
                a, b = low["directions"][name], high["directions"][name]
                discrepancies.extend(abs(mp.mpf(x)-mp.mpf(y))
                                     for x, y in zip(a["tangent"], b["tangent"]))
                discrepancies.append(abs(mp.mpf(a["loss_derivative"])
                                         -mp.mpf(b["loss_derivative"])))
            agreement = encoded(max(discrepancies))
        output.append({"case": case["name"], "steps": steps,
                       "precision_records": precision_records,
                       "max_96_vs_128_precision_difference": agreement})
    result = {
        "schema": "hepta.hcsn.torch-two-state-postfailure-diagnostic.v1",
        "source_result_sha256": EXPECTED_RESULT,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "selection": "All and only dimension-2 cases in the unchanged v1 result",
        "case_count": len(cases), "precisions": list(PRECISIONS),
        "method": "Exact binary64 input lift, two-state expm1 transition, mpmath differentiation",
        "mpmath_version": mp.__version__, "counts": counts, "cases": output,
        "wall_seconds_before_result_write": time.perf_counter()-started,
        "scope": "Post-failure diagnosis; no rerun of qualification and no relaxed gate. "
                 "High precision agreement is not a rigorous floating-point enclosure."}
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"case_count": len(cases), "counts": counts,
                      "output_bytes": args.output.stat().st_size}))


if __name__ == "__main__":
    main()
