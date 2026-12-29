"""Exact unsigned readout of the frozen seven-parameter memory model.

Serialize with Python integers. Never round the Core document through a
binary64 JSON consumer: several constants require all 64 integer bits.
"""
import argparse
import hashlib
import json
from pathlib import Path

SYMBOL = "hmem_readout_q51_u64"
REJECT = (1 << 64) - 1


class Operations:
    def __init__(self):
        self.ops = []
        self.constants = {}

    def op(self, opcode, arguments, kind="u64", attrs=None):
        name = "v" + str(len(self.ops))
        self.ops.append({"op": opcode, "args": arguments,
                         "out": [{"name": name, "type": kind}],
                         "attrs": {} if attrs is None else attrs})
        return name

    def const(self, value):
        if value not in self.constants:
            self.constants[value] = self.op("const", [], attrs={"value": value})
        return self.constants[value]

    def cmp(self, relation, left, right):
        return self.op("compare." + relation, [left, right], "bool")

    def combine(self, relation, values):
        result = values[0]
        for value in values[1:]:
            result = self.op("bool." + relation, [result, value], "bool")
        return result


def document():
    e = Operations()
    state, address = "state", "address"
    zero = e.const(0)
    legal = [e.cmp("le", state, e.const((1 << 34) - 1)),
             e.cmp("le", address, e.const(1))]
    words, negative = [], []
    for slot, scale in ((0, 1), (1, 65536)):
        word = e.op("bit.and", [state, e.const(65535 * scale)])
        present = e.op("bit.and", [state, e.const(1 << (32 + slot))])
        sign = e.cmp("ge", word, e.const(61440 * scale))
        legal.append(e.combine("or", [e.cmp("ne", present, zero),
                                       e.cmp("eq", word, zero)]))
        legal.append(e.combine("or", [e.cmp("le", word, e.const(4096 * scale)), sign]))
        words.append(word)
        negative.append(sign)
    encoded = []
    weights = (9015750, 8992902)
    fixed = e.const((1 << 55) + 16617873 * 65536)
    for slot, coefficient in ((0, weights[0] * 65536), (1, weights[1])):
        product = e.op("int.mul.wrap", [words[slot], e.const(coefficient)])
        correction = e.op("select", [negative[slot], e.const(weights[slot] * (1 << 32)), zero])
        signed_product = e.op("int.sub.wrap", [product, correction])
        encoded.append(e.op("int.add.wrap", [fixed, signed_product]))
    chosen = e.op("select", [e.cmp("eq", address, zero), *encoded])
    result = e.op("select", [e.combine("and", legal), chosen, e.const(REJECT)])
    params = [dict(name=x, type="u64") for x in (state, address)]
    return dict(schema="hepta.hia.program.v8", module="native_memory_readout_q51",
        functions=[dict(name=SYMBOL, params=params, returns=["u64"], effects=[],
            entry="entry", blocks=[dict(id="entry", params=params, ops=e.ops,
                                        term=dict(op="ret", values=[result]))])])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    core = document()
    raw = (json.dumps(core, sort_keys=True, separators=(",", ":")) + "\n").encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps(dict(source_bytes=len(raw), source_sha256=hashlib.sha256(raw).hexdigest(),
                         operations=len(core["functions"][0]["blocks"][0]["ops"]))))

