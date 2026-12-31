"""Generate two unrolled HIA Core v9 kernels; never compile or execute them."""

import argparse
import json
from pathlib import Path


STATES = 9
SCALE = 1 << 31
STEP_BYTES = 872
DOT_BYTES = 152


class Function:
    def __init__(self, name):
        self.name = name
        self.serial = 0
        self.blocks = []
        self.current = None

    def block(self, tag, keys):
        params = []
        scope = {}
        for key in keys:
            name = "buffer" if tag == "entry" and key == "buf" else self.name + "_" + tag + "_" + key
            params.append({"name": name, "type": "mutbuf" if key == "buf" else "u64"})
            scope[key] = name
        self.current = {"id": tag, "params": params, "ops": []}
        self.blocks.append(self.current)
        return scope

    def op(self, opcode, arguments, kind="u64", attrs=None):
        self.serial += 1
        name = self.name + "_v" + str(self.serial)
        self.current["ops"].append({"op": opcode, "args": arguments,
                                    "out": [] if kind is None else [{"name": name, "type": kind}],
                                    "attrs": {} if attrs is None else attrs})
        return name

    def const(self, value, kind="u64"):
        return self.op("const", [], kind, {"value": value})

    def all(self, values):
        answer = values[0]
        for value in values[1:]:
            answer = self.op("bool.and", [answer, value], "bool")
        return answer

    def total(self, values):
        answer = values[0]
        for value in values[1:]:
            answer = self.op("int.add.checked", [answer, value])
        return answer

    def branch(self, condition, success, arguments, failure, buffer):
        self.current["term"] = {"op": "branch", "cond": condition,
            "then": {"target": success, "args": arguments},
            "else": {"target": failure, "args": [buffer]}}

    def returned(self, code):
        self.current["term"] = {"op": "ret", "values": [self.const(code, "u32")]}

    def load(self, buffer, offset):
        return self.op("buffer.load.u64.le", [buffer, self.const(offset, "usize")])

    def store(self, buffer, offset, value):
        self.op("buffer.store.u64.le", [buffer, self.const(offset, "usize"), value], None)

    def finish(self):
        return {"name": self.name, "params": [{"name": "buffer", "type": "mutbuf"}],
                "returns": ["u32"], "effects": ["read", "write", "trap"],
                "entry": "entry", "blocks": self.blocks}


def kernel(matrix):
    """All arithmetic happens after domain/mass guards, all writes last."""
    f = Function("joint9_step" if matrix else "joint9_dot")
    pkeys = ["p" + str(i) for i in range(STATES)]
    vkeys = (["k" + str(i) + "_" + str(j) for i in range(STATES) for j in range(STATES)]
             if matrix else ["y" + str(i) for i in range(STATES)])
    extent = STEP_BYTES if matrix else DOT_BYTES
    s = f.block("entry", ["buf"])
    length = f.op("buffer.len", [s["buf"]], "usize")
    ok = f.op("compare.eq", [length, f.const(extent, "usize")], "bool")
    f.branch(ok, "p_range", [s["buf"]], "bad_extent", s["buf"])

    s = f.block("p_range", ["buf"])
    scale = f.const(SCALE)
    p = [f.load(s["buf"], 8 * i) for i in range(STATES)]
    ok = f.all([f.op("compare.le", [value, scale], "bool") for value in p])
    f.branch(ok, "p_mass", [s["buf"], *p], "bad_p_range", s["buf"])

    s = f.block("p_mass", ["buf", *pkeys])
    p = [s[key] for key in pkeys]
    ok = f.op("compare.eq", [f.total(p), f.const(SCALE)], "bool")
    f.branch(ok, "value_range", [s["buf"], *p], "bad_p_mass", s["buf"])

    s = f.block("value_range", ["buf", *pkeys])
    p = [s[key] for key in pkeys]
    values = [f.load(s["buf"], 72 + 8 * i) for i in range(len(vkeys))]
    scale = f.const(SCALE)
    ok = f.all([f.op("compare.le", [value, scale], "bool") for value in values])
    next_block = "row_mass" if matrix else "calculate"
    f.branch(ok, next_block, [s["buf"], *p, *values], "bad_value_range", s["buf"])

    if matrix:
        s = f.block("row_mass", ["buf", *pkeys, *vkeys])
        p = [s[key] for key in pkeys]
        values = [s[key] for key in vkeys]
        scale = f.const(SCALE)
        rows = [f.total(values[i * STATES:(i + 1) * STATES]) for i in range(STATES)]
        ok = f.all([f.op("compare.eq", [value, scale], "bool") for value in rows])
        f.branch(ok, "calculate", [s["buf"], *p, *values], "bad_row_mass", s["buf"])

    s = f.block("calculate", ["buf", *pkeys, *vkeys])
    p = [s[key] for key in pkeys]
    values = [s[key] for key in vkeys]
    if matrix:
        numerators = [f.total([f.op("int.mul.checked", [p[i], values[i * STATES + j]])
                              for i in range(STATES)]) for j in range(STATES)]
        scale, shift, mask = f.const(SCALE), f.const(31), f.const(SCALE - 1)
        zero, one = f.const(0), f.const(1)
        floors = [f.op("int.shr.checked", [value, shift]) for value in numerators]
        remainders = [f.op("bit.and", [value, mask]) for value in numerators]
        residual = f.op("int.sub.checked", [scale, f.total(floors)])
        rounded = []
        for j in range(STATES):
            outranking = []
            for k in range(STATES):
                if k == j:
                    continue
                comparison = "compare.ge" if k < j else "compare.gt"
                higher = f.op(comparison, [remainders[k], remainders[j]], "bool")
                outranking.append(f.op("select", [higher, one, zero]))
            rank = f.total(outranking)
            increment = f.op("compare.lt", [rank, residual], "bool")
            correction = f.op("select", [increment, one, zero])
            rounded.append(f.op("int.add.checked", [floors[j], correction]))
        for j, value in enumerate(numerators):
            f.store(s["buf"], 720 + 8 * j, value)
        for j, value in enumerate(rounded):
            f.store(s["buf"], 792 + 8 * j, value)
        f.store(s["buf"], 864, residual)
    else:
        numerator = f.total([f.op("int.mul.checked", [p[i], values[i]]) for i in range(STATES)])
        f.store(s["buf"], 144, numerator)
    f.returned(0)

    failures = [("bad_extent", 2), ("bad_p_range", 3),
                ("bad_p_mass", 4), ("bad_value_range", 5)]
    if matrix:
        failures.append(("bad_row_mass", 6))
    for name, code in failures:
        f.block(name, ["buf"])
        f.returned(code)
    return f.finish()


def source():
    return {"schema": "hepta.hia.program.v9", "module": "hcsn_joint9_q31_v1",
            "functions": [kernel(True), kernel(False)]}


def source_bytes():
    return (json.dumps(source(), sort_keys=True, separators=(",", ":")) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with args.output.open("xb") as output:
        output.write(source_bytes())
