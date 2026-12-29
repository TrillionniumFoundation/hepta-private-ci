"""A second, independently frozen MEM candidate using supported unsigned ops."""
import argparse
import hashlib
import json
from pathlib import Path

from core import Operations, REJECT, SYMBOL


def document():
    e = Operations()
    state, opcode, address, payload = "state", "op", "address", "payload"
    zero, one, two = (e.const(i) for i in (0, 1, 2))
    mask = e.const(65535)
    positive = e.const(4096)
    flag0, flag1 = e.const(1 << 32), e.const(1 << 33)
    m0 = e.op("bit.and", [state, mask])
    m1_scaled = e.op("bit.and", [state, e.const(65535 << 16)])
    legal = [e.cmp("le", state, e.const((1 << 34) - 1))]
    for word, flag, scale in ((m0, flag0, 1), (m1_scaled, flag1, 65536)):
        present = e.op("bit.and", [state, flag])
        legal.append(e.combine("or", [e.cmp("ne", present, zero),
                                       e.cmp("eq", word, zero)]))
        legal.append(e.combine("or", [e.cmp("le", word, e.const(4096 * scale)),
                                       e.cmp("ge", word, e.const(61440 * scale))]))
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
        e.op("int.mul.wrap", [bits, e.const(65536)])]), flag1])
    written = e.op("select", [address_zero, slot0, slot1])
    controlled = e.op("select", [e.cmp("eq", opcode, zero), state, zero])
    result = e.op("select", [admitted,
        e.op("select", [is_write, written, controlled]), e.const(REJECT)])
    signature = [{"name": name, "type": "u64"}
                 for name in (state, opcode, address, payload)]
    return {"schema": "hepta.hia.program.v8",
            "module": "native_memory_refinement_q12_shift_free", "functions": [
                {"name": SYMBOL, "params": signature, "returns": ["u64"],
                 "effects": [], "entry": "entry", "blocks": [
                     {"id": "entry", "params": signature, "ops": e.ops,
                      "term": {"op": "ret", "values": [result]}}]}]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    program = document()
    raw = (json.dumps(program, sort_keys=True, separators=(",", ":")) + "\n").encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    ops = program["functions"][0]["blocks"][0]["ops"]
    print(json.dumps({"source_bytes": len(raw), "source_sha256": hashlib.sha256(raw).hexdigest(),
                      "functions": 1, "blocks": 1, "operations": len(ops),
                      "shifts": [], "effects": [],
                      "opcode_set": sorted({op["op"] for op in ops})}, sort_keys=True))
