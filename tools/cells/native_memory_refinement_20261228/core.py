"""Independent unsigned ABI projection of the frozen two-slot Q12 MEM core.

Serialize with Python integers. Never round the Core document through a
binary64 JSON consumer: several constants require all 64 integer bits.
"""
import argparse
import hashlib
import json
from pathlib import Path

SYMBOL = "hmem_step_q12_u64"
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
    state, opcode, address, payload = "state", "op", "address", "payload"
    zero, one, two = (e.const(i) for i in (0, 1, 2))
    mask, shift = e.const(65535), e.const(16)
    positive, negative = e.const(4096), e.const(61440)
    flag0, flag1 = e.const(1 << 32), e.const(1 << 33)
    m0 = e.op("bit.and", [state, mask])
    m1 = e.op("bit.and", [e.op("int.shr.checked", [state, shift]), mask])
    legal = [e.cmp("le", state, e.const((1 << 34) - 1))]
    for word, flag in ((m0, flag0), (m1, flag1)):
        present = e.op("bit.and", [state, flag])
        legal.append(e.combine("or", [e.cmp("ne", present, zero),
                                       e.cmp("eq", word, zero)]))
        legal.append(e.combine("or", [e.cmp("le", word, positive),
                                       e.cmp("ge", word, negative)]))
    address_zero = e.cmp("eq", address, zero)
    control_valid = e.combine("and", [address_zero, e.cmp("eq", payload, zero)])
    payload_valid = e.combine("or", [e.cmp("le", payload, positive),
                                      e.cmp("ge", payload, e.const((1 << 64) - 4096))])
    write_valid = e.combine("and", [e.cmp("le", address, one), payload_valid])
    is_write = e.cmp("eq", opcode, one)
    selected_valid = e.op("select", [is_write, write_valid, control_valid], "bool")
    legal.extend([e.cmp("le", opcode, two), selected_valid])
    admitted = e.combine("and", legal)
    bits = e.op("bit.and", [payload, mask])
    slot0 = e.op("bit.or", [e.op("bit.or", [
        e.op("bit.and", [state, e.const(REJECT ^ 65535)]), bits]), flag0])
    slot1 = e.op("bit.or", [e.op("bit.or", [
        e.op("bit.and", [state, e.const(REJECT ^ (65535 << 16))]),
        e.op("int.shl.checked", [bits, shift])]), flag1])
    written = e.op("select", [address_zero, slot0, slot1])
    controlled = e.op("select", [e.cmp("eq", opcode, zero), state, zero])
    result = e.op("select", [admitted,
        e.op("select", [is_write, written, controlled]), e.const(REJECT)])
    signature = [{"name": name, "type": "u64"}
                 for name in (state, opcode, address, payload)]
    function = {"name": SYMBOL, "params": signature, "returns": ["u64"],
                "effects": ["trap"], "entry": "entry", "blocks": [
                    {"id": "entry", "params": signature, "ops": e.ops,
                     "term": {"op": "ret", "values": [result]}}]}
    return {"schema": "hepta.hia.program.v8",
            "module": "native_memory_refinement_q12", "functions": [function]}


def write_document(path):
    program = document()
    raw = (json.dumps(program, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path.write_bytes(raw)
    blocks = program["functions"][0]["blocks"]
    return {"source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_bytes": len(raw), "functions": 1, "blocks": len(blocks),
            "operations": sum(len(block["ops"]) for block in blocks),
            "payload_abi": "u64; reinterpret the original i64 register bits",
            "shifts": [16], "source_path": str(path)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    print(json.dumps(write_document(parser.parse_args().output), sort_keys=True))
