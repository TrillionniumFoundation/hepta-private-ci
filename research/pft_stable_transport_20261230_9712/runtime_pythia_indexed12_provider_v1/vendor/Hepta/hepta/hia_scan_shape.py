"""Closed v9 classifier for 128-byte predicate reductions over one readbuf.

This runs after whole-Core verification. Every edge and SSA use must match.
Unknown programs are rejected, never silently lowered to a different kernel.
"""
from dataclasses import dataclass


def need(ok, reason):
    if not ok:
        from .hia_program_native import HIAProgramNativeRejected
        raise HIAProgramNativeRejected("E_HIA_SCAN_SIMD: " + reason)


@dataclass(frozen=True)
class Scan:
    name: str
    extent: int
    equal_byte: int | None  # None means count non-continuation bytes


class Block:
    def __init__(self, block, types):
        self.block = block
        self.pos = 0
        need(set(block) == {"id", "params", "ops", "term"} and
             [p["type"] for p in block["params"]] == types, "block signature")
        self.params = [p["name"] for p in block["params"]]

    def op(self, kind, typ, *args, **attrs):
        need(self.pos < len(self.block["ops"]), "missing " + kind)
        row = self.block["ops"][self.pos]
        self.pos += 1
        need(len(row["out"]) == 1, "single SSA result")
        name = row["out"][0]["name"]
        need(row == {"op": kind, "args": list(args), "attrs": attrs,
                     "out": [{"name": name, "type": typ}]}, "mismatched operation " + kind)
        return name

    def const(self, typ, value):
        return self.op("const", typ, value=value)

    def edge(self, *args):
        return {"target": self.block["id"], "args": list(args)}

    def end(self, op, **fields):
        need(self.pos == len(self.block["ops"]) and self.block["term"] == {"op": op, **fields},
             "unconsumed operation or changed control flow")


def _match(fn, extent):
    need(set(fn) == {"name", "effects", "params", "returns", "entry", "blocks"} and
         fn["effects"] == ["read", "trap"] and fn["returns"] == ["u32"] and
         len(fn["blocks"]) == 6, "pure six-block reduction")
    buf = ["readbuf"]
    state = [*buf, "usize", "u32"]
    entry, batch, word, tail, body, done = (
        Block(b, types) for b, types in zip(fn["blocks"], [buf, state, [*state, "usize"], state, state, ["u32"]]))
    need(fn["params"] == entry.block["params"] and fn["entry"] == entry.block["id"], "entry")
    start = entry.const("usize", 0)
    zero = entry.const("u32", 0)
    entry.end("jump", **batch.edge(entry.params[0], start, zero))

    src, index, total = batch.params
    size = batch.op("buffer.len", "usize", src)
    remaining = batch.op("int.sub.checked", "usize", size, index)
    width = batch.const("usize", 128)
    ready = batch.op("compare.ge", "bool", remaining, width)
    batch.end("branch", cond=ready, then=word.edge(src, index, total, width),
              **{"else": tail.edge(src, index, total)})

    # Resolve the tail first. Its literal must agree with all sixteen word comparisons.
    data, pos, count = tail.params
    size = tail.op("buffer.len", "usize", data)
    more = tail.op("compare.lt", "bool", pos, size)
    tail.end("branch", cond=more, then=body.edge(data, pos, count), **{"else": done.edge(count)})
    memory, offset, current = body.params
    byte = body.op("buffer.load", "u8", memory, offset)
    if len(body.block["ops"]) == 7:
        literal = body.block["ops"][1]["attrs"].get("value")
        need(type(literal) is int and 0 <= literal <= 255, "byte equality literal")
        hit = body.op("compare.eq", "bool", byte, body.const("u8", literal))
    else:
        literal = None
        tag = body.op("bit.and", "u8", byte, body.const("u8", 192))
        hit = body.op("compare.ne", "bool", tag, body.const("u8", 128))
    after = body.op("int.add.checked", "usize", offset, body.const("usize", 1))
    inc = body.op("int.add.wrap", "u32", current, body.const("u32", 1))
    body.end("branch", cond=hit, then=tail.edge(memory, after, inc),
             **{"else": tail.edge(memory, after, current)})
    done.end("ret", values=done.params)

    base, at, acc, stride = word.params
    ones = 0x0101010101010101
    flags = word.const("u64", 128 * ones)
    if literal is not None:
        repeated = word.const("u64", literal * ones)
        low = word.const("u64", 127 * ones)
    seven = word.const("u64", 7)
    bits = word.const("u64", 0)
    for i in range(16):
        address = word.op("int.add.checked", "usize", at, word.const("usize", 8*i))
        value = word.op("buffer.load.u64.le", "u64", base, address)
        if literal is not None:
            mixed = word.op("bit.xor", "u64", value, repeated)
            masked = word.op("bit.and", "u64", mixed, low)
            high = word.op("int.add.wrap", "u64", masked, low)
            miss = word.op("bit.or", "u64", high, mixed)
        else:
            twice = word.op("int.add.wrap", "u64", value, value)
            miss = word.op("bit.and", "u64", value, word.op("bit.not", "u64", twice))
        good = word.op("bit.not", "u64", miss)
        marked = word.op("bit.and", "u64", good, flags)
        delta = word.op("int.shr.checked", "u64", marked, seven)
        bits = word.op("int.add.wrap", "u64", bits, delta)
    product = word.op("int.mul.wrap", "u64", bits, word.const("u64", ones))
    top = word.op("int.shr.checked", "u64", product, word.const("u64", 56))
    delta = word.op("int.cast", "u32", top, mode="wrap")
    new_count = word.op("int.add.wrap", "u32", acc, delta)
    next_at = word.op("int.add.checked", "usize", at, stride)
    word.end("jump", **batch.edge(base, next_at, new_count))
    return Scan(fn["name"], extent, literal)


