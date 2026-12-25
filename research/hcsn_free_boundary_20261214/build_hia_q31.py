"""Spell the frozen Q31 contact approximation in discovered primitive HIA v6.

This is preparation, not HIA admission or native validation. No remote calls.
The expected workload uses exact Python integers independently of Core spelling.
"""

import argparse
import hashlib
import json
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent
REFERENCE_SHA = "c629acf9ab89fe659cb934ffeadacb8441a049b83a69ea4b68bd035005983ca2"
Q = 1 << 31
SEED = 202612140731


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def param(name, kind="i64"):
    return {"name": name, "type": kind}


def instruction(name, op, args=(), kind="i64", **attrs):
    return {"op": op, "args": list(args), "out": [param(name, kind)], "attrs": attrs}


def const(name, value):
    return instruction(name, "const", value=value)


def block(name, params, ops, term):
    return {"id": name, "params": [param(p) for p in params], "ops": ops, "term": term}


def ret(value):
    return {"op": "ret", "values": [value]}


def branch(condition, yes, yes_args, no, no_args):
    return {"op": "branch", "cond": condition,
            "then": {"target": yes, "args": yes_args},
            "else": {"target": no, "args": no_args}}


def function(name, params, blocks):
    return {"name": name, "params": [param(p) for p in params], "returns": ["i64"],
            "effects": ["trap"], "entry": "entry", "blocks": blocks}


