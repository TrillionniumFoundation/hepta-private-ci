#!/usr/bin/env python3
"""Generate explicit v9 SSA and a frozen finite workload; never execute Rust/HIA.

All generated files stay beside this script. Scalar arithmetic is base 2**32.
The golden uses the direct arbitrary-precision numerator, independently of the
candidate's signed-difference / restoring-division algorithm.
"""

import gzip
import hashlib
import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
B, M, U, H, F, T = 1 << 32, (1 << 32) - 1, (1 << 64) - 1, 1 << 27, 1 << 37, 86400000000
FUNCTION = "temporal_v2_step_be"


def typed(name, kind):
    return {"name": name, "type": kind}


class Block:
    def __init__(self, name, params):
        self.name, self.params, self.ops, self.constants = name, params, [], {}
        self.term = None

    def op(self, opcode, *args, kind="u64", attrs=None):
        name = f"{self.name}_v{len(self.ops)}"
        self.ops.append({"op": opcode, "args": list(args),
                         "out": [] if kind is None else [typed(name, kind)],
                         "attrs": attrs or {}})
        return name

    def c(self, value, kind="u64"):
        key = kind, value
        if key not in self.constants:
            self.constants[key] = self.op("const", kind=kind, attrs={"value": value})
        return self.constants[key]

    def cmp(self, relation, a, b):
        return self.op("compare." + relation, a, b, kind="bool")

    def logic(self, opcode, *args):
        return self.op("bool." + opcode, *args, kind="bool")

    def choose(self, condition, a, b, kind="u64"):
        return self.op("select", condition, a, b, kind=kind)

    def add(self, a, b):
        return self.op("int.add.checked", a, b)

    def sub(self, a, b):
        return self.op("int.sub.checked", a, b)

    def shl(self, a, bits):
        return self.op("int.shl.checked", a, self.c(bits))

    def shr(self, a, bits):
        return self.op("int.shr.checked", a, self.c(bits))

    def mask(self, a):
        return self.op("bit.and", a, self.c(M))

    def nz(self, limbs):
        word = limbs[0]
        for limb in limbs[1:]:
            word = self.op("bit.or", word, limb)
        return self.cmp("ne", word, self.c(0))

    def ge(self, a, b):
        result = self.c(True, "bool")
        for x, y in zip(a, b):
            result = self.logic("or", self.cmp("gt", x, y),
                                self.logic("and", self.cmp("eq", x, y), result))
        return result

    def add3(self, a, b):
        carry, result = self.c(0), []
        for x, y in zip(a, b):
            z = self.add(self.add(x, y), carry)
            result.append(self.mask(z))
            carry = self.shr(z, 32)
        return result

    def sub3(self, a, b):
        borrow, result = self.c(0), []
        for x, y in zip(a, b):
            z = self.sub(self.sub(self.add(x, self.c(B)), y), borrow)
            result.append(self.mask(z))
            borrow = self.choose(self.cmp("lt", z, self.c(B)), self.c(1), self.c(0))
        return result

    def signed_add(self, sa, a, sb, b):
        same, ge = self.cmp("eq", sa, sb), self.ge(a, b)
        total, ab, ba = self.add3(a, b), self.sub3(a, b), self.sub3(b, a)
        magnitude = [self.choose(same, x, self.choose(ge, y, z))
                     for x, y, z in zip(total, ab, ba)]
        sign = self.choose(same, sa, self.choose(ge, sa, sb, "bool"), "bool")
        return self.logic("and", sign, self.nz(magnitude)), magnitude

    def shift3(self, limbs, low_bit):
        carry, result = low_bit, []
        for limb in limbs:
            z = self.add(self.shl(limb, 1), carry)
            result.append(self.mask(z))
            carry = self.shr(z, 32)
        return result

    def branch(self, condition, yes, yes_args, no, no_args):
        self.term = {"op": "branch", "cond": condition,
                     "then": {"target": yes, "args": yes_args},
                     "else": {"target": no, "args": no_args}}

    def json(self):
        assert self.term is not None
        return {"id": self.name, "params": self.params, "ops": self.ops, "term": self.term}


