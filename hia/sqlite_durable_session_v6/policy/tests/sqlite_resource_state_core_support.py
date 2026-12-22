"""Test-only evaluator and static checks for this candidate's tiny Core subset.

This is not Hepta admission, a compiler, a foreign ABI, or native acceptance.
It executes only supplied pure policy operations on in-memory test byte arrays.
"""
from __future__ import annotations

import struct

INTEGER_TYPES = {"u64", "u32", "usize"}
LOANS = {"readbuf", "mutbuf"}
COMPARISONS = {"compare.eq", "compare.ne", "compare.lt", "compare.le", "compare.gt", "compare.ge"}
ALLOWED = {"const", "buffer.len", "buffer.load.u64.le", "buffer.store.u64.le",
           "bool.and", "bool.or", "int.add.checked", "int.sub.checked", "select", "call"} | COMPARISONS

def inspect_core(document):
    assert set(document) == {"schema", "module", "functions"}
    assert document["schema"] == "hepta.hia.program.v9"
    functions = {fn["name"]: fn for fn in document["functions"]}
    assert len(functions) == len(document["functions"])
    opcode_counts = {}
    block_count = 0
    for fn in functions.values():
        blocks = {block["id"]: block for block in fn["blocks"]}
        assert len(blocks) == len(fn["blocks"])
        assert fn["params"] == blocks[fn["entry"]]["params"]
        globally_defined = set()
        block_count += len(blocks)
        reachable = {fn["entry"]}
        edges = {}
        for block in blocks.values():
            types = {}
            for value in block["params"]:
                assert value["name"] not in globally_defined
                globally_defined.add(value["name"])
                types[value["name"]] = value["type"]
            for op in block["ops"]:
                opcode = op["op"]
                assert opcode in ALLOWED
                opcode_counts[opcode] = opcode_counts.get(opcode, 0) + 1
                actual = [types[name] for name in op["args"]]
                outputs = [value["type"] for value in op["out"]]
                if opcode == "const":
                    assert actual == [] and len(outputs) == 1 and set(op["attrs"]) == {"value"}
                    value = op["attrs"]["value"]
                    assert ((outputs[0] == "bool" and type(value) is bool) or
                            (outputs[0] in INTEGER_TYPES and type(value) is int and
                             0 <= value < (1 << (32 if outputs[0] == "u32" else 64))))
                elif opcode == "call":
                    assert set(op["attrs"]) == {"function"}
                    callee = functions[op["attrs"]["function"]]
                    assert actual == [p["type"] for p in callee["params"]]
                    assert outputs == callee["returns"]
                    assert set(callee["effects"]) <= set(fn["effects"])
                else:
                    assert op["attrs"] == {}
                    if opcode == "buffer.len":
                        assert len(actual) == 1 and actual[0] in LOANS and outputs == ["usize"]
                    elif opcode == "buffer.load.u64.le":
                        assert len(actual) == 2 and actual[0] in LOANS and actual[1] == "usize" and outputs == ["u64"]
                    elif opcode == "buffer.store.u64.le":
                        assert actual == ["mutbuf", "usize", "u64"] and outputs == []
                    elif opcode in COMPARISONS:
                        assert len(actual) == 2 and actual[0] == actual[1] and actual[0] in INTEGER_TYPES
                        assert outputs == ["bool"]
                    elif opcode in ("bool.and", "bool.or"):
                        assert actual == ["bool", "bool"] and outputs == ["bool"]
                    elif opcode in ("int.add.checked", "int.sub.checked"):
                        assert actual == ["u64", "u64"] and outputs == ["u64"]
                    elif opcode == "select":
                        assert actual == ["bool", "u64", "u64"] and outputs == ["u64"]
                for out in op["out"]:
                    assert out["name"] not in globally_defined
                    globally_defined.add(out["name"])
                    types[out["name"]] = out["type"]
            term = block["term"]
            outgoing = []
            if term["op"] == "ret":
                assert [types[x] for x in term["values"]] == fn["returns"]
            elif term["op"] == "jump":
                outgoing = [{"target": term["target"], "args": term["args"]}]
            else:
                assert term["op"] == "branch" and types[term["cond"]] == "bool"
                outgoing = [term["then"], term["else"]]
            for edge in outgoing:
                assert [types[x] for x in edge["args"]] == [p["type"] for p in blocks[edge["target"]]["params"]]
            edges[block["id"]] = [edge["target"] for edge in outgoing]
        changed = True
        while changed:
            following = reachable | {target for source in reachable for target in edges[source]}
            changed = following != reachable
            reachable = following
        assert reachable == set(blocks)
    return {"functions": len(functions), "blocks": block_count, "opcode_counts": opcode_counts,
            "qualification": "candidate-only shape/type checks, not the Hepta verifier"}

class PureCore:
    def __init__(self, document):
        self.functions = {fn["name"]: fn for fn in document["functions"]}
        self.inspection = inspect_core(document)

    def invoke(self, data, capacity=160, suffix=17, workspace=31):
        source = bytes(data)
        output = bytearray([0xA5] * (capacity + suffix))
        work = bytearray([0x5A] * workspace)
        budget = [100000]
        result = self.call("sqlite_resource_state",
                           (memoryview(source), memoryview(output)[:capacity], memoryview(work)), budget, 0)
        assert work == bytes([0x5A] * workspace)
        assert source == bytes(data)
        return result[0], bytes(output), bytes(work)

    def call(self, name, args, budget, depth):
        assert depth < 32
        fn = self.functions[name]
        blocks = {b["id"]: b for b in fn["blocks"]}
        block = blocks[fn["entry"]]
        current = tuple(args)
        while True:
            env = {p["name"]: value for p, value in zip(block["params"], current, strict=True)}
            for op in block["ops"]:
                budget[0] -= 1
                assert budget[0] >= 0
                values = [env[n] for n in op["args"]]
                code = op["op"]
                if code == "const":
                    results = (op["attrs"]["value"],)
                elif code == "buffer.len":
                    results = (len(values[0]),)
                elif code == "buffer.load.u64.le":
                    assert values[1] + 8 <= len(values[0])
                    results = (struct.unpack_from("<Q", values[0], values[1])[0],)
                elif code == "buffer.store.u64.le":
                    assert not values[0].readonly and values[1] + 8 <= len(values[0])
                    struct.pack_into("<Q", values[0], values[1], values[2])
                    results = ()
                elif code == "call":
                    results = self.call(op["attrs"]["function"], values, budget, depth + 1)
                elif code == "bool.and":
                    results = (values[0] and values[1],)
                elif code == "bool.or":
                    results = (values[0] or values[1],)
                elif code in ("int.add.checked", "int.sub.checked"):
                    value = values[0] + values[1] if code == "int.add.checked" else values[0] - values[1]
                    assert 0 <= value < 1 << 64
                    results = (value,)
                elif code == "select":
                    results = (values[1] if values[0] else values[2],)
                elif code in COMPARISONS:
                    a, b = values
                    results = ({
                        "compare.eq": a == b, "compare.ne": a != b,
                        "compare.lt": a < b, "compare.le": a <= b,
                        "compare.gt": a > b, "compare.ge": a >= b,
                    }[code],)
                else:
                    raise AssertionError(code)
                assert len(results) == len(op["out"])
                env.update((out["name"], result) for out, result in zip(op["out"], results, strict=True))
            term = block["term"]
            if term["op"] == "ret":
                return tuple(env[name] for name in term["values"])
            if term["op"] == "jump":
                edge = term
            else:
                edge = term["then"] if env[term["cond"]] else term["else"]
            current = tuple(env[name] for name in edge["args"])
            block = blocks[edge["target"]]

