"""Freeze one integer restoring-force primitive and an independent real oracle.

This does not compile or execute native code. The official HIA tools perform
those later steps against the generated immutable workload. No HIA adoption
or repository-wide compiler change is part of this experiment.
"""

import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCALE = 1 << 24
REAL = {"low": -1.0, "core_low": -0.12, "core_high": 0.2,
        "high": 0.3, "strength": 4.0}
FIXED = {name: round(value * SCALE) for name, value in REAL.items()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()


def integer_oracle(x):
    """Bounded i64 operation order, using unbounded Python integers as oracle."""
    if not -(1 << 63) <= x < (1 << 63):
        raise ValueError("i64 input required")
    clamped = min(FIXED["high"], max(FIXED["low"], x))
    left = max(0, FIXED["core_low"] - clamped)
    right = max(0, clamped - FIXED["core_high"])

    def ramp(delta, width):
        t = delta * SCALE // width
        square = t * t // SCALE
        cube = square * t // SCALE
        return min(SCALE, max(0, 3 * square - 2 * cube))

    l = ramp(left, FIXED["core_low"] - FIXED["low"])
    r = ramp(right, FIXED["high"] - FIXED["core_high"])
    return 4 * (l - r)


def core_program():
    operations = []

    def op(name, instruction, arguments=(), value_type="i64", **attributes):
        operations.append({"op": instruction, "args": list(arguments),
                           "out": [{"name": name, "type": value_type}],
                           "attrs": attributes})
        return name

    constants = {"zero": 0, "scale": SCALE, "two": 2, "three": 3, "four": 4,
                 "low": FIXED["low"], "high": FIXED["high"],
                 "core_low": FIXED["core_low"], "core_high": FIXED["core_high"],
                 "left_width": FIXED["core_low"] - FIXED["low"],
                 "right_width": FIXED["high"] - FIXED["core_high"]}
    for name, value in constants.items():
        op(name, "const", value=value)
    op("below", "compare.lt", ("x", "low"), "bool")
    op("lower_clamped", "select", ("below", "low", "x"))
    op("above", "compare.gt", ("lower_clamped", "high"), "bool")
    op("bounded", "select", ("above", "high", "lower_clamped"))
    for side, arguments in (("left", ("core_low", "bounded")),
                            ("right", ("bounded", "core_high"))):
        op(side + "_signed", "int.sub.checked", arguments)
        op(side + "_negative", "compare.lt", (side + "_signed", "zero"), "bool")
        op(side + "_delta", "select", (side + "_negative", "zero", side + "_signed"))
        op(side + "_numerator", "int.mul.checked", (side + "_delta", "scale"))
        op(side + "_t", "int.div.checked", (side + "_numerator", side + "_width"))
        op(side + "_square_wide", "int.mul.checked", (side + "_t", side + "_t"))
        op(side + "_square", "int.div.checked", (side + "_square_wide", "scale"))
        op(side + "_cube_wide", "int.mul.checked", (side + "_square", side + "_t"))
        op(side + "_cube", "int.div.checked", (side + "_cube_wide", "scale"))
        op(side + "_three_square", "int.mul.checked", ("three", side + "_square"))
        op(side + "_two_cube", "int.mul.checked", ("two", side + "_cube"))
        op(side + "_polynomial", "int.sub.checked", (side + "_three_square", side + "_two_cube"))
        op(side + "_under", "compare.lt", (side + "_polynomial", "zero"), "bool")
        op(side + "_nonnegative", "select", (side + "_under", "zero", side + "_polynomial"))
        op(side + "_over", "compare.gt", (side + "_nonnegative", "scale"), "bool")
        op(side + "_ramp", "select", (side + "_over", "scale", side + "_nonnegative"))
    op("difference", "int.sub.checked", ("left_ramp", "right_ramp"))
    op("force", "int.mul.checked", ("four", "difference"))
    params = [{"name": "x", "type": "i64"}]
    return {"schema": "hepta.hia.program.v8", "module": "hcsn_restoring_q24_v1",
            "exports": ["restoring_q24"],
            "functions": [{"name": "restoring_q24", "params": params,
                           "returns": ["i64"], "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params,
                                       "ops": operations,
                                       "term": {"op": "ret", "values": ["force"]}}]}]}