def params(prefix, scalars):
    p = [typed(prefix + "in", "readbuf"), typed(prefix + "out", "mutbuf")]
    return p + [typed(prefix + name, kind) for name, kind in scalars]


def generate_core():
    ep = [typed("input", "readbuf"), typed("output", "mutbuf")]
    entry = Block("entry", ep)
    il = entry.op("buffer.len", "input", kind="usize")
    ol = entry.op("buffer.len", "output", kind="usize")
    valid = entry.logic("and", entry.cmp("eq", il, entry.c(40, "usize")),
                        entry.cmp("eq", ol, entry.c(24, "usize")))
    entry.branch(valid, "read", ["input", "output"], "reject",
                 ["input", "output", entry.c(1, "u32")])

    read = Block("read", params("r_", []))
    hi, lo, word, tau, dt = [read.op("buffer.load.u64.be", "r_in", read.c(i, "usize"))
                             for i in (0, 8, 16, 24, 32)]
    hi0 = read.cmp("eq", hi, read.c(0))
    endpoint = read.logic("and", read.cmp("eq", hi, read.c(1)), read.cmp("eq", lo, read.c(0)))
    state_ok = read.logic("or", read.logic("or", hi0, endpoint), read.cmp("eq", hi, read.c(U)))
    drive_ok = read.logic("or", read.cmp("le", word, read.c(H)), read.cmp("ge", word, read.c((1 << 64) - H)))
    tau_ok = read.logic("and", read.cmp("ge", tau, read.c(1)), read.cmp("le", tau, read.c(T)))
    code = read.choose(read.cmp("ne", dt, read.c(0)), read.c(0, "u32"), read.c(5, "u32"), "u32")
    for ok, error in ((tau_ok, 4), (drive_ok, 3), (state_ok, 2)):
        code = read.choose(ok, code, read.c(error, "u32"), "u32")
    read.branch(read.cmp("eq", code, read.c(0, "u32")), "calc",
                ["r_in", "r_out", hi, lo, word, tau, dt], "reject", ["r_in", "r_out", code])

    calc = Block("calc", params("c_", [(n, "u64") for n in ("hi", "lo", "word", "tau", "dt")]))
    b = calc
    xs = b.cmp("eq", "c_hi", b.c(U))
    xl = b.choose(xs, b.op("int.sub.wrap", b.c(0), "c_lo"), "c_lo")
    x2 = b.choose(xs, b.choose(b.cmp("eq", "c_lo", b.c(0)), b.c(1), b.c(0)), "c_hi")
    xm = [b.mask(xl), b.shr(xl, 32), x2]
    ds = b.cmp("gt", "c_word", b.c(H))
    d = b.choose(ds, b.op("int.sub.wrap", b.c(0), "c_word"), "c_word")
    dm = [b.c(0), b.mask(b.shl(d, 5)), b.shr(d, 27)]
    ns, a = b.signed_add(xs, xm, b.logic("not", ds), dm)
    tl = [b.mask("c_tau"), b.shr("c_tau", 32)]
    sl = b.add3(tl + [b.c(0)], [b.mask("c_dt"), b.shr("c_dt", 32), b.c(0)])
    n = [b.c(0)] * 5
    for i in range(3):
        carry = b.c(0)
        for j in range(2):
            product = b.op("int.mul.checked", a[i], tl[j])
            z = b.add(b.add(product, n[i + j]), carry)
            n[i + j], carry = b.mask(z), b.shr(z, 32)
        n[i + 2] = carry
    invariant = b.logic("and", b.cmp("eq", n[4], b.c(0)), b.cmp("lt", n[3], b.c(64)))
    initial = ["c_in", "c_out", ds] + dm + [ns] + n[:4] + sl + [b.c(102)] + [b.c(0)] * 6
    b.branch(invariant, "divide", initial, "reject", ["c_in", "c_out", b.c(6, "u32")])

    scalars = [("ds", "bool")] + [(f"d{i}", "u64") for i in range(3)] + [("ns", "bool")]
    scalars += [(f"n{i}", "u64") for i in range(4)] + [(f"s{i}", "u64") for i in range(3)]
    scalars += [("left", "u64")] + [(f"q{i}", "u64") for i in range(3)] + [(f"r{i}", "u64") for i in range(3)]
    div = Block("divide", params("l_", scalars))
    b = div
    k = b.sub("l_left", b.c(1))
    index, shift = b.shr(k, 5), b.op("bit.and", k, b.c(31))
    limb = "l_n3"
    for i in (2, 1, 0):
        limb = b.choose(b.cmp("eq", index, b.c(i)), f"l_n{i}", limb)
    bit = b.op("bit.and", b.op("int.shr.checked", limb, shift), b.c(1))
    c = b.shift3([f"l_r{i}" for i in range(3)], bit)
    s = [f"l_s{i}" for i in range(3)]
    ge, difference = b.ge(c, s), b.sub3(c, s)
    remainder = [b.choose(ge, x, y) for x, y in zip(difference, c)]
    quotient = b.shift3([f"l_q{i}" for i in range(3)], b.choose(ge, b.c(1), b.c(0)))
    common = ["l_in", "l_out", "l_ds", "l_d0", "l_d1", "l_d2", "l_ns"]
    again = common + [f"l_n{i}" for i in range(4)] + s + [k] + quotient + remainder
    b.branch(b.cmp("ne", k, b.c(0)), "divide", again, "finish", common + quotient + remainder)

    fs = [("ds", "bool")] + [(f"d{i}", "u64") for i in range(3)] + [("ns", "bool")]
    fs += [(f"q{i}", "u64") for i in range(3)] + [(f"r{i}", "u64") for i in range(3)]
    finish = Block("finish", params("f_", fs))
    b = finish
    sign, mag = b.signed_add("f_ds", [f"f_d{i}" for i in range(3)], "f_ns", [f"f_q{i}" for i in range(3)])
    correction = b.logic("and", b.logic("and", b.nz(mag), b.nz([f"f_r{i}" for i in range(3)])),
                         b.cmp("ne", sign, "f_ns"))
    minus_one = b.sub3(mag, [b.c(1), b.c(0), b.c(0)])
    mag = [b.choose(correction, x, y) for x, y in zip(minus_one, mag)]
    sign = b.logic("and", sign, b.nz(mag))
    lower_zero = b.logic("and", b.cmp("eq", mag[0], b.c(0)), b.cmp("eq", mag[1], b.c(0)))
    in_range = b.logic("or", b.cmp("eq", mag[2], b.c(0)),
                       b.logic("and", b.cmp("eq", mag[2], b.c(1)), lower_zero))
    low = b.op("bit.or", mag[0], b.shl(mag[1], 32))
    negative_low = b.op("int.sub.wrap", b.c(0), low)
    carry = b.choose(b.cmp("eq", low, b.c(0)), b.c(1), b.c(0))
    negative_high = b.op("int.add.wrap", b.op("bit.not", mag[2]), carry)
    high, low = b.choose(sign, negative_high, mag[2]), b.choose(sign, negative_low, low)
    projection = b.add(b.shl(mag[2], 27), b.shr(mag[1], 5))
    projection = b.choose(sign, b.op("int.sub.wrap", b.c(0), projection), projection)
    b.branch(in_range, "write", ["f_in", "f_out", high, low, projection],
             "reject", ["f_in", "f_out", b.c(6, "u32")])

    write = Block("write", params("w_", [(n, "u64") for n in ("hi", "lo", "projection")]))
    for offset, name in ((0, "w_hi"), (8, "w_lo"), (16, "w_projection")):
        write.op("buffer.store.u64.be", "w_out", write.c(offset, "usize"), name, kind=None)
    write.term = {"op": "ret", "values": [write.c(0, "u32")]}
    reject = Block("reject", params("e_", [("code", "u32")]))
    reject.term = {"op": "ret", "values": ["e_code"]}
    blocks = [entry, read, calc, div, finish, write, reject]
    return {"schema": "hepta.hia.program.v9", "module": "temporal_v2_limb_full_domain",
            "functions": [{"name": FUNCTION, "params": ep, "returns": ["u32"],
                           "effects": ["read", "write", "trap"], "entry": "entry",
                           "blocks": [block.json() for block in blocks]}]}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def trunc(n, d):
    return -(abs(n) // d) if n < 0 else n // d


def raw_input(x, drive, tau, dt):
    return (x.to_bytes(16, "big", signed=True) + drive.to_bytes(8, "big", signed=True)
            + tau.to_bytes(8, "big") + dt.to_bytes(8, "big"))


def freeze_vectors():
    oracle = ROOT / "codex-rs/hepta-neuron/src/temporal_trace_v2_oracle_tests.rs"
    vectors = HERE.parent / "reference_vectors.json.gz"
    text = oracle.read_text().split("const CASES:", 1)[1].split("];", 1)[0]
    pattern = r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(-?\d+)\s*,?\s*\)"
    rust = [list(map(int, row)) for row in re.findall(pattern, text)]
    assert len(rust) == 52
    uncompressed = gzip.decompress(vectors.read_bytes())
    frozen = json.loads(uncompressed)
    cases, golden = [], []

    def retain(label, data, out_len, code, output, numeric=None):
        assert len(output) == out_len
        observed = [{"argument": i, "kind": kind, "byte_length": len(value), "sha256": digest(value)}
                    for i, kind, value in ((0, "readbuf", data), (1, "mutbuf", output))]
        cases.append({"function": FUNCTION,
                      "arguments": [{"bytes_hex": data.hex()}, {"byte_length": out_len, "fill_byte": 165}],
                      "expected": {"status": "returned", "values": [code], "buffers": observed}})
        golden.append({"index": len(cases) - 1, "origin": label, "numeric_decimal": numeric,
                       "input_hex": data.hex(), "output_hex": output.hex(), "return_u32": code})

    def valid(label, row):
        x, drive, tau, dt = row[:4]
        assert abs(x) <= 1 << 64 and abs(drive) <= H and 1 <= tau <= T and 1 <= dt <= U
        expected = trunc(tau * x + dt * drive * F, tau + dt)
        projected = trunc(expected, F)
        if len(row) > 4:
            assert expected == row[4], (label, row)
        if len(row) > 5:
            assert projected == row[5], (label, row)
        output = expected.to_bytes(16, "big", signed=True) + projected.to_bytes(8, "big", signed=True)
        retain(label, raw_input(x, drive, tau, dt), 24, 0, output,
               [str(v) for v in (x, drive, tau, dt, expected, projected)])

    for i, row in enumerate(rust):
        valid(f"rust_oracle:{i}", row)
    for i in range(384):
        index = i * (len(frozen["rows"]) - 1) // 383
        valid(f"reference_vectors:{index}", list(map(int, frozen["rows"][index])))
    for x in (-(1 << 64), -(1 << 64) + 1, -1, 0, 1, (1 << 64) - 1, 1 << 64):
        for drive in (-H, 0, H):
            for tau in (1, T):
                valid("extra_dt_u64_max", [x, drive, tau, U])
    valid("positive_base_negative_remainder", [1, 1, 1, 1])
    valid("negative_base_positive_remainder", [-1, -1, 1, 1])
    zero = raw_input(0, 0, 1, 1)
    for length in (0, 39, 41):
        data = (zero + b"\0")[:length]
        retain(f"reject_input_length:{length}", data, 24, 1, bytes([165]) * 24)
    for length in (0, 23, 25):
        retain(f"reject_output_length:{length}", zero, length, 1, bytes([165]) * length)
    invalid = [([(1 << 64) + 1, 0, 1, 1], 2), ([-(1 << 64) - 1, 0, 1, 1], 2),
               ([0, H + 1, 1, 1], 3), ([0, -H - 1, 1, 1], 3),
               ([0, 0, 0, 1], 4), ([0, 0, T + 1, 1], 4), ([0, 0, 1, 0], 5)]
    for i, (row, code) in enumerate(invalid):
        retain(f"reject_domain:{i}", raw_input(*row), 24, code, bytes([165]) * 24,
               [str(v) for v in row])
    rng = random.Random(0x82BFB0D6061D)
    while len(cases) < 512:
        valid("seeded_direct_integer_oracle", [rng.randrange(-(1 << 64), (1 << 64) + 1),
              rng.randrange(-H, H + 1), rng.randrange(1, T + 1), rng.randrange(1, U + 1)])
    assert len(cases) == 512
    workload = {"schema": "hepta.hia.agent.workload.v2",
                "foreign_buffer_exports": [{"function": FUNCTION, "max_buffer_bytes": 64}],
                "cases": cases, "warmup_iterations": 0, "repetitions": 1}
    sources = {str(oracle.relative_to(ROOT)): digest(oracle.read_bytes()),
               str(vectors.relative_to(ROOT)): digest(vectors.read_bytes()),
               "reference_vectors_uncompressed": digest(uncompressed)}
    return workload, {"schema": "hepta.temporal-v2.hia-golden.v1", "sources": sources,
                      "original_reference_rows": len(frozen["rows"]), "rows": golden}


