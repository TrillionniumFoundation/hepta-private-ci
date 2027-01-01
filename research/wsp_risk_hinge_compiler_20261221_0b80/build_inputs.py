"""Freeze two exact risk atoms; no model, VM, native image, fitting, or DP runs.

The runtime has no multiplication instruction. Nonnegative constant products
are expanded into explicit repeated doubling and addition, within 64 Core ops.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import itertools
import json
import os
import time

ROOT = Path(__file__).resolve().parent
C = 1 << 20
BIAS = 1 << 52
INVALID = (1 << 53) - 1
CONFIGURATIONS = (("odd", 5, 11, 7), ("bound", C, 1024, 1024))


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


class Unsupported(ValueError):
    pass


class Core:
    def __init__(self, name):
        self.name = name
        self.ops, self.constants = [], {}
        self.params = [{"name": key, "type": "u32"} for key in ("loss_code", "fee", "eta_code")]

    def op(self, opcode, typ, *args, **attrs):
        name = "v" + str(len(self.ops))
        self.ops.append({"op": opcode, "args": list(args), "out": [{"name": name, "type": typ}], "attrs": attrs})
        return name

    def constant(self, value, typ="u32"):
        key = typ, value
        if key not in self.constants:
            self.constants[key] = self.op("const", typ, value=value)
        return self.constants[key]

    def gt(self, a, b):
        return self.op("compare.gt", "bool", a, b)

    def add(self, a, b, typ="u64"):
        return self.op("int.add.wrap", typ, a, b)

    def constant_product(self, x, coefficient):
        if coefficient == 0:
            return self.constant(0, "u64")
        result = x
        for digit in bin(coefficient)[3:]:
            result = self.add(result, result)
            if digit == "1":
                result = self.add(result, x)
        return result

    def finish(self, result):
        if len(self.ops) > 64:
            raise Unsupported("UNSUPPORTED_OPERATION_BUDGET:" + str(len(self.ops)))
        function = {"name": self.name, "params": self.params, "returns": ["u64"], "effects": [],
                    "entry": "entry", "blocks": [{"id": "entry", "params": self.params, "ops": self.ops,
                                                   "term": {"op": "ret", "values": [result]}}]}
        core = {"schema": "hepta.hia.program.v8", "module": self.name,
                "exports": [self.name], "functions": [function]}
        sig = ",".join(x["name"] + ":" + x["type"] for x in self.params)
        lines = ["hia-asm.v1 hepta.hia.program.v8 " + self.name, "exports(" + self.name + ")",
                 "fn " + self.name + "(" + sig + ") -> (u64) effects() entry(entry)", "block entry(" + sig + ")"]
        for op in self.ops:
            out = op["out"][0]
            line = "  " + out["name"] + ":" + out["type"] + " = " + op["op"] + "(" + ",".join(op["args"]) + ")"
            if op["attrs"]:
                line += " " + json.dumps(op["attrs"], separators=(",", ":"))
            lines.append(line)
        return core, "\n".join(lines + ["  ret(" + result + ")", "end", ""])


def compile_atom(label, p, n, d):
    if not (all(type(x) is int for x in (p, n, d)) and 0 <= p <= C and 0 <= n <= 1024 and 1 <= d <= 1024):
        raise Unsupported("UNSUPPORTED_WEIGHT_DOMAIN")
    b = Core("wsp_risk_atom_" + label + "_v1")
    zero, offset, limit = b.constant(0), b.constant(C), b.constant(2 * C)
    failures = [b.gt("loss_code", limit), b.gt("fee", offset), b.gt("eta_code", limit)]
    bad = b.op("bool.or", "bool", b.op("bool.or", "bool", failures[0], failures[1]), failures[2])
    loss = b.op("select", "u32", bad, offset, "loss_code")
    fee = b.op("select", "u32", bad, zero, "fee")
    eta = b.op("select", "u32", bad, offset, "eta_code")
    z = b.add(fee, loss, "u32")
    largest = b.op("select", "u32", b.gt(z, eta), z, eta)
    hinge = b.op("int.sub.wrap", "u32", largest, eta)
    loss64 = b.op("int.cast", "u64", loss, mode="wrap")
    hinge64 = b.op("int.cast", "u64", hinge, mode="wrap")
    a, q = p * d, p * n  # Compile-time constants; never runtime multiplication.
    if a == q:
        negative = b.constant_product(b.add(loss64, hinge64), a)
    else:
        negative = b.add(b.constant_product(loss64, a), b.constant_product(hinge64, q))
    y = b.op("int.sub.wrap", "u64", b.constant(BIAS + a * C, "u64"), negative)
    y = b.op("select", "u64", bad, b.constant(INVALID, "u64"), y)
    return b.finish(y)


def independent_expected(arguments, p, n, d):
    """Reference from realized utility, with no compiled addition-chain model."""
    loss_code, fee, eta_code = arguments
    assert all(type(x) is int and 0 <= x <= (1 << 32) - 1 for x in arguments)
    if not (loss_code <= 2 * C and fee <= C and eta_code <= 2 * C):
        return INVALID, {"kind": "invalid_domain", "returned_sentinel": INVALID}
    loss, eta = loss_code - C, eta_code - C
    mass, unit = C, 97
    reward = -F(fee + loss, unit)
    physical_eta = F(eta, unit)
    utility = reward - F(n, d) * max(F(0), -reward - physical_eta)
    corrected = F(p, mass) * (utility + F(fee, unit))
    score = corrected * mass * unit * d
    assert score.denominator == 1 and -BIAS <= score <= (1 << 50)
    answer = BIAS + score.numerator
    assert 0 <= answer <= BIAS + (1 << 50) < INVALID
    return answer, {"kind": "exact_realized_utility", "probability": str(F(p, mass)),
                    "fee": str(F(fee, unit)), "reward": str(reward), "eta": str(physical_eta),
                    "lambda": str(F(n, d)), "utility": str(utility), "corrected_integer": score.numerator}


def workload(label, p, n, d):
    arguments = set()
    for loss, fee, eta in itertools.product((-C, -1, 0, 1, C), (0, 1, C), (-C, -1, 0, 1, C)):
        arguments.add((loss + C, fee, eta + C))
    for loss, fee in itertools.product((-C, -C // 2, 0, C // 2, C), (0, C // 2, C)):
        for deviation in (-1, 0, 1):
            eta = loss + fee + deviation
            if -C <= eta <= C:
                arguments.add((loss + C, fee, eta + C))
    neutral = (C, 0, C)
    for index, boundary in enumerate((2 * C, C, 2 * C)):
        for value in (boundary + 1, (1 << 31), (1 << 32) - 1):
            changed = list(neutral)
            changed[index] = value
            arguments.add(tuple(changed))
    for mask in range(1, 8):
        arguments.add(tuple((1 << 32) - 1 if mask & (1 << i) else v for i, v in enumerate(neutral)))
    cases, provenance = [], []
    for args in sorted(arguments):
        expected, source = independent_expected(args, p, n, d)
        cases.append({"function": "wsp_risk_atom_" + label + "_v1", "arguments": list(args),
                      "expected": {"status": "returned", "values": [expected]}})
        provenance.append({"arguments": list(args), "reference": source})
    return {"schema": "hepta.hia.agent.workload.v1", "cases": cases, "warmup_iterations": 0, "repetitions": 1}, provenance


def main():
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    files, configs = {}, []
    for label, p, n, d in CONFIGURATIONS:
        core, source = compile_atom(label, p, n, d)
        cases, provenance = workload(label, p, n, d)
        files[label + ".core.json"] = jb(core)
        files[label + ".hia"] = source.encode()
        files[label + ".workload.json"] = jb(cases)
        files[label + ".expected.json"] = jb(provenance)
        assert len(files[label + ".workload.json"]) <= 65536
        configs.append({"label": label, "p": p, "n": n, "d": d, "operations": len(core["functions"][0]["blocks"][0]["ops"]),
                        "cases": len(cases["cases"]), "valid_cases": sum(x["reference"]["kind"] == "exact_realized_utility" for x in provenance)})
    for name in ("objective.json", "cost_policy.json"):
        files[name] = (ROOT.parent / "hia_f64_primitives" / name).read_bytes()
    pins = {}
    for name, data in files.items():
        with (ROOT / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        pins[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    for name in ("build_inputs.py", "MATHEMATICS.zh.md", "DESIGN_HISTORY.zh.md", "HIA_MACHINE_GUIDE.json",
                 "HIA_MANIFEST_DETAIL.json", "HIA_VALIDATION.json", "HIA_GRAMMAR.json", "HIA_OPCODES.json"):
        data = (ROOT / name).read_bytes()
        pins[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    protocol = {"schema": "wsp.risk-hinge-constant-compiler.qualification.v1", "status": "FROZEN_NOT_EXECUTED",
                "configurations": configs, "source_pins": pins,
                "baseline_equals_candidate": True, "adoption_requested": False,
                "catalog_sha256": "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
                "per_context_budget": {"max_candidates": 2, "max_model_tokens": 0, "max_total_wall_ms": 1800000,
                                       "max_native_wall_ms": 30000, "max_memory_bytes": "268435456"},
                "context_count": 2, "contexts_sequential": True,
                "expected_native_calls": 2 * sum(x["cases"] for x in configs),
                "expected_vm_calls": 2 * sum(x["cases"] for x in configs),
                "input_compilation_cpu_ns": time.process_time_ns() - cpu,
                "input_compilation_wall_ns": time.monotonic_ns() - start,
                "input_compilation_is_model_execution": False,
                "model_forward_calls": 0, "dp_calls": 0, "fitting_steps": 0,
                "scope": "Two frozen exact-integer single risk atoms; no learned checkpoint, complete PMF, controller, or model-quality gain.",
                "required_proofs": ["core_admission", "behavior_equivalence", "encoding_check", "lowering_refinement"],
                "math_to_core_scope": "Analytic derivation and independent exact realized-utility cases; not claimed SMT proof of the generator.",
                "machine_scope": "Only exact emitted object/final ELFs actually admitted by the independent scalar checker; full scope and open obligations preserved.",
                "cost_scope": "All compilation, proof and finite native/VM workloads retained; external reasoning/discovery costs unknown, future invocations zero."}
    data = jb(protocol)
    with (ROOT / "PROTOCOL_FROZEN.json").open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"protocol_sha256": hashlib.sha256(data).hexdigest(), "configurations": configs,
                      "source_pins": pins, "native_calls_expected": protocol["expected_native_calls"]}))


if __name__ == "__main__":
    main()
