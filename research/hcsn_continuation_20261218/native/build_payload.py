"""Freeze a Q31 HIA mass-transport workload from the actual killed kernel.

The integer map has no literal real derivative. The adjoint panel approximates
the real, fixed-kernel state VJP by two nonnegative cotangent lanes.
"""

import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1] / "hcsn_moving_boundary_20261218"
sys.path.insert(0, str(RESEARCH))
from moving_boundary import killed_kernel, quadrature_grid

Q = 1 << 31
NAME = "renewal_mac_q31"


def core_program():
    def value(name, kind="u64"):
        return {"name": name, "type": kind}

    def operation(opcode, args, name, kind="u64", attrs=None):
        return {"op": opcode, "args": args, "out": [value(name, kind)], "attrs": attrs or {}}

    params = [value(name) for name in ("acc", "a", "b")]
    entry = {
        "id": "entry", "params": params,
        "ops": [
            operation("const", [], "unit", attrs={"value": Q}),
            operation("const", [], "acc_limit", attrs={"value": 2 * Q}),
            operation("compare.le", ["acc", "acc_limit"], "acc_ok", "bool"),
            operation("compare.le", ["a", "unit"], "a_ok", "bool"),
            operation("compare.le", ["b", "unit"], "b_ok", "bool"),
            operation("bool.and", ["acc_ok", "a_ok"], "first_ok", "bool"),
            operation("bool.and", ["first_ok", "b_ok"], "accepted", "bool"),
        ],
        "term": {"op": "branch", "cond": "accepted",
                 "then": {"target": "calculate", "args": ["acc", "a", "b"]},
                 "else": {"target": "reject", "args": []}},
    }
    calculate = {
        "id": "calculate", "params": [value(name) for name in ("sum_in", "left", "right")],
        "ops": [
            operation("const", [], "scale_bits", attrs={"value": 31}),
            operation("int.mul.checked", ["left", "right"], "product"),
            operation("int.shr.checked", ["product", "scale_bits"], "scaled"),
            operation("int.add.checked", ["sum_in", "scaled"], "answer"),
        ],
        "term": {"op": "ret", "values": ["answer"]},
    }
    reject = {"id": "reject", "params": [], "ops": [], "term": {"op": "trap", "code": "bounds"}}
    return {"schema": "hepta.hia.program.v1", "module": "hcsn_renewal_q31",
            "exports": [NAME], "functions": [{"name": NAME, "params": params,
            "returns": ["u64"], "effects": ["trap"], "entry": "entry",
            "blocks": [entry, calculate, reject]}]}


def exact_dot_panel(left, right, result):
    """Compare against the exact rational value of the saved FP64 factors."""
    left_exact = [Fraction(float(x)) for x in left]
    right_exact = [Fraction(float(x)) for x in right]
    left_q = [Fraction(int(np.floor(float(x) * Q)), Q) for x in left]
    right_q = [Fraction(int(np.floor(float(x) * Q)), Q) for x in right]
    exact = sum((a * b for a, b in zip(left_exact, right_exact)), Fraction())
    integer_value = Fraction(result, Q)
    input_bound = sum(((a - aq) * b + aq * (b - bq)
                       for a, b, aq, bq in zip(left_exact, right_exact, left_q, right_q)), Fraction())
    total_bound = input_bound + Fraction(len(left), Q)
    error = exact - integer_value
    if not 0 <= error <= total_bound:
        raise AssertionError("Q31 one-sided transport bound failed")
    return {"exact_binary_factor_shadow": float(exact), "quantized": float(integer_value),
            "absolute_error": float(error), "proved_component_bound": float(total_bound)}


