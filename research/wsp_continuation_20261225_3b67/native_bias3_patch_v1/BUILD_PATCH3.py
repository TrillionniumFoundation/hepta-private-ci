#!/usr/bin/env python3
"""Emit a guarded three-word patch around the qualified exact distance kernel."""
from pathlib import Path
import hashlib
import types


def emit(distance):
    original = distance.original_builder()
    a = original.Assembly()
    a.lines[0] = "hia-asm.v1 hepta.hia.program.v8 exact_f64_bias3_patch_v1"
    original.load_word(a)
    distance.mut_load(a)
    distance.mut_store(a)
    distance.product_add(a)
    distance.entry(a)
    inherited = "\n".join(a.lines) + "\n"

    # packet: three interleaved old/new words plus R, exactly 56 bytes.
    # expected: all four original b2 words, exactly 32 bytes.
    # current: private candidate b2, exactly 32 bytes; only first 24 may change.
    args = ["readbuf", "readbuf", "mutbuf", "mutbuf", "mutbuf"]
    packet, expected, current, work, within = a.function(
        "apply_bias3_with_exact_radius", args, result="u32", effects="read,write,trap")
    valid = a.cmp("eq", a.op("usize", "buffer.len", [packet]), a.c("usize", 56))
    for buf, size in ((expected, 32), (current, 32), (work, 3168), (within, 8)):
        valid = a.both(valid, a.cmp("eq", a.op("usize", "buffer.len", [buf]), a.c("usize", size)))
    a.branch(valid, "match_loop", [packet, expected, current, work, within, a.c("usize", 0)],
             "extent", [])

    loop = args + ["usize"]
    packet, expected, current, work, within, index = a.block("match_loop", loop)
    a.branch(a.cmp("lt", index, a.c("usize", 4)), "match_word",
             [packet, expected, current, work, within, index],
             "pair_loop", [packet, expected, current, work, within, a.c("usize", 0)])
    packet, expected, current, work, within, index = a.block("match_word", loop)
    want = distance.load_input(a, expected, index)
    have = distance.load_work(a, current, index)
    a.branch(a.cmp("eq", want, have), "finite_source",
             [packet, expected, current, work, within, index, want], "stale", [])
    packet, expected, current, work, within, index, want = a.block("finite_source", loop + ["u64"])
    exponent = a.binary("bit.and", distance.shift(a, "int.shr.checked", want, 52), a.c("u64", 2047))
    a.branch(a.cmp("ne", exponent, a.c("u64", 2047)), "match_loop",
             [packet, expected, current, work, within, distance.addc(a, index, 1)], "nonfinite", [])

    packet, expected, current, work, within, index = a.block("pair_loop", loop)
    a.branch(a.cmp("lt", index, a.c("usize", 3)), "pair_word",
             [packet, expected, current, work, within, index],
             "distance", [packet, expected, current, work, within])
    packet, expected, current, work, within, index = a.block("pair_word", loop)
    expected_old = distance.load_input(a, expected, index)
    packet_old = distance.load_input(a, packet, a.binary("int.mul.checked", index, a.c("usize", 2)))
    a.branch(a.cmp("eq", expected_old, packet_old), "pair_loop",
             [packet, expected, current, work, within, distance.addc(a, index, 1)], "stale", [])

    packet, expected, current, work, within = a.block("distance", args)
    status = a.op("u32", "call", [packet, work, within], function="exact_bias3_distance_ball")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "budget",
             [packet, current, within], "distance_error", [status])
    packet, current, within = a.block("budget", ["readbuf", "mutbuf", "mutbuf"])
    flag = distance.load_work(a, within, a.c("usize", 0))
    a.branch(a.cmp("eq", flag, a.c("u64", 1)), "write_loop",
             [packet, current, a.c("usize", 0)], "outside", [])
    packet, current, index = a.block("write_loop", ["readbuf", "mutbuf", "usize"])
    a.branch(a.cmp("lt", index, a.c("usize", 3)), "write_word", [packet, current, index], "done", [])
    packet, current, index = a.block("write_word", ["readbuf", "mutbuf", "usize"])
    source_index = distance.addc(a, a.binary("int.mul.checked", index, a.c("usize", 2)), 1)
    replacement = distance.load_input(a, packet, source_index)
    distance.store_work(a, current, index, replacement)
    a.jump("write_loop", [packet, current, distance.addc(a, index, 1)])
    for label, status in (("done", 0), ("nonfinite", 1), ("extent", 3), ("stale", 5), ("outside", 6)):
        a.block(label)
        a.ret(a.c("u32", status))
    status, = a.block("distance_error", ["u32"])
    a.ret(status)
    a.end()
    return "\n".join(a.lines) + "\n", inherited


def main():
    root = Path(__file__).resolve().parent
    source = root / "BUILD_DISTANCE3.py"
    data = source.read_bytes()
    if len(data) != 13496 or hashlib.sha256(data).hexdigest() != "2692f077bfa28e949ed0fb196bb0b02026441d2ae8d15fad45b9908bb0cfe588":
        raise ValueError("qualified distance emitter identity")
    module = types.ModuleType("bias3_patch_distance_source")
    module.__file__ = str(source)
    exec(compile(data, str(source), "exec"), module.__dict__)
    source_text, inherited = emit(module)
    prior = (root / "QUALIFIED_DISTANCE.hia").read_text()
    if inherited.splitlines()[1:] != prior.splitlines()[1:]:
        raise ValueError("qualified distance function text changed")
    with (root / "BIAS3_PATCH.hia").open("x") as stream:
        stream.write(source_text)


if __name__ == "__main__":
    main()
