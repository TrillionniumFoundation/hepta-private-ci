"""Generate the bounded HIA sparse F/G delay-weight kernel."""
from pathlib import Path
from tools.hcsn.numeric_belief_native_20261231.build_bayes_q30 import Function, vals
from tools.hcsn.exact_integer_projection_20261231.build import word_load, word_store


def pos(f, base, index, width):
    return f.calc("add", f.const("usize", base),
                  f.calc("mul", index, f.const("usize", width), "usize"), "usize")


def load(f, v, which, at):
    return f.call("load32rw" if which == "s" else "load32ro", "u32",
                  v[which], f.const("usize", at))


def load64(f, v, which, at):
    lo = f.cast("u64", load(f, v, which, at))
    hi = f.cast("u64", load(f, v, which, at + 4))
    return f.calc("add", lo, f.calc("shl", hi, f.const("u64", 32)))


def record_value(f, index, channels, width):
    row = f.calc("div", index, channels, "usize")
    col = f.calc("sub", index, f.calc("mul", row, channels, "usize"), "usize")
    start = f.calc("add", f.const("usize", 96), f.calc("mul", row, width, "usize"), "usize")
    return f.calc("add", start, f.calc("mul", col, f.const("usize", 4), "usize"), "usize")


def kernel():
    f = Function("clock_memory_ingest", "c:readbuf x:readbuf s:mutbuf", "u32", "read,write,trap")
    v = f.args
    sizes = [f.op("usize", "buffer.len", v[k]) for k in ("c", "x", "s")]
    f.branch(f.all(*(f.cmp("ge", size, f.const("usize", minimum))
                     for size, minimum in zip(sizes, (128, 128, 96)))),
             "header", vals(v, "c x s") + sizes, "error10")
    v = f.block("header", "c:readbuf x:readbuf s:mutbuf cn:usize xn:usize sn:usize")
    slots, channels = [load(f, v, "c", at) for at in (8, 12)]
    valid = [f.cmp("eq", load(f, v, k, 0), f.const("u32", int.from_bytes(m, "little")))
             for k, m in (("c", b"MCV1"), ("x", b"MIV1"), ("s", b"MSV1"))]
    valid += [f.cmp("eq", load(f, v, k, 4), f.const("u32", 1)) for k in ("c", "x", "s")]
    valid += [f.cmp("ge", slots, f.const("u32", 2)), f.cmp("le", slots, f.const("u32", 33)),
              f.cmp("ge", channels, f.const("u32", 1)), f.cmp("le", channels, f.const("u32", 8))]
    f.branch(f.all(*valid), "extent", vals(v, "c x s") +
             [f.cast("usize", slots), f.cast("usize", channels)] + vals(v, "cn xn sn"), "error10")
    base_fields = "c:readbuf x:readbuf s:mutbuf slots:usize channels:usize"
    base_names = "c x s slots channels"
    v = f.block("extent", base_fields + " cn:usize xn:usize sn:usize")
    n = f.calc("mul", v["slots"], v["channels"], "usize")
    r = f.calc("add", f.calc("mul", v["channels"], f.const("usize", 4), "usize"),
               f.const("usize", 32), "usize")
    cn = pos(f, 128, n, 16)
    xn = f.calc("add", f.const("usize", 128), r, "usize")
    sn = f.calc("add", f.const("usize", 96), f.calc("mul", v["slots"], r, "usize"), "usize")
    count = f.cast("usize", load(f, v, "s", 16))
    valid = [f.cmp("eq", v[key], expected) for key, expected in (("cn", cn), ("xn", xn), ("sn", sn))]
    valid += [f.cmp("eq", f.cast("usize", load(f, v, "c", at)), expected)
              for at, expected in ((16, n), (20, r), (24, cn), (28, sn), (104, xn), (108, n))]
    valid += [f.cmp("eq", f.cast("usize", load(f, v, "s", 8)), v["slots"]),
              f.cmp("eq", f.cast("usize", load(f, v, "s", 12)), v["channels"]),
              f.cmp("eq", f.cast("usize", load(f, v, "x", 8)), v["channels"]),
              f.cmp("le", count, v["slots"])]
    valid += [f.cmp("gt", load(f, v, "c", at), f.const("u32", 0)) for at in (96, 100)]
    for which, offsets in (("c", (112, 116, 120, 124)), ("s", (20,)),
                           ("x", (12, 28, 40, 44, 112, 116, 120, 124))):
        valid += [f.cmp("eq", load(f, v, which, at), f.const("u32", 0)) for at in offsets]
    fields = base_fields + " n:usize r:usize count:usize"
    names = base_names + " n r count"
    f.branch(f.all(*valid), "tags", vals(v, base_names) +
             [n, r, count, f.const("usize", 0)], "error10")
    v = f.block("tags", fields + " i:usize")
    f.branch(f.cmp("lt", v["i"], f.const("usize", 64)), "tag_byte", vals(v, names + " i"),
             "clock", vals(v, names))
    v = f.block("tag_byte", fields + " i:usize")
    cp = pos(f, 32, v["i"], 1)
    xp = pos(f, 48, v["i"], 1)
    a = f.op("u8", "buffer.load", v["c"], cp)
    b = f.op("u8", "buffer.load", v["s"], cp)
    d = f.op("u8", "buffer.load", v["x"], xp)
    f.branch(f.all(f.cmp("eq", a, b), f.cmp("eq", a, d)), "tags",
             vals(v, names) + [f.calc("add", v["i"], f.const("usize", 1), "usize")], "error10")
    v = f.block("clock", fields)
    old, tick, expected = [load64(f, v, which, at)
                           for which, at in (("s", 24), ("x", 16), ("x", 32))]
    valid = f.all(f.cmp("eq", old, expected),
                  f.cmp("eq", f.cast("usize", load(f, v, "x", 24)), v["count"]),
                  f.cmp("le", tick, f.const("u64", 2**63 - 1)))
    f.branch(valid, "clock_kind", vals(v, names) + [old, tick], "error13")
    v = f.block("clock_kind", fields + " old:u64 tick:u64")
    f.branch(f.cmp("eq", v["count"], f.const("usize", 0)), "clock_empty",
             vals(v, names + " old tick"), "clock_existing", vals(v, names + " old tick"))
    full_fields = fields + " tick:u64"
    full_names = names + " tick"
    v = f.block("clock_empty", fields + " old:u64 tick:u64")
    f.branch(f.cmp("eq", v["old"], f.const("u64", 0)), "unused",
             vals(v, full_names) + [f.calc("mul", v["count"], v["r"], "usize")], "error10")
    v = f.block("clock_existing", fields + " old:u64 tick:u64")
    oldest_age = f.cast("u64", f.calc("sub", v["count"], f.const("usize", 1), "usize"))
    valid = f.all(f.cmp("ge", v["old"], oldest_age),
                  f.cmp("lt", v["old"], f.const("u64", 2**63 - 1)))
    f.branch(valid, "clock_next", vals(v, names + " old tick"), "error13")
    v = f.block("clock_next", fields + " old:u64 tick:u64")
    next_tick = f.calc("add", v["old"], f.const("u64", 1))
    f.branch(f.cmp("eq", v["tick"], next_tick), "unused",
             vals(v, full_names) + [f.calc("mul", v["count"], v["r"], "usize")], "error13")
    v = f.block("unused", full_fields + " i:usize")
    end = f.calc("mul", v["slots"], v["r"], "usize")
    f.branch(f.cmp("lt", v["i"], end), "unused_byte", vals(v, full_names + " i"),
             "parameters", vals(v, full_names) + [f.const("usize", 0)])
    v = f.block("unused_byte", full_fields + " i:usize")
    byte = f.op("u8", "buffer.load", v["s"], pos(f, 96, v["i"], 1))
    f.branch(f.cmp("eq", byte, f.const("u8", 0)), "unused",
             vals(v, full_names) + [f.calc("add", v["i"], f.const("usize", 1), "usize")], "error10")
    v = f.block("parameters", full_fields + " i:usize")
    f.branch(f.cmp("lt", v["i"], v["n"]), "parameter_kind", vals(v, full_names + " i"),
             "values", vals(v, full_names) + [v["n"]])
    v = f.block("parameter_kind", full_fields + " i:usize")
    f.branch(f.cmp("lt", v["i"], v["channels"]), "input_parameter", vals(v, full_names + " i"),
             "state_parameter", vals(v, full_names + " i"))
    v = f.block("input_parameter", full_fields + " i:usize")
    f.jump("check_parameter", vals(v, full_names + " i") + [v["i"], f.const("u32", 1)])
    v = f.block("state_parameter", full_fields + " i:usize")
    source = f.calc("sub", v["i"], v["channels"], "usize")
    f.jump("check_parameter", vals(v, full_names + " i") + [source, f.const("u32", 0)])
    v = f.block("check_parameter", full_fields + " i:usize source:usize selector:u32")
    p = pos(f, 128, v["i"], 16)
    words = [f.call("load32ro", "u32", v["c"],
                   f.calc("add", p, f.const("usize", 4*k), "usize")) for k in range(4)]
    valid = f.all(f.cmp("eq", f.cast("usize", words[0]), v["i"]),
                  f.cmp("eq", f.cast("usize", words[1]), v["source"]),
                  f.cmp("eq", words[2], v["selector"]),
                  f.cmp("eq", words[3], f.const("u32", 1)))
    f.branch(valid, "parameters",
             vals(v, full_names) + [f.calc("add", v["i"], f.const("usize", 1), "usize")], "error10")

    # Every explicit rejection has completed before this part can write state.
    v = f.block("values", full_fields + " left:usize")
    f.branch(f.cmp("gt", v["left"], f.const("usize", 0)), "value_entry",
             vals(v, full_names + " left"), "events",
             vals(v, full_names) + [f.calc("sub", v["slots"], f.const("usize", 1), "usize")])
    v = f.block("value_entry", full_fields + " left:usize")
    j = f.calc("sub", v["left"], f.const("usize", 1), "usize")
    p = pos(f, 128, j, 16)
    source = f.cast("usize", f.call("load32ro", "u32", v["c"],
                    f.calc("add", p, f.const("usize", 4), "usize")))
    selector = f.call("load32ro", "u32", v["c"],
                      f.calc("add", p, f.const("usize", 8), "usize"))
    weight = f.call("load32ro", "u32", v["c"],
                    f.calc("add", p, f.const("usize", 12), "usize"))
    vf = full_fields + " j:usize source:usize weight:u32"
    vn = full_names + " j source weight"
    f.branch(f.cmp("eq", selector, f.const("u32", 1)), "input_value",
             vals(v, full_names) + [j, source, weight], "old_value",
             vals(v, full_names) + [j, source, weight])
    v = f.block("input_value", vf)
    word = f.call("load32ro", "u32", v["x"], pos(f, 128, v["source"], 4))
    f.jump("write_value", vals(v, full_names + " j weight") + [word])
    v = f.block("old_value", vf)
    word = f.call("load32rw", "u32", v["s"],
                  record_value(f, v["source"], v["channels"], v["r"]))
    f.jump("write_value", vals(v, full_names + " j weight") + [word])
    v = f.block("write_value", full_fields + " j:usize weight:u32 word:u32")
    result = f.calc("mul", f.cast("u64", v["word"]), f.cast("u64", v["weight"]))
    f.call("store32", "u32", v["s"], record_value(f, v["j"], v["channels"], v["r"]),
           f.cast("u32", result))
    f.jump("values", vals(v, full_names + " j"))

    v = f.block("events", full_fields + " row:usize")
    f.branch(f.cmp("gt", v["row"], f.const("usize", 0)), "event_byte",
             vals(v, full_names + " row") + [f.const("usize", 0)],
             "new_event", vals(v, full_names) + [f.const("usize", 0)])
    v = f.block("event_byte", full_fields + " row:usize i:usize")
    f.branch(f.cmp("lt", v["i"], f.const("usize", 32)), "copy_event",
             vals(v, full_names + " row i"), "next_event_row", vals(v, full_names + " row"))
    v = f.block("copy_event", full_fields + " row:usize i:usize")
    start = f.calc("add", f.const("usize", 96),
                   f.calc("mul", v["channels"], f.const("usize", 4), "usize"), "usize")
    dest = f.calc("add", f.calc("add", start, f.calc("mul", v["row"], v["r"], "usize"), "usize"),
                  v["i"], "usize")
    source = f.calc("sub", dest, v["r"], "usize")
    byte = f.op("u8", "buffer.load", v["s"], source)
    f.lines.append("  _ = buffer.store(" + v["s"] + "," + dest + "," + byte + ")")
    f.jump("event_byte", vals(v, full_names + " row") +
           [f.calc("add", v["i"], f.const("usize", 1), "usize")])
    v = f.block("next_event_row", full_fields + " row:usize")
    f.jump("events", vals(v, full_names) +
           [f.calc("sub", v["row"], f.const("usize", 1), "usize")])
    v = f.block("new_event", full_fields + " i:usize")
    f.branch(f.cmp("lt", v["i"], f.const("usize", 32)), "new_event_byte",
             vals(v, full_names + " i"), "count_kind", vals(v, full_names))
    v = f.block("new_event_byte", full_fields + " i:usize")
    tail = f.calc("add", f.calc("mul", v["channels"], f.const("usize", 4), "usize"),
                  v["i"], "usize")
    byte = f.op("u8", "buffer.load", v["x"], pos(f, 128, tail, 1))
    dest = pos(f, 96, tail, 1)
    f.lines.append("  _ = buffer.store(" + v["s"] + "," + dest + "," + byte + ")")
    f.jump("new_event", vals(v, full_names) +
           [f.calc("add", v["i"], f.const("usize", 1), "usize")])
    v = f.block("count_kind", full_fields)
    f.branch(f.cmp("lt", v["count"], v["slots"]), "increment_count", vals(v, full_names),
             "finish", [v["s"], v["count"], v["tick"]])
    v = f.block("increment_count", full_fields)
    count = f.calc("add", v["count"], f.const("usize", 1), "usize")
    f.jump("finish", [v["s"], count, v["tick"]])
    v = f.block("finish", "s:mutbuf count:usize tick:u64")
    f.call("store32", "u32", v["s"], f.const("usize", 16), f.cast("u32", v["count"]))
    f.call("store32", "u32", v["s"], f.const("usize", 24), f.cast("u32", v["tick"]))
    high = f.calc("shr", v["tick"], f.const("u64", 32))
    f.call("store32", "u32", v["s"], f.const("usize", 28), f.cast("u32", high))
    f.ret(f.const("u32", 0))
    for code in (10, 13):
        f.block("error" + str(code))
        f.ret(f.const("u32", code))
    return f.text()


def source():
    return ("hia-asm.v1 hepta.hia.program.v8 authored_clock_memory_v1\n" +
            word_load("load32ro", "readbuf") + word_load("load32rw", "mutbuf") +
            word_store() + kernel())


if __name__ == "__main__":
    target = Path(__file__).with_name("clock_memory.hepta")
    result = source()
    if target.exists() and target.read_text() != result:
        raise ValueError("different generated source already exists")
    target.write_text(result)

