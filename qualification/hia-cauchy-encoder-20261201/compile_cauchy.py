"""Exact integer Cauchy lowering for admitted canonical pixel-Q24 inputs."""
from byte_abi import Block, conjunction, function, store_i64

D, CENTERS, Q, MAX_BATCH, EXTENT = 64, 64, 1 << 24, 64, 65536
PROFILE = "hepta.hia.agent.borrowed-byte-snapshots.v1"
EXPORTS = (("encode_batch", EXTENT),)
SIGNATURES = {"encode_batch": {"params": ["readbuf", "readbuf", "mutbuf", "i64", "usize"],
    "returns": ["u32"], "abi": PROFILE, "max_buffer_bytes": EXTENT}}


def program():
    buffers = [("centers", "readbuf"), ("pixels", "readbuf"), ("output", "mutbuf")]
    carried = buffers + [("scale", "i64"), ("total", "usize"), ("at", "usize")]
    inner_fields = carried + [("center_base", "usize"), ("input_base", "usize"),
        ("column", "usize"), ("distance", "i64")]
    entry = Block("entry", buffers + [("scale", "i64"), ("count", "usize")])
    count, scale = entry.v["count"], entry.v["scale"]
    input_bytes = entry.op("int.mul.checked", [count, entry.const(D)], "usize")
    output_bytes = entry.op("int.mul.checked", [count, entry.const(CENTERS * 8)], "usize")
    checks = [entry.op("compare.ge", [count, entry.const(1)], "bool"),
        entry.op("compare.le", [count, entry.const(MAX_BATCH)], "bool"),
        entry.op("compare.ge", [scale, entry.const(1, "i64")], "bool"),
        entry.op("compare.le", [scale, entry.const(16384, "i64")], "bool")]
    for name, size in (("centers", entry.const(CENTERS * D)), ("pixels", input_bytes),
                       ("output", output_bytes)):
        length = entry.op("buffer.len", [entry.v[name]], "usize")
        checks.append(entry.op("compare.eq", [length, size], "bool"))
    total = entry.op("int.mul.checked", [count, entry.const(CENTERS)], "usize")
    entry.branch(conjunction(entry, checks), "outer",
        entry.values(buffers) + [scale, total, entry.const(0)])

    outer = Block("outer", carried)
    outer.branch(outer.op("compare.lt", [outer.v["at"], outer.v["total"]], "bool"),
        "start", outer.values(carried), "done", ())
    start = Block("start", carried)
    center = start.op("int.rem.checked", [start.v["at"], start.const(CENTERS)], "usize")
    sample = start.op("int.div.checked", [start.v["at"], start.const(CENTERS)], "usize")
    cb = start.op("int.mul.checked", [center, start.const(D)], "usize")
    xb = start.op("int.mul.checked", [sample, start.const(D)], "usize")
    start.jump("inner", start.values(carried) + [cb, xb, start.const(0), start.const(0, "i64")])

    inner = Block("inner", inner_fields)
    inner.branch(inner.op("compare.lt", [inner.v["column"], inner.const(D)], "bool"),
        "term", inner.values(inner_fields), "finish", inner.values(carried) + [inner.v["distance"]])
    term = Block("term", inner_fields)
    xi = term.op("int.add.checked", [term.v["input_base"], term.v["column"]], "usize")
    ci = term.op("int.add.checked", [term.v["center_base"], term.v["column"]], "usize")
    pixel = term.op("buffer.load", [term.v["pixels"], xi], "u8")
    center = term.op("buffer.load", [term.v["centers"], ci], "u8")
    valid = conjunction(term, [term.op("compare.le", [v, term.const(16, "u8")], "bool")
        for v in (pixel, center)])
    x = term.op("int.cast", [pixel], "i64", mode="wrap")
    c = term.op("int.cast", [center], "i64", mode="wrap")
    delta = term.op("int.sub.checked", [x, c], "i64")
    square = term.op("int.mul.checked", [delta, delta], "i64")
    distance = term.op("int.add.checked", [term.v["distance"], square], "i64")
    column = term.op("int.add.checked", [term.v["column"], term.const(1)], "usize")
    term.branch(valid, "inner", term.values(carried) +
        [term.v["center_base"], term.v["input_base"], column, distance])

    finish = Block("finish", carried + [("distance", "i64")])
    numerator = finish.op("int.mul.checked", [finish.const(Q, "i64"), finish.v["scale"]], "i64")
    denominator = finish.op("int.add.checked", [finish.v["scale"], finish.v["distance"]], "i64")
    value = finish.op("int.div.checked", [numerator, denominator], "i64")
    bounded = conjunction(finish, [
        finish.op("compare.ge", [value, finish.const(0, "i64")], "bool"),
        finish.op("compare.le", [value, finish.const(Q, "i64")], "bool")])
    finish.branch(bounded, "write", finish.values(carried) + [value])
    write = Block("write", carried + [("value", "i64")])
    offset = write.op("int.mul.checked", [write.v["at"], write.const(8)], "usize")
    write.op("call", [write.v["output"], offset, write.v["value"]], function="store_i64")
    at = write.op("int.add.checked", [write.v["at"], write.const(1)], "usize")
    write.jump("outer", write.values(buffers) + [write.v["scale"], write.v["total"], at])
    done, refuse = Block("done"), Block("refuse")
    done.ret(done.const(0, "u32"))
    refuse.term = {"op": "trap", "code": "bounds"}
    encode = function("encode_batch", ["u32"], ["read", "write", "trap"],
        [entry, outer, start, inner, term, finish, write, done, refuse])
    return {"schema": "hepta.hia.program.v8", "module": "canonical_pixel_cauchy64",
        "functions": [store_i64(), encode]}

