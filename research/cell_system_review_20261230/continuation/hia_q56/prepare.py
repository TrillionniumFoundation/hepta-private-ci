"""Freeze exact Q56 scalar HIA modules, independent expectations and finite checks.

This script does not emit, load, execute or adopt native code. Generated arithmetic
retains the high and low parts of each positive 112-bit product using u64 limbs.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path
import random

S = 1 << 56
B = 1 << 28
U64_MAX = (1 << 64) - 1
PARAMS = {"mul": ("x", "y"), "ready": ("a", "h"),
          "boundary": ("b", "a", "c", "p", "h")}
ENTRY = {name: "hcsn_renewal_" + name + "_q56" for name in PARAMS}


def reference(kind: str, values: tuple[int, ...]) -> int:
    if not all(type(x) is int and 0 <= x <= U64_MAX for x in values):
        raise ValueError("arguments must be exact u64 integers")
    if any(x > S for x in values):
        return U64_MAX
    if kind == "mul":
        x, y = values
        return x * y // S
    if kind == "ready":
        a, h = values
        return (2 * (S - h) * a + S * S) // (3 * S)
    b, a, c, p, h = values
    return (16 * S * b + (3 * c + 9 * p) * S + 4 * h * a) // (32 * S)


class Builder:
    def __init__(self, kind: str):
        self.kind = kind
        self.ops = []
        self.constants = {}

    def op(self, opcode: str, *args: str, result: str = "u64", **attrs) -> str:
        name = "v" + str(len(self.ops))
        self.ops.append({"op": opcode, "args": list(args), "attrs": attrs,
                         "out": [{"name": name, "type": result}]})
        return name

    def const(self, value: int) -> str:
        if value not in self.constants:
            self.constants[value] = self.op("const", value=value)
        return self.constants[value]

    def add(self, x: str, y: str) -> str:
        return self.op("int.add.wrap", x, y)

    def mul(self, x: str, y: str) -> str:
        return self.op("int.mul.wrap", x, y)

    def shr(self, x: str, bits: int) -> str:
        return self.op("int.shr.checked", x, self.const(bits))

    def split_product(self, x: str, y: str, remainder: bool) -> tuple[str, str | None]:
        mask = self.const(B - 1)
        xl = self.op("bit.and", x, mask)
        yl = self.op("bit.and", y, mask)
        xh, yh = self.shr(x, 28), self.shr(y, 28)
        low = self.mul(xl, yl)
        cross = self.add(self.mul(xl, yh), self.mul(xh, yl))
        middle = self.add(self.shr(low, 28), self.op("bit.and", cross, mask))
        high = self.add(self.add(self.mul(xh, yh), self.shr(cross, 28)), self.shr(middle, 28))
        rest = None
        if remainder:
            rest = self.add(self.mul(self.op("bit.and", middle, mask), self.const(B)),
                            self.op("bit.and", low, mask))
        return high, rest

    def finish(self) -> dict:
        params = [{"name": name, "type": "u64"} for name in PARAMS[self.kind]]
        scale = self.const(S)
        checks = [self.op("compare.le", p["name"], scale, result="bool") for p in params]
        valid = checks[0]
        for check in checks[1:]:
            valid = self.op("bool.and", valid, check, result="bool")
        if self.kind == "mul":
            answer, _ = self.split_product("x", "y", False)
        elif self.kind == "ready":
            gap = self.op("int.sub.wrap", scale, "h")
            high, rest = self.split_product(gap, "a", True)
            twice_high = self.mul(high, self.const(2))
            twice_low = self.mul(rest, self.const(2))
            numerator = self.add(scale, self.add(twice_high, self.shr(twice_low, 56)))
            answer = self.op("int.div.checked", numerator, self.const(3))
        else:
            high, rest = self.split_product("h", "a", True)
            terms = [self.mul("b", self.const(16)), self.mul("c", self.const(3)),
                     self.mul("p", self.const(9)), self.mul(high, self.const(4)),
                     self.shr(self.mul(rest, self.const(4)), 56)]
            numerator = terms[0]
            for term in terms[1:]:
                numerator = self.add(numerator, term)
            answer = self.shr(numerator, 5)
        result = self.op("select", valid, answer, self.const(U64_MAX))
        assert len(self.ops) <= 64
        return {"schema": "hepta.hia.program.v8", "module": ENTRY[self.kind] + "_v1",
                "functions": [{"name": ENTRY[self.kind], "params": params, "returns": ["u64"],
                               "effects": ["trap"], "entry": "entry",
                               "blocks": [{"id": "entry", "params": params, "ops": self.ops,
                                           "term": {"op": "ret", "values": [result]}}]}]}


def interpret(program: dict, arguments: tuple[int, ...]) -> tuple[int, int]:
    """Independent scalar Core interpreter with explicit u64 wrapping checks."""
    function = program["functions"][0]
    env = dict(zip((p["name"] for p in function["params"]), arguments, strict=True))
    wrapped = 0
    for op in function["blocks"][0]["ops"]:
        args = [env[name] for name in op["args"]]
        opcode = op["op"]
        if opcode == "const":
            value = op["attrs"]["value"]
        elif opcode == "int.add.wrap":
            value = args[0] + args[1]
        elif opcode == "int.mul.wrap":
            value = args[0] * args[1]
        elif opcode == "int.sub.wrap":
            value = args[0] - args[1]
        elif opcode == "int.shr.checked":
            assert 0 <= args[1] < 64
            value = args[0] >> args[1]
        elif opcode == "int.div.checked":
            assert args[1] != 0
            value = args[0] // args[1]
        elif opcode == "bit.and":
            value = args[0] & args[1]
        elif opcode == "compare.le":
            value = args[0] <= args[1]
        elif opcode == "bool.and":
            value = args[0] and args[1]
        elif opcode == "select":
            value = args[1] if args[0] else args[2]
        else:
            raise ValueError(opcode)
        if opcode.endswith(".wrap"):
            wrapped += int(not 0 <= value <= U64_MAX)
            value &= U64_MAX
        env[op["out"][0]["name"]] = value
    return env[function["blocks"][0]["term"]["values"][0]], wrapped


def arguments(kind: str) -> list[tuple[int, ...]]:
    edges = [0, 1, 2, B - 1, B, B + 1, S // 2 - 1, S // 2,
             S // 2 + 1, S - B - 1, S - B, S - 1, S]
    rows = []
    if kind in ("mul", "ready"):
        rows.extend(itertools.product(edges, repeat=2))
        rows.append((3, 1))
    else:
        rows.extend(itertools.product((0, S), repeat=5))
        for i, (a, h) in enumerate(itertools.product(edges, repeat=2)):
            rows.append((edges[i % len(edges)], a, edges[(i + 4) % len(edges)],
                         edges[(i + 8) % len(edges)], h))
        rows.extend([(0, 1, 10, 0, S - 1), (0, S - 1, 10, 0, 1)])
    for index in range(len(PARAMS[kind])):
        for invalid in (S + 1, U64_MAX):
            row = [S // 2] * len(PARAMS[kind])
            row[index] = invalid
            rows.append(tuple(row))
    rows.append((U64_MAX,) * len(PARAMS[kind]))
    rows = list(dict.fromkeys(rows))
    rng = random.Random(0x56A2C + len(PARAMS[kind]))
    while len(rows) < 256:
        row = tuple(rng.randrange(S + 1) for _ in PARAMS[kind])
        if row not in rows:
            rows.append(row)
    return rows


def canonical(value: dict) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def main() -> None:
    root = Path(__file__).resolve().parent
    summary = {"schema": "hepta.hcsn-renewal.hia-q56-preparation.v1", "scale": S,
               "limb_base": B, "rust_math_sha256": "171347c04bf5f66552fad78733cb18a7f766913f742f060bdf981b55608061fc",
               "native_calls": 0, "rust_calls": 0, "model_calls": 0, "adopted": False, "modules": {}}
    for kind in PARAMS:
        program = Builder(kind).finish()
        rows = arguments(kind)
        rng = random.Random(0x56FEED + len(PARAMS[kind]))
        extra = [tuple(rng.randrange(S + 1) for _ in PARAMS[kind]) for _ in range(4096)]
        for row in rows + extra:
            actual, wrapped = interpret(program, row)
            assert actual == reference(kind, row), (kind, row, actual, reference(kind, row))
            assert any(x > S for x in row) or wrapped == 0, (kind, row, wrapped)
        workload = {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0, "repetitions": 1,
                    "cases": [{"function": ENTRY[kind], "arguments": list(row),
                               "expected": {"status": "returned", "values": [reference(kind, row)]}}
                              for row in rows]}
        docs = {"source.core.json": program, "WORKLOAD.json": workload,
                "OBJECTIVE.json": {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                                   "required_claims": ["core_admission", "lowering_refinement", "encoding_check"],
                                   "allow_unchanged": True, "min_improvement_ratio": 0, "require_net_benefit": False},
                "COST_POLICY.json": {"schema": "hepta.hia.agent.cost-policy.v1", "external_costs": {
                    "model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
                    "external_costs_complete": False, "expected_invocations": str(len(rows))}}
        target = root / kind
        target.mkdir(exist_ok=True)
        files = []
        for name, document in docs.items():
            raw = canonical(document)
            assert len(raw) <= 65536, (kind, name, len(raw))
            (target / name).write_bytes(raw)
            files.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        summary["modules"][kind] = {"entry": ENTRY[kind], "operations": len(program["functions"][0]["blocks"][0]["ops"]),
                                    "frozen_cases": len(rows), "additional_interpreter_cases": len(extra),
                                    "finite_mismatches": 0, "valid_input_wrapping_operations": 0, "files": files}
    assert reference("ready", (3, 1)) != (S + 2 * ((S - 1) * 3 // S)) // 3
    assert reference("boundary", (0, 1, 10, 0, S - 1)) != (30 + 4 * ((S - 1) // S)) // 32
    summary["discarded_remainder_mutations_detected"] = ["ready", "boundary"]
    (root / "PREPARATION.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
