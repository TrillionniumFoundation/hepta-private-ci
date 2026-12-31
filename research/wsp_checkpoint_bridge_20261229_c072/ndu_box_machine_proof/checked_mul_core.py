"""NDU-only independent Core extension; never rewrites the checked Core.

The inherited theory is pinned separately. The reference method is copied
verbatim from its pinned source except the explicit checked-u64-MUL branch.
No solver import, query, producer, or native call occurs at module import.
"""
from hepta.hia_safe_core import (
    _Theory, SafeCoreRejected, WORD_MEMORY, require, verify_program,
)

CORE_SHA256 = "a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9"
ADMITTED_OPERATIONS = frozenset({
    "const", "compare.gt", "compare.le", "bool.and",
    "int.sub.checked", "int.mul.checked", "int.add.checked",
})


def admit_subject(document):
    checked = verify_program(document)
    require(checked.sha256 == CORE_SHA256, "not the frozen NDU primitive Core")
    require(checked.structured_bytes is None, "structured Core is not admitted")
    doc = checked.as_dict()
    require(doc["schema"] == "hepta.hia.program.v8", "wrong primitive schema")
    require(len(doc["functions"]) == 1, "exactly one function required")
    fn = doc["functions"][0]
    require(fn["name"] == "ndu_box_monotonicity" and fn["returns"] == ["u64"],
            "wrong entry or result type")
    require(fn["params"] == [{"name": n, "type": "u64"}
                            for n in ("n", "b", "d", "m", "delta")],
            "exactly five raw u64 ABI words required")
    require(fn["effects"] == ["trap"] and fn["entry"] == "entry",
            "unexpected effect or entry")
    blocks = {b["id"]: b for b in fn["blocks"]}
    require(set(blocks) == {"entry", "calculate", "invalid", "pass", "fail"},
            "unexpected block inventory")
    ops = [op for b in blocks.values() for op in b["ops"]]
    require(len(ops) == 37 and sum(o["op"] == "int.mul.checked" for o in ops) == 12,
            "unexpected operation inventory")
    require(all(o["op"] in ADMITTED_OPERATIONS for o in ops),
            "operation outside the NDU-only profile")
    types = [p["type"] for b in blocks.values() for p in b["params"]]
    types += [p["type"] for o in ops for p in o["out"]]
    require(all(t in ("u64", "bool") for t in types), "non-scalar type")
    visiting, done = set(), set()

    def visit(name):
        require(name not in visiting, "cycles are not admitted")
        if name in done:
            return
        visiting.add(name)
        term = blocks[name]["term"]
        require(term["op"] in ("branch", "ret"), "unexpected terminator")
        if term["op"] == "branch":
            visit(term["then"]["target"])
            visit(term["else"]["target"])
        visiting.remove(name)
        done.add(name)

    for name in blocks:
        visit(name)
    return checked, fn, blocks


