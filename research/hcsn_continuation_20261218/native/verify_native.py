"""Bind observed HIA calls to the frozen mass transition and real state VJP.

This is an evidence checker, not a second native execution. The emitted scalar
primitive ran under the immutable HIA workload recorded in native_receipts.json.
"""

import hashlib
import json
from fractions import Fraction
from pathlib import Path


HERE = Path(__file__).resolve().parent
Q = 1 << 31


def load(name):
    return json.loads((HERE / name).read_text())


def dot_error(left, right, native_integer):
    """Exact rational error relative to the stored binary64 kernel factors."""
    a = [Fraction(value) for value in left]
    b = [Fraction(value) for value in right]
    aq = [Fraction(int(value * Q), Q) for value in left]
    bq = [Fraction(int(value * Q), Q) for value in right]
    shadow = sum((x * y for x, y in zip(a, b)), Fraction())
    error = shadow - Fraction(native_integer, Q)
    input_error = sum(
        ((x - xq) * y + xq * (y - yq) for x, y, xq, yq in zip(a, b, aq, bq)),
        Fraction(),
    )
    bound = input_error + Fraction(len(a), Q)
    assert 0 <= error <= bound
    return shadow, error, bound


def verify():
    frozen = load("frozen_inputs.json")
    for name, expected in frozen.items():
        data = (HERE / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == expected["sha256"], name
        assert len(data) == expected["bytes"], name
    workload = load("workload.json")
    assert workload == load("workload.compact.json")
    receipts = load("native_receipts.json")
    artifact = receipts["emission"]["result"]["native_artifact"]
    compact = (HERE / "workload.compact.json").read_bytes()
    retained = receipts["workload_retention"]["result"]["artifact"]
    assert hashlib.sha256(compact).hexdigest() == retained["sha256"]
    assert receipts["evaluation"]["result"]["planned_workload_complete"]
    assert receipts["evaluation"]["result"]["termination_confirmed"]
    observations = load("native_observations.json")
    cases = workload["cases"]
    for role in ("baseline", "candidate"):
        observed = observations[role]
        normal = observed["normal"]
        report = normal["report"]
        assert normal["started"] and normal["termination_confirmed"]
        assert normal["returncode"] == 0
        assert report["artifact_sha256"] == artifact["sha256"]
        assert report["complete"] and report["completed_cases"] == 324
        assert report["planned_cases"] == 324
        assert len(report["observations"]) == 324
        for expected, actual in zip(cases[:324], report["observations"]):
            assert not actual["mismatch"]
            assert actual["status"] == expected["expected"]["status"]
            assert actual["values"] == expected["expected"]["values"]
        assert len(observed["traps"]) == 6
        for index, trap in enumerate(observed["traps"], start=324):
            assert trap["index"] == index
            assert cases[index]["expected"]["status"] == "trapped"
            assert trap["started"] and trap["termination_confirmed"]
            assert trap["status"] == "trapped" and trap["returncode"] == -6

    inputs = load("reference_inputs.json")
    values = [item["values"][0] for item in observations["candidate"]["normal"]["report"]["observations"]]
    mass, matrix, cotangent = inputs["mass"], inputs["transition"], inputs["cotangent"]
    n = len(mass)
    forward = [0] * n
    lanes = {(i, sign): 0 for i in range(n) for sign in (1, -1)}
    for index, role in enumerate(inputs["call_roles"][:320]):
        acc, a, b = cases[index]["arguments"]
        i, j = role["source"], role["target"]
        if role["kind"] == "forward":
            assert acc == forward[j]
            assert a == int(mass[i] * Q) and b == int(matrix[i][j] * Q)
            forward[j] = values[index]
        else:
            sign = role["sign"]
            assert acc == lanes[i, sign]
            assert a == int(matrix[i][j] * Q)
            assert b == int(sign * cotangent[j] * Q)
            lanes[i, sign] = values[index]
    adjoint = [lanes[i, 1] - lanes[i, -1] for i in range(n)]
    assert forward == inputs["forward_q31"]
    assert adjoint == inputs["adjoint_q31"]
    forward_panel = [dot_error(mass, [matrix[i][j] for i in range(n)], forward[j]) for j in range(n)]
    vjp_panel = []
    for i in range(n):
        error_bound = Fraction()
        for sign in (1, -1):
            indices = [j for j in range(n) if sign * cotangent[j] > 0]
            _, _, bound = dot_error(
                [matrix[i][j] for j in indices],
                [sign * cotangent[j] for j in indices],
                lanes[i, sign],
            )
            error_bound += bound
        shadow = sum((Fraction(matrix[i][j]) * Fraction(cotangent[j]) for j in range(n)), Fraction())
        error = abs(shadow - Fraction(adjoint[i], Q))
        assert error <= error_bound
        vjp_panel.append((shadow, error, error_bound))
    output = {
        "schema": "hcsn.native.renewal-mac.verified-result.v1",
        "native_artifact_sha256": artifact["sha256"],
        "source_core_sha256": receipts["candidate"]["result"]["candidate"]["sha256"],
        "native_execution_observed": True,
        "planned_cases": len(cases),
        "observed_return_cases": 324,
        "observed_trap_cases": 6,
        "forward_mac_calls": 256,
        "signed_real_state_vjp_mac_calls": 64,
        "all_frozen_cases_match": True,
        "native_state_chain_matches_frozen_inputs": True,
        "actual_forward_q31": forward,
        "actual_real_state_vjp_q31": adjoint,
        "forward_l1_error": float(sum((row[1] for row in forward_panel), Fraction())),
        "forward_l1_bound": float(sum((row[2] for row in forward_panel), Fraction())),
        "vjp_linf_error": float(max(row[1] for row in vjp_panel)),
        "vjp_linf_bound": float(max(row[2] for row in vjp_panel)),
        "scope": "A frozen 16-node positive mass transition and its fixed-matrix real state VJP, composed from separately observed scalar MAC calls.",
        "integer_literal_derivative_claimed": False,
        "native_kernel_preparation": False,
        "native_loop_or_batch_execution": False,
        "independent_machine_refinement_proved": False,
        "net_training_speedup_proved": False,
    }
    return output


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