def main():
    core = generate_core()
    workload, golden = freeze_vectors()
    production = ROOT / "codex-rs/hepta-neuron/src/temporal_trace_v2.rs"
    production_sha = digest(production.read_bytes())
    assert production_sha == "e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61"
    outputs = {"candidate.core.json": core, "workload.json": workload, "golden.json": golden,
               "objective.json": {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                                  "required_claims": ["core_admission", "behavior_equivalence", "encoding_check", "lowering_refinement"],
                                  "allow_unchanged": True, "min_improvement_ratio": 0.0, "require_net_benefit": False},
               "cost_policy.json": {"schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
                                    "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
                                    "external_costs_complete": False}}
    primary = [row["index"] for row in golden["rows"] if not row["origin"].startswith("reference_vectors:")]
    reference = [row["index"] for row in golden["rows"] if row["origin"].startswith("reference_vectors:")]
    assert len(primary) == 128 and len(reference) == 384
    batches = [primary] + [reference[i:i + 128] for i in range(0, 384, 128)]
    for index, selected in enumerate(batches):
        outputs[f"workload.part{index}.json"] = {**workload, "cases": [workload["cases"][i] for i in selected]}
    metadata = {"schema": "hepta.temporal-v2.hia-source-manifest.v1", "production_source_sha256": production_sha,
                "generator_sha256": digest(Path(__file__).read_bytes()), "files": {},
                "functions": 1, "blocks": len(core["functions"][0]["blocks"]),
                "operations": sum(len(b["ops"]) for b in core["functions"][0]["blocks"]),
                "workload_cases": len(workload["cases"]), "native_execution_claimed": False,
                "artifact_inline_character_limit": 65536, "batch_global_case_indices": batches}
    for name, document in outputs.items():
        data = (json.dumps(document, separators=(",", ":")) + "\n").encode()
        if name.startswith("workload.part"):
            assert len(data.decode()) <= 65536
        (HERE / name).write_bytes(data)
        metadata["files"][name] = {"bytes": len(data), "sha256": digest(data)}
    (HERE / "source_manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
