"""Freeze scalar F64 admission inputs; no compiler, model, or native execution."""
import hashlib
import json
import math
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


class Core:
    def __init__(self, name, params):
        self.name, self.params, self.ops, self.cache = name, params, [], {}

    def op(self, opcode, typ, *args, **attrs):
        name = "v" + str(len(self.ops))
        self.ops.append({"op": opcode, "args": list(args), "out": [{"name": name, "type": typ}], "attrs": attrs})
        return name

    def constant(self, value, typ="u32"):
        key = typ, value
        if key not in self.cache:
            self.cache[key] = self.op("const", typ, value=value)
        return self.cache[key]

    def compare(self, which, a, b):
        return self.op("compare." + which, "bool", a, b)

    def any(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.op("bool.or", "bool", result, value)
        return result

    def mask(self, failures):
        zero = self.constant(0)
        parts = [self.op("select", "u32", fail, self.constant(bit), zero) for bit, fail in failures]
        result = parts[0]
        for part in parts[1:]:
            result = self.op("bit.or", "u32", result, part)
        return result

    def finish(self, result):
        params = [{"name": name, "type": "u32"} for name in self.params]
        function = {"name": self.name, "params": params, "returns": ["u32"], "effects": [], "entry": "entry",
                    "blocks": [{"id": "entry", "params": params, "ops": self.ops, "term": {"op": "ret", "values": [result]}}]}
        program = {"schema": "hepta.hia.program.v8", "module": self.name, "exports": [self.name], "functions": [function]}
        assert len(self.ops) <= 64 and len(params) == 6
        signature = ",".join(name + ":u32" for name in self.params)
        lines = ["hia-asm.v1 hepta.hia.program.v8 " + self.name, "exports(" + self.name + ")",
                 "fn " + self.name + "(" + signature + ") -> (u32) effects() entry(entry)", "block entry(" + signature + ")"]
        for op in self.ops:
            out = op["out"][0]
            line = "  " + out["name"] + ":" + out["type"] + " = " + op["op"] + "(" + ",".join(op["args"]) + ")"
            if op["attrs"]:
                line += " " + json.dumps(op["attrs"], separators=(",", ":"))
            lines.append(line)
        lines += ["  ret(" + result + ")", "end", ""]
        return program, "\n".join(lines)


def word_program():
    b = Core("wsp_f64_word_gate_v1", ["expected_lo", "expected_hi", "observed_lo", "observed_hi", "replacement_lo", "replacement_hi"])
    mismatch = b.any(b.compare("ne", "expected_lo", "observed_lo"), b.compare("ne", "expected_hi", "observed_hi"))
    exponent = b.constant(0x7FF00000)
    old_exp = b.op("bit.and", "u32", "expected_hi", exponent)
    new_exp = b.op("bit.and", "u32", "replacement_hi", exponent)
    result = b.mask([(1, mismatch), (2, b.compare("eq", old_exp, exponent)), (4, b.compare("eq", new_exp, exponent))])
    return b.finish(result)


def extent_program():
    b = Core("wsp_f64_extent_gate_v1", ["source_bytes", "header_end", "tensor_start", "tensor_bytes", "index_lo", "index_hi"])
    zero, eight, seven = b.constant(0), b.constant(8), b.constant(7)
    source_bad = b.any(b.compare("lt", "source_bytes", eight), b.compare("gt", "source_bytes", b.constant(1 << 31)))
    header_bad = b.any(b.compare("lt", "header_end", eight), b.compare("gt", "header_end", "source_bytes"))
    size64 = b.op("int.cast", "u64", "source_bytes", mode="wrap")
    start64 = b.op("int.cast", "u64", "tensor_start", mode="wrap")
    length64 = b.op("int.cast", "u64", "tensor_bytes", mode="wrap")
    end64 = b.op("int.add.wrap", "u64", start64, length64)
    residue = b.op("bit.and", "u32", "tensor_bytes", seven)
    tensor_bad = b.any(b.compare("lt", "tensor_start", "header_end"), b.compare("gt", "tensor_start", "source_bytes"),
                       b.compare("lt", "tensor_bytes", eight), b.compare("ne", residue, zero), b.compare("gt", end64, size64))
    index64 = b.op("int.cast", "u64", "index_lo", mode="wrap")
    next64 = b.op("int.add.wrap", "u64", index64, b.constant(1, "u64"))
    # Repeated addition stays inside the discovered independent-checker profile.
    required64 = next64
    for _ in range(3):
        required64 = b.op("int.add.wrap", "u64", required64, required64)
    index_bad = b.any(b.compare("ne", "index_hi", zero), b.compare("gt", required64, length64))
    return b.finish(b.mask([(1, source_bad), (2, header_bad), (4, tensor_bad), (8, index_bad)]))


def word_reference(arguments):
    el, eh, ol, oh, rl, rh = arguments
    expected, observed, replacement = el + eh * (1 << 32), ol + oh * (1 << 32), rl + rh * (1 << 32)
    def finite(word):
        return math.isfinite(struct.unpack("<d", word.to_bytes(8, "little"))[0])
    return int(expected != observed) + 2 * int(not finite(expected)) + 4 * int(not finite(replacement))


def extent_reference(arguments):
    size, header, start, length, lo, hi = arguments
    index = lo + hi * (1 << 32)
    valid_source = 8 <= size <= 2 ** 31
    valid_header = 8 <= header <= size
    valid_tensor = header <= start <= size and length >= 8 and length % 8 == 0 and length <= size - start
    valid_index = index < length // 8
    return int(not valid_source) + 2 * int(not valid_header) + 4 * int(not valid_tensor) + 8 * int(not valid_index)


def word_cases():
    words = [0, 1 << 63, 1, (1 << 63) + 1, 0x0010000000000000, 0x3FF0000000000000,
             0x3FF0000000000001, 0x7FEFFFFFFFFFFFFF, 0x7FF0000000000000, 0xFFF0000000000000,
             0x7FF8000000000000, 0xFFF8000000000000, 0x7FF0000000000001, 0xFFF0000000000001]
    def split(word):
        return [word % (1 << 32), word // (1 << 32)]
    arguments = [split(old) + split(old) + split(new) for old in words for new in words]
    arguments += [split(old) + split(old ^ (1 << bit)) + split(0x3FF0000000000001) for old in words for bit in [0, 31, 32, 63]]
    assert len(arguments) == 252
    return [{"function": "wsp_f64_word_gate_v1", "arguments": args, "expected": {"status": "returned", "values": [word_reference(args)]}} for args in arguments]


def extent_cases():
    bases = [[128, 32, 40, 16, 0, 0], [2 ** 31, 8, 2 ** 31 - 16, 16, 1, 0], [16, 8, 8, 8, 0, 0]]
    boundaries = [0, 1, 7, 8, 9, 15, 16, 17, 31, 32, 40, 127, 128, 129, 2 ** 28 - 1, 2 ** 28, 2 ** 31, 2 ** 31 + 1, 2 ** 32 - 1]
    arguments = [list(base) for base in bases]
    for field in range(6):
        for value in boundaries:
            args = list(bases[0]); args[field] = value; arguments.append(args)
    arguments += [[2 ** 31, 8, 2 ** 31 - 8, 8, 0, 0], [2 ** 31, 8, 8, 2 ** 31 - 8, 2 ** 28 - 2, 0],
                  [2 ** 31, 8, 8, 2 ** 31 - 8, 2 ** 28 - 1, 0], [2 ** 32 - 1] * 6,
                  [128, 32, 0xFFFFFFF8, 16, 0, 0], [128, 32, 40, 16, 0xFFFFFFFF, 0]]
    return [{"function": "wsp_f64_extent_gate_v1", "arguments": args, "expected": {"status": "returned", "values": [extent_reference(args)]}} for args in arguments]


def main():
    files = {}
    for kind, factory, cases in [("word", word_program, word_cases), ("extent", extent_program, extent_cases)]:
        program, assembly = factory()
        files[kind + ".core.json"] = encoded(program)
        files[kind + ".hia"] = assembly.encode()
        files[kind + ".workload.json"] = encoded({"schema": "hepta.hia.agent.workload.v1", "cases": cases(), "warmup_iterations": 0, "repetitions": 1})
    files["objective.json"] = encoded({"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes", "required_claims": ["core_admission", "behavior_equivalence", "encoding_check", "lowering_refinement"], "allow_unchanged": True, "min_improvement_ratio": 0, "require_net_benefit": False})
    files["cost_policy.json"] = encoded({"schema": "hepta.hia.agent.cost-policy.v1", "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None}, "external_costs_complete": False, "expected_invocations": "0"})
    pins = {}
    for name, raw in files.items():
        with (ROOT / name).open("xb") as stream:
            stream.write(raw)
        pins[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    source = Path(__file__).read_bytes()
    pins[Path(__file__).name] = {"bytes": len(source), "sha256": hashlib.sha256(source).hexdigest()}
    protocol = {"schema": "wsp.f64.scalar-primitives.qualification.v1", "status": "FROZEN_NOT_EXECUTED", "source_pins": pins,
                "catalog_sha256": "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
                "baseline_equals_candidate": True, "scope": "Functional scalar admission, no learned model or file mutation.",
                "adoption_requested": False, "repetitions": 1, "warmups": 0,
                "per_context_budget": {"max_candidates": 2, "max_model_tokens": 0, "max_total_wall_ms": 3600000, "max_native_wall_ms": 60000, "max_memory_bytes": "268435456"},
                "model_forward_calls": 0, "training_steps": 0, "claims": "All-input Core-to-machine refinement only if independent retained-ELF checker proves it; finite workload tests alone are not universal."}
    raw = encoded(protocol)
    with (ROOT / "PROTOCOL_FROZEN.json").open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"protocol_sha256": hashlib.sha256(raw).hexdigest(), "files": pins,
                      "word_operations": len(word_program()[0]["functions"][0]["blocks"][0]["ops"]),
                      "extent_operations": len(extent_program()[0]["functions"][0]["blocks"][0]["ops"])}))


if __name__ == "__main__":
    main()