def multiply_function():
    ops = [const("zero", 0), const("half", Q // 2), const("denom", Q),
           instruction("product", "int.mul.checked", ["a", "b"]),
           instruction("negative", "compare.lt", ["product", "zero"], "bool"),
           instruction("negated", "int.neg.checked", ["product"]),
           instruction("magnitude", "select", ["negative", "negated", "product"]),
           instruction("biased", "int.add.checked", ["magnitude", "half"]),
           instruction("quotient", "int.div.checked", ["biased", "denom"]),
           instruction("minus_quotient", "int.neg.checked", ["quotient"]),
           instruction("rounded", "select", ["negative", "minus_quotient", "quotient"])]
    return function("mul_q31", ["a", "b"], [block("entry", ["a", "b"], ops, ret("rounded"))])


def polynomial_function(name, coefficients):
    assert len(coefficients) == 17
    ops = [const("acc16", coefficients[16])]
    previous = "acc16"
    for index in range(15, -1, -1):
        product, coefficient, current = f"product{index}", f"coefficient{index}", f"acc{index}"
        ops.extend([instruction(product, "call", [previous, "tq"], function="mul_q31"),
                    const(coefficient, coefficients[index]),
                    instruction(current, "int.add.checked", [product, coefficient])])
        previous = current
    return function(name, ["tq"], [block("entry", ["tq"], ops, ret(previous))])


def exported_function(name, positive, negative=None):
    ops = [const("lower", -Q), const("upper", Q),
           instruction("below", "compare.lt", ["tq", "lower"], "bool"),
           instruction("above", "compare.gt", ["tq", "upper"], "bool"),
           instruction("invalid", "bool.or", ["below", "above"], "bool")]
    entry = block("entry", ["tq"], ops, branch("invalid", "reject", [], "sign", ["tq"]))
    reject = block("reject", [], [], {"op": "trap", "code": "bounds"})
    sign = block("sign", ["signed_tq"], [const("zero", 0),
                 instruction("nonpositive", "compare.le", ["signed_tq", "zero"], "bool")],
                 branch("nonpositive", "stopped", ["signed_tq"] if negative else [],
                        "alive", ["signed_tq"]))
    stopped = block("stopped", ["negative_tq"] if negative else [],
                    [instruction("stopped_value", "call", ["negative_tq"], function=negative)]
                    if negative else [const("stopped_value", 0)], ret("stopped_value"))
    alive = block("alive", ["positive_tq"],
                  [instruction("alive_value", "call", ["positive_tq"], function=positive)], ret("alive_value"))
    return function(name, ["tq"], [entry, reject, sign, stopped, alive])


def assembly(core):
    lines = [f"hia-asm.v1 {core['schema']} {core['module']}", "exports(call_q31,risk_q31)"]
    def parameters(values):
        return ",".join(f"{v['name']}:{v['type']}" for v in values)
    for fn in core["functions"]:
        lines.append(f"fn {fn['name']}({parameters(fn['params'])}) -> (i64) effects(trap) entry(entry)")
        for row in fn["blocks"]:
            lines.append(f"block {row['id']}({parameters(row['params'])})")
            for op in row["ops"]:
                attributes = " " + json.dumps(op["attrs"], separators=(",", ":")) if op["attrs"] else ""
                lines.append(f"  {parameters(op['out'])} = {op['op']}({','.join(op['args'])}){attributes}")
            term = row["term"]
            if term["op"] == "ret":
                lines.append(f"  ret({','.join(term['values'])})")
            elif term["op"] == "trap":
                lines.append(f"  trap {term['code']}")
            else:
                yes, no = term["then"], term["else"]
                lines.append(f"  branch {term['cond']} {yes['target']}({','.join(yes['args'])}) "
                             f"{no['target']}({','.join(no['args'])})")
        lines.append("end")
    return ("\n".join(lines) + "\n").encode()


def exact_horner(coefficients, tq):
    value = coefficients[-1]
    for coefficient in coefficients[-2::-1]:
        product = value * tq
        rounded = (abs(product) + Q // 2) // Q
        value = (-rounded if product < 0 else rounded) + coefficient
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory; never overwritten")
    args = parser.parse_args()
    source = HERE / "fixed_point_contact_v1.json"
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == REFERENCE_SHA
    reference = json.loads(raw)
    assert reference["status"] == "pass" and reference["Q"] == Q
    coefficients = {name: row["q31_coefficients"] for name, row in reference["channels"].items()}
    core = {"schema": "hepta.hia.program.v6", "module": "hcsn_contact_q31_v1",
            "exports": ["call_q31", "risk_q31"], "functions": [multiply_function()]}
    for name, values in coefficients.items():
        core["functions"].append(polynomial_function("poly_" + name, values))
    core["functions"].extend([exported_function("call_q31", "poly_call_positive"),
                              exported_function("risk_q31", "poly_risk_positive", "poly_risk_negative")])
    states = {-Q, -Q + 1, -Q // 2, -268, -1, 0, 1, 268, Q // 2, Q - 1, Q}
    rng = random.Random(SEED)
    while len(states) < 64:
        states.add(rng.randrange(-Q, Q + 1))
    cases = []
    for tq in sorted(states):
        call = exact_horner(coefficients["call_positive"], tq) if tq > 0 else 0
        risk = exact_horner(coefficients["risk_positive" if tq > 0 else "risk_negative"], tq)
        for name, value in (("call_q31", call), ("risk_q31", risk)):
            cases.append({"function": name, "arguments": [tq],
                          "expected": {"status": "returned", "values": [value]}})
    for tq in (-2**63, -Q - 1, Q + 1, 2**63 - 1):
        for name in core["exports"]:
            cases.append({"function": name, "arguments": [tq], "expected": {"status": "trapped"}})
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    objective = {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                 "required_claims": ["core_admission", "encoding_check"], "allow_unchanged": True,
                 "min_improvement_ratio": 0.0, "require_net_benefit": False}
    cost = {"schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
            "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
            "external_costs_complete": False}
    core_bytes = (json.dumps(core, sort_keys=True, separators=(",", ":")) + "\n").encode()
    payloads = {"contact_q31.core.json": core_bytes, "contact_q31.hia": assembly(core),
                "workload.json": encoded(workload), "objective.json": encoded(objective),
                "cost_policy.json": encoded(cost)}
    assert max(map(len, payloads.values())) <= 65536
    args.output_dir.mkdir(parents=False, exist_ok=False)
    for name, data in payloads.items():
        with (args.output_dir / name).open("xb") as handle:
            handle.write(data)
    manifest = {"schema": "hepta.hcsn.hia-q31-preparation.v1", "status": "prepared_not_admitted",
                "reference_sha256": REFERENCE_SHA, "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                          for name, data in payloads.items()}, "seed": SEED,
                "normal_cases": 128, "guard_trap_cases": 8, "Q": Q, "degree": 16,
                "source_semantics": "Exact original frozen Q31 coefficients; signed nearest-away integer Horner; |tq|<=Q, x=(2/25)*tq/Q.",
                "nonclaims": ["No HIA admission by this script", "No machine execution by this script",
                              "No full-input machine refinement", "No differentiable Q31 BP",
                              "No task-quality, training-speed or adoption claim"]}
    with (args.output_dir / "preparation.json").open("xb") as handle:
        handle.write(encoded(manifest))
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