def freeze_payload():
    n, cutoff, dt, sigma, rate, margin = 16, 3.0, 0.75, 0.6, -0.12, 0.38
    grid, weights = quadrature_grid(n, cutoff)
    mass = killed_kernel(margin, grid, rate, sigma, dt) * weights
    transition = killed_kernel(grid[:, None], grid[None, :], rate, sigma, dt) * weights[None, :]
    if not (np.all(mass >= 0) and np.all(mass <= 1) and np.all(transition >= 0) and np.all(transition <= 1)):
        raise ValueError("this frozen matrix is outside the nonnegative unit-factor ABI")
    mass_q = np.floor(mass * Q).astype(np.uint64)
    transition_q = np.floor(transition * Q).astype(np.uint64)
    cases, call_roles = [], []

    def mac(acc, a, b, role):
        if not (0 <= acc <= 2 * Q and 0 <= a <= Q and 0 <= b <= Q):
            raise ValueError("frozen execution left the stated accumulator domain")
        answer = int(acc) + int(a) * int(b) // Q
        cases.append({"function": NAME, "arguments": list(map(int, (acc, a, b))),
                      "expected": {"status": "returned", "values": [answer]}})
        call_roles.append(role)
        return answer

    forward_q, forward_panel = [], []
    for j in range(n):
        acc = 0
        for i in range(n):
            acc = mac(acc, mass_q[i], transition_q[i, j], {"kind": "forward", "target": j, "source": i})
        forward_q.append(acc)
        forward_panel.append(exact_dot_panel(mass, transition[:, j], acc))

    cotangent = np.zeros(n)
    cotangent[[0, 5, 10, 15]] = [0.75, -0.5, 0.25, -0.75]
    adjoint_q, adjoint_panel = [], []
    for i in range(n):
        outputs, bounds = [], []
        for sign in (1, -1):
            indices = np.flatnonzero(sign * cotangent > 0)
            factors = sign * cotangent[indices]
            acc = 0
            for j, factor in zip(indices, factors):
                acc = mac(acc, transition_q[i, j], int(np.floor(factor * Q)),
                          {"kind": "real_state_vjp_lane", "source": i, "target": int(j), "sign": sign})
            outputs.append(acc)
            bounds.append(exact_dot_panel(transition[i, indices], factors, acc))
        answer = outputs[0] - outputs[1]
        exact = sum((Fraction(float(transition[i, j])) * Fraction(float(cotangent[j])) for j in range(n)), Fraction())
        error = abs(exact - Fraction(answer, Q))
        bound = sum(item["proved_component_bound"] for item in bounds)
        if float(error) > bound:
            raise AssertionError("signed-lane VJP error budget failed")
        adjoint_q.append(answer)
        adjoint_panel.append({"exact_binary_factor_shadow": float(exact), "quantized": answer / Q,
                              "absolute_error": float(error), "proved_component_bound": bound,
                              "positive_lane": bounds[0], "negative_lane": bounds[1]})

    for args in [(0, 0, 0), (2 * Q, Q, Q), (Q, Q - 1, Q - 1), (0, 1, Q - 1)]:
        mac(*args, {"kind": "accepted_domain_edge"})
    for args in [(2 * Q + 1, 0, 0), (0, Q + 1, 0), (0, 0, Q + 1), ((1 << 64) - 1, 0, 0),
                 (0, (1 << 64) - 1, Q), (0, Q, (1 << 64) - 1)]:
        cases.append({"function": NAME, "arguments": list(args), "expected": {"status": "trapped"}})
        call_roles.append({"kind": "rejected_domain_edge"})
    if len(cases) > 512:
        raise AssertionError("installed workload case limit exceeded")

    source = RESEARCH / "moving_boundary.py"
    protocol = {"schema": "hcsn.native.renewal-mac.q31.v1", "source_ref": "665bc25d58735ef0386a850aac973df9d71dc903",
                "source_path": "research/hcsn_moving_boundary_20261218/moving_boundary.py",
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "fixed_profile": {"nodes": n, "cutoff": cutoff, "duration": dt, "sigma": sigma, "relative_drift": rate, "initial_margin": margin},
                "q_fractional_bits": 31, "factor_range": [0, Q], "accumulator_input_range": [0, 2 * Q],
                "matrix_operation": "next_mass = mass @ (killed_kernel * target_weights)",
                "adjoint_scope": "real fixed-matrix state VJP, signed cotangent split into two nonnegative lanes",
                "integer_literal_derivative_claimed": False, "kernel_preparation_native": False,
                "case_count": len(cases), "native_execution_observed": False,
                "source_protocol_frozen_before_native_execution": True}
    data = {"grid": grid.tolist(), "weights": weights.tolist(), "mass": mass.tolist(),
            "transition": transition.tolist(), "cotangent": cotangent.tolist(),
            "forward_q31": forward_q, "adjoint_q31": adjoint_q, "call_roles": call_roles}
    panel = {"schema": "hcsn.native.renewal-mac.reference.v1", "forward": forward_panel, "real_state_vjp": adjoint_panel,
             "forward_l1_error": sum(item["absolute_error"] for item in forward_panel),
             "forward_l1_bound": sum(item["proved_component_bound"] for item in forward_panel),
             "vjp_linf_error": max(item["absolute_error"] for item in adjoint_panel),
             "vjp_linf_bound": max(item["proved_component_bound"] for item in adjoint_panel),
             "incoming_mass": float(mass.sum()), "maximum_row_mass": float(np.max(transition.sum(axis=1))),
             "note": "Bounds compare to the exact binary64 factors; physical-kernel and quadrature errors remain separate."}
    outputs = {"renewal_mac_q31.hia.json": core_program(), "protocol.json": protocol,
               "workload.json": {"schema": "hepta.hia.agent.workload.v1", "cases": cases, "warmup_iterations": 1, "repetitions": 3},
               "reference_inputs.json": data, "reference_results.json": panel,
               "cost_policy.json": {"schema": "hepta.hia.agent.cost-policy.v1", "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None}, "external_costs_complete": False, "expected_invocations": str(len(cases))}}
    manifest = {}
    for name, data in outputs.items():
        text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        with (HERE / name).open("x", encoding="utf-8") as stream:
            stream.write(text)
        manifest[name] = {"sha256": hashlib.sha256(text.encode()).hexdigest(), "bytes": len(text.encode())}
    with (HERE / "frozen_inputs.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"cases": len(cases), "forward_l1_error": panel["forward_l1_error"], "vjp_linf_error": panel["vjp_linf_error"]}))


if __name__ == "__main__":
    freeze_payload()
