"""Two fixed synthetic feedback systems executed through the signed HIA image."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import platform
import time

from adapter import Q
from signed_adapter import SignedReadout


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def matvec(matrix, vector):
    return [sum((a * b for a, b in zip(row, vector)), F(0)) for row in matrix]


def exact_q24(value):
    scaled = value * Q
    if scaled.denominator != 1:
        raise ValueError("the fixed experiment requires exactly representable values")
    return scaled.numerator


def run_case(native, name, matrix, initial, steps, contraction_weights=None):
    weights = [[exact_q24(a) for a in row] + [0] for row in matrix]
    state = [exact_q24(x) for x in initial]
    ideal = list(initial)
    error_bound = [F(0), F(0)]
    epsilon = F(1, 2 * Q)
    absolute = [[abs(a) for a in row] for row in matrix]
    trace = []
    before_calls = native.calls
    started = time.perf_counter()
    for step in range(1, steps + 1):
        if any(abs(x) > Q for x in state):
            raise AssertionError("feedback input left the native profile domain")
        oracle = [round(F(sum(w * x for w, x in zip(row[:-1], state)), Q))
                  for row in weights]
        observed = native.scores(weights, [state])[0]
        if observed != oracle:
            raise AssertionError("native feedback differs from the exact integer oracle")
        ideal = matvec(matrix, ideal)
        error_bound = [b + epsilon for b in matvec(absolute, error_bound)]
        error = [abs(F(actual, Q) - target) for actual, target in zip(observed, ideal)]
        if any(e > b for e, b in zip(error, error_bound)):
            raise AssertionError("the propagated roundoff bound was exceeded")
        trace.append({"step": step, "input_q24": state,
                      "output_q24": observed, "ideal": list(map(str, ideal)),
                      "absolute_error": list(map(str, error)),
                      "error_bound": list(map(str, error_bound))})
        state = observed
    result = {
        "name": name, "matrix": [list(map(str, row)) for row in matrix],
        "initial": list(map(str, initial)), "steps": steps,
        "row_l1_norms": [str(sum(map(abs, row), F(0))) for row in matrix],
        "all_heads_satisfy_legacy_wire_sufficient_l1_bound":
            all(sum(map(abs, row), F(0)) <= 8 for row in matrix),
        "native_calls": native.calls - before_calls,
        "scalar_outputs": steps * len(matrix),
        "experiment_loop_seconds": time.perf_counter() - started,
        "all_inputs_within_profile_domain": True,
        "all_native_outputs_equal_exact_oracle": True,
        "all_roundoff_bounds_hold": True,
        "initial_infinity_norm": str(max(map(abs, initial))),
        "ideal_final_infinity_norm": str(max(map(abs, ideal))),
        "native_final_infinity_norm": str(max(map(abs, state)) / F(Q)),
        "ideal_amplification": str(max(map(abs, ideal)) / max(map(abs, initial))),
        "native_amplification": str(max(map(abs, state)) / F(Q) / max(map(abs, initial))),
        "trace": trace,
    }
    if contraction_weights is not None:
        ratios = [a / w for a, w in zip(matvec(absolute, contraction_weights), contraction_weights)]
        rho = max(ratios)
        if not 0 <= rho < 1:
            raise AssertionError("the fixed weighted contraction condition failed")
        uniform = [F(7, 4 * Q), F(13, 16 * Q)]
        if [b + epsilon for b in matvec(absolute, uniform)] != uniform:
            raise AssertionError("the proposed componentwise fixed bound is incorrect")
        if any(b > u for b, u in zip(error_bound, uniform)):
            raise AssertionError("finite-step error bound exceeds the uniform bound")
        result.update({"contraction_weights": list(map(str, contraction_weights)),
                       "weighted_contraction_factor": str(rho),
                       "uniform_componentwise_roundoff_bound": list(map(str, uniform))})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--build-receipt", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    receipt = json.loads(Path(args.build_receipt).read_text())
    if receipt["source_sha256"] != digest(root / "readout_signed.hepta"):
        raise ValueError("signed HIA source does not match the build receipt")
    native = SignedReadout(args.image, expected_sha256=receipt["image_sha256"])
    cases = [
        run_case(native, "local_self_contraction_with_coupled_amplification",
                 [[F(1, 2), F(3, 4)], [F(3, 4), F(1, 2)]],
                 [F(1, 4096), F(1, 4096)], 32),
        run_case(native, "weighted_contraction_despite_row_sum_above_one",
                 [[F(1, 4), F(1)], [F(1, 16), F(1, 4)]],
                 [F(1, 4), F(1, 16)], 32, [F(4), F(1)]),
    ]
    if F(cases[0]["native_amplification"]) <= 1:
        raise AssertionError("the amplifying trajectory did not amplify")
    result = {"experiment": "fixed_synthetic_coupled_feedback_v1", "q": Q,
              "compiler_commit": receipt["compiler_commit"],
              "source_sha256": receipt["source_sha256"],
              "image_sha256": native.image_sha256,
              "program_sha256": digest(__file__),
              "adapter_sha256": digest(root / "signed_adapter.py"),
              "python": platform.python_version(), "machine": platform.machine(),
              "real_data_used": False, "production_cell_owners_used": False,
              "native_calls": native.calls, "scalar_outputs": sum(c["scalar_outputs"] for c in cases),
              "cases": cases}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"native_calls": native.calls, "scalar_outputs": result["scalar_outputs"],
                      "cases": [{k: v for k, v in c.items() if k != "trace"} for c in cases]}, indent=2))


if __name__ == "__main__":
    main()