def witness(scan, isa):
    """Check the local identity for every byte, including either incoming doubling carry."""
    for byte in range(256):
        signed = byte - 256 if byte >= 128 else byte
        for carry in (0, 1):
            if scan.equal_byte is None:
                word = (~(byte & ~(2*byte + carry)) >> 7) & 1
                scalar = (byte & 192) != 128
                vector = not (-64 > signed) if isa == "avx2" else signed > -65
            else:
                mixed = byte ^ scan.equal_byte
                word = (~(((mixed & 127) + 127) | mixed) >> 7) & 1
                scalar = vector = byte == scan.equal_byte
            need(word == scalar == vector, "word, tail and vector predicates differ")
    # At most 16 per Core byte lane. Multiplication by repeated ones forms
    # partial sums of at most 8*16, so there is no carry across byte lanes.
    updates, batches = {"sse2": (2, 127), "avx2": (1, 255), "avx512": (0, 1)}[isa]
    need(16*8 < 256 and updates*batches < 256 and 0 < scan.extent <= 1 << 20,
         "bounded accumulation and address arithmetic")
    return {"symbol": scan.name, "extent": scan.extent, "equal_byte": scan.equal_byte,
            "predicate_cases": 512, "core_lane_max": 16, "core_reduction_max": 128,
            "packed_lane_max": updates*batches, "count_max": scan.extent}


def classify(checked, exports):
    document = checked.as_dict()
    need(set(document) == {"module", "schema", "functions"} and
         document["schema"] == "hepta.hia.program.v9" and checked.structured_bytes is None,
         "standalone v9 Core")
    functions = document["functions"]
    extents = dict(exports)
    need(1 <= len(functions) <= 16 and len(functions) == len(exports) == len(extents) and
         set(extents) == {fn["name"] for fn in functions}, "one explicit readbuf export per function")
    return tuple(_match(fn, extents[fn["name"]]) for fn in functions)