class CheckedMulTheory(_Theory):
    def reference(self, fn, blocks, extent):
        z = self.z
        outcomes, path = [], z.BoolVal(True, ctx=self.ctx)

        def outcome(kind, path, memory, value=None):
            outcomes.append(dict(kind=kind, path=z.simplify(path), memory=memory,
                                 value=self.bv(0) if value is None else value))

        if self.loan is not None:
            pointer, length, typ = self.loan
            for code, bad in ((1, z.UGT(length, extent)), (2, z.And(length != 0, pointer == 0)),
                              (3, z.And(length != 0, z.ULT(pointer + length, pointer)))):
                outcome("return", z.And(path, bad), self.memory, self.bv(code << 32))
                path = z.simplify(z.And(path, z.Not(bad)))
        pending = [(fn["entry"], dict(self.inputs), self.memory, path)]
        paths = 0
        while pending:
            ident, env, memory, path = pending.pop()
            self.check_time()
            paths += 1
            require(paths <= 1024, "Core path budget exceeded")
            block = blocks[ident]
            types = {p["name"]: p["type"] for p in block["params"]}
            for operation in block["ops"]:
                self.check_time()
                name, attrs = operation["op"], operation["attrs"]
                args = [env[p] for p in operation["args"]]
                out = operation["out"]
                typ = out[0]["type"] if out else None
                value, trap = None, None
                if name == "const":
                    value = self.bv(int(attrs["value"]))
                elif name.startswith("int.add.") or name.startswith("int.sub."):
                    a, b = args
                    value = self.normalized(a + b if name.startswith("int.add.") else a - b, typ)
                    if name.endswith("checked"):
                        trap = z.ULT(value, a) if name.startswith("int.add.") else z.ULT(a, b)
                elif name == "int.mul.checked":
                    require(typ == "u64", "checked MUL extension is u64 only")
                    full = z.ZeroExt(64, args[0]) * z.ZeroExt(64, args[1])
                    value = z.Extract(63, 0, full)
                    trap = z.Extract(127, 64, full) != 0
                elif name == "int.mul.wrap":
                    value = self.normalized(args[0] * args[1], typ)
                elif name in ("bit.and", "bool.and", "bit.or", "bool.or", "bit.xor"):
                    a, b = args
                    value = a & b if name.endswith("and") else a | b if name.endswith("or") and name != "bit.xor" else a ^ b
                elif name in ("bit.not", "bool.not"):
                    value = self.normalized(~args[0], typ)
                elif name == "int.cast":
                    value = self.normalized(args[0], typ)
                    if attrs["mode"] == "checked":
                        # Normalized unsigned inputs must fit the target before
                        # narrowing. Equal-width and widening casts never fail.
                        trap = z.UGT(args[0], self.bv((1 << self.widths[typ]) - 1))
                elif name.startswith("compare."):
                    a, b = args
                    relation = {"eq": lambda: a == b, "ne": lambda: a != b, "lt": lambda: z.ULT(a, b),
                                "le": lambda: z.ULE(a, b), "gt": lambda: z.UGT(a, b), "ge": lambda: z.UGE(a, b)}[name.split(".")[1]]()
                    value = z.If(relation, self.bv(1), self.bv(0))
                elif name == "select":
                    value = z.If(args[0] != 0, args[1], args[2])
                elif name == "buffer.len":
                    value = args[0][1]
                elif name in WORD_MEMORY:
                    pointer, length, permission = args[0]
                    index = args[1]
                    write, order = WORD_MEMORY[name]
                    # Never validate an access by computing index + 8 in a
                    # wrapping word.  The entire range is admitted before any
                    # byte is read or written, including an unaligned access.
                    trap = z.Or(z.UGT(index, length), z.ULT(length - index, self.bv(8)))
                    outcome("abort", z.And(path, trap), memory)
                    path = z.simplify(z.And(path, z.Not(trap)))
                    trap = None
                    if write:
                        require(permission == "mutbuf", "reference cannot write a read-only loan")
                        for byte in range(8):
                            shift = byte if order == "little" else 7 - byte
                            memory = z.Store(memory, pointer + index + self.bv(byte),
                                             z.Extract(8 * shift + 7, 8 * shift, args[2]))
                    else:
                        values = [z.Select(memory, pointer + index + self.bv(byte)) for byte in range(8)]
                        value = z.Concat(*(reversed(values) if order == "little" else values))
                elif name in ("buffer.load", "buffer.store"):
                    pointer, length, permission = args[0]
                    index = args[1]
                    trap = z.UGE(index, length)
                    outcome("abort", z.And(path, trap), memory)
                    path = z.simplify(z.And(path, z.Not(trap)))
                    trap = None
                    if name == "buffer.load":
                        value = z.ZeroExt(56, z.Select(memory, pointer + index))
                    else:
                        require(permission == "mutbuf", "reference cannot write a read-only loan")
                        memory = z.Store(memory, pointer + index, z.Extract(7, 0, args[2]))
                else:
                    raise SafeCoreRejected("missing independent Core semantics")
                if trap is not None:
                    outcome("abort", z.And(path, trap), memory)
                    path = z.simplify(z.And(path, z.Not(trap)))
                if out:
                    require(len(out) == 1 and value is not None, "unsupported Core result shape")
                    env[out[0]["name"]], types[out[0]["name"]] = z.simplify(value), typ
            term = block["term"]
            if term["op"] == "ret":
                outcome("return", path, memory, env[term["values"][0]])
            elif term["op"] == "trap":
                outcome("abort", path, memory)
            else:
                edges = [(term, path)] if term["op"] == "jump" else [
                    (term["then"], z.And(path, env[term["cond"]] != 0)),
                    (term["else"], z.And(path, env[term["cond"]] == 0))]
                for edge, guard in edges:
                    values = [env[name] for name in edge["args"]]
                    incoming = {p["name"]: value for p, value in zip(blocks[edge["target"]]["params"], values)}
                    pending.append((edge["target"], incoming, memory, z.simplify(guard)))
        return outcomes