def main():
    spec = importlib.util.spec_from_file_location("hcsn_restoring_exact", ROOT / "confinement.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    margins = list(np.linspace(-1.2, 0.5, 257))
    for edge in (-1.0, -0.12, 0.0, 0.2, 0.3):
        margins.extend(edge + offset / SCALE for offset in (-1.0, -0.25, 0.0, 0.25, 1.0))
    margins.extend(np.linspace(-0.12, 0.2, 17))
    margins.extend((-0.56, 0.25))
    margins = sorted(set(map(float, margins)))
    rows = []
    for margin in margins:
        x = round(margin * SCALE)
        qvalue = integer_oracle(x)
        value = qvalue / SCALE
        expected = float(module.restoring(np.array(margin, dtype=np.float64)))
        decoded_expected = float(module.restoring(np.array(x / SCALE, dtype=np.float64)))
        rows.append({"margin": margin, "x_q24": x, "expected_q24": qvalue,
                     "decoded_force": value, "exact_python_force": expected,
                     "absolute_error": abs(value - expected),
                     "error_at_decoded_input": abs(value - decoded_expected),
                     "input_quantization_abs": abs(x / SCALE - margin)})
    cases = [{"function": "restoring_q24", "arguments": [row["x_q24"]],
              "expected": {"status": "returned", "values": [row["expected_q24"]]}}
             for row in rows]
    for x in (-(1 << 63), (1 << 63) - 1):
        cases.append({"function": "restoring_q24", "arguments": [x],
                      "expected": {"status": "returned", "values": [integer_oracle(x)]}})
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 2, "repetitions": 5}
    objective = {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                 "required_claims": ["core_admission", "encoding_check"],
                 "allow_unchanged": True, "min_improvement_ratio": 0.0,
                 "require_net_benefit": False}
    costs = {"schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
             "external_costs": {"discovery_wall_ns": None, "model_tokens": None,
                                "model_wall_ns": None}, "external_costs_complete": False}
    core = core_program()
    inputs = {"restoring_q24.core.json": core, "workload.json": workload,
              "objective.json": objective, "cost_policy.json": costs}
    file_hashes = {}
    for name, value in inputs.items():
        data = canonical(value) + b"\n"
        (HERE / name).write_bytes(data)
        file_hashes[name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    core_rows = [r for r in rows if -0.12 <= r["margin"] <= 0.2]
    maximum = max(rows, key=lambda r: r["absolute_error"])
    report = {"schema": "hcsn.restoring.q24.python-reference.v1", "fraction_bits": 24,
              "scale": SCALE, "integer_abi": "i64 -> i64", "strength_fixed": 4,
              "source_confinement_sha256": hashlib.sha256((ROOT / "confinement.py").read_bytes()).hexdigest(),
              "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "files": file_hashes, "grid_count": 257, "real_point_count": len(rows),
              "native_workload_case_count": len(cases), "operations": len(core["functions"][0]["blocks"][0]["ops"]),
              "input_rounding": "nearest integer, ties to even", "parameter_rounding": "nearest integer, ties to even",
              "parameters": {name: {"real": value, "q24": FIXED[name],
                                      "decoded": FIXED[name] / SCALE,
                                      "absolute_error": abs(FIXED[name] / SCALE - value)}
                             for name, value in REAL.items()},
              "max_value_error": maximum["absolute_error"], "worst_case": maximum,
              "max_input_quantization_abs": max(r["input_quantization_abs"] for r in rows),
              "max_error_at_decoded_input": max(r["error_at_decoded_input"] for r in rows),
              "sampled_core_zero": all(r["expected_q24"] == 0 for r in core_rows),
              "sampled_output_bound": all(abs(r["expected_q24"]) <= 4 * SCALE for r in rows),
              "sample_value_gate": 5e-6, "sample_value_gate_pass": maximum["absolute_error"] <= 5e-6,
              "native_executed": False, "all_real_error_proved": False,
              "whole_network_speedup_proved": False,
              "overflow_reasoning": "x is clamped before arithmetic. Each ramp t,square,cube is in [0,2^24]; wide products are <=2^48. Signed differences are bounded by the declared finite interval. Final force is clipped ramp difference times four, hence within [-2^26,2^26]. This is arithmetic reasoning, not an SMT/native refinement result.",
              "rows": rows}
    (HERE / "python_reference.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({key: report[key] for key in ("native_workload_case_count", "operations",
                                                  "max_value_error", "max_input_quantization_abs",
                                                  "sampled_core_zero", "sample_value_gate_pass")}, indent=2))


if __name__ == "__main__":
    main()
