"""New 256-step G/Q24 paired arithmetic fixture; retain every direction of error."""

from fractions import Fraction as F
import json

from build import require, sha
from check_support import Q, S, reference_step


def paired_parameters():
    return (
        [0, Q // 4, Q // 2, 3 * Q // 4, Q - 1, 1 - Q],
        [Q, -Q // 2, Q // 2, Q, Q, Q],
        [0, Q // 2, -Q, 1, Q // 2, -1],
    )


def paired_input(step):
    return [((53 * step + 29 * j) * (step + 5)) % (2 * Q + 1) - Q for j in range(6)]


def paired_precision(q12, q24, output):
    a, b, state12 = paired_parameters()
    initial12 = list(state12)
    state24 = [Q * h for h in state12]
    reference = [F(h, Q) for h in state12]
    bounds12, bounds24 = [F(0)] * 6, [F(0)] * 6
    maximum12 = maximum24 = sum12 = sum24 = F(0)
    directions = {"q24_lower": 0, "equal": 0, "q24_higher": 0}
    trace_path = output / "PAIRED_PRECISION.jsonl"
    before = (q12.calls, q24.calls)
    with trace_path.open("x") as trace:
        for step in range(1, 257):
            inputs12 = paired_input(step)
            inputs24 = [Q * u for u in inputs12]
            real_inputs = [F(u, Q) for u in inputs12]
            state12 = q12.step(f"new_paired_q12/{step}", a, b, state12, inputs12)
            state24 = q24.step(f"new_paired_q24/{step}", a, b, state24, inputs24)
            reference12, bounds12, errors12 = reference_step(
                a, b, state12, inputs12, real_inputs, reference, bounds12, Q
            )
            reference24, bounds24, errors24 = reference_step(
                a, b, state24, inputs24, real_inputs, reference, bounds24, S
            )
            require(reference12 == reference24, "same exact normalized input/reference")
            reference = reference12
            differences = [y - x for x, y in zip(errors12, errors24, strict=True)]
            for difference in differences:
                label = (
                    "q24_lower"
                    if difference < 0
                    else "q24_higher"
                    if difference > 0
                    else "equal"
                )
                directions[label] += 1
            maximum12, maximum24 = max(maximum12, *errors12), max(maximum24, *errors24)
            sum12, sum24 = sum12 + sum(errors12), sum24 + sum(errors24)
            row = {
                "step": step,
                "input_q12": inputs12,
                "input_q24": inputs24,
                "actual_g_q12_state": state12,
                "actual_q24_state": state24,
                "reference": list(map(str, reference)),
                "g_q12_signed_errors": [
                    str(F(h, Q) - r) for h, r in zip(state12, reference, strict=True)
                ],
                "q24_signed_errors": [
                    str(F(h, S) - r) for h, r in zip(state24, reference, strict=True)
                ],
                "g_q12_absolute_errors": list(map(str, errors12)),
                "q24_absolute_errors": list(map(str, errors24)),
                "absolute_error_q24_minus_g_q12": list(map(str, differences)),
                "g_q12_bounds": list(map(str, bounds12)),
                "q24_bounds": list(map(str, bounds24)),
            }
            trace.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            trace.flush()
    require(
        (q12.calls - before[0], q24.calls - before[1]) == (256, 256), "new paired calls"
    )
    require(sum(directions.values()) == 1536, "complete paired coordinate count")
    return {
        "case": "new_256_step_paired_precision",
        "steps": 256,
        "width": 6,
        "a_q12": a,
        "b_q12": b,
        "initial_g_q12": initial12,
        "initial_q24": [Q * h for h in initial12],
        "comparison_coordinates": 1536,
        "direction_counts": directions,
        "g_q12_maximum_absolute_error": str(maximum12),
        "q24_maximum_absolute_error": str(maximum24),
        "g_q12_mean_absolute_error": str(sum12 / 1536),
        "q24_mean_absolute_error": str(sum24 / 1536),
        "mean_absolute_error_q24_minus_g_q12": str((sum24 - sum12) / 1536),
        "new_g_native_calls": 256,
        "new_q24_native_calls": 256,
        "trace": trace_path.name,
        "trace_sha256": sha(trace_path),
        "three_buffer_bytes_at_width6": {"g_q12": 76, "q24": 112},
        "execution_order": "G then Q24 within every step; not a timing benchmark",
        "acceptance": "each own signed oracle and error bound; no error-order requirement",
        "scope": "finite arithmetic fixture; no tasks, labels, deployment or old-G-suite rerun",
    }
