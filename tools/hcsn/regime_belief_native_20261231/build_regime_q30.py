"""Emit an explicit three-pass integer HIA kernel; no implicit optimization."""
import argparse
from pathlib import Path

from ..numeric_belief_native_20261231.build_bayes_q30 import Function, helper, vals


def redraw_helper():
    f = Function("regime_redraw64", "a:u64 mass:u64 r:u64 k:u64 t:u32", "u64", "trap")
    v = f.args
    f.branch(f.cmp("eq", v["t"], f.const("u32", 0)), "first", [v["a"]],
             "redraw", vals(v, "a mass r k"))
    v = f.block("first", "a:u64")
    f.ret(v["a"])
    v = f.block("redraw", "a:u64 mass:u64 r:u64 k:u64")
    q = f.const("u64", 65536)
    retained = f.calc("mul", f.calc("mul", f.calc("sub", q, v["r"]), v["k"]), v["a"])
    mixed = f.calc("add", retained, f.calc("mul", v["r"], v["mass"]))
    f.ret(f.calc("div", mixed, f.calc("mul", q, v["k"])))
    return f.text()


def load_pair(f, v):
    offset = f.calc("add", f.const("usize", 12),
                    f.calc("mul", v["i"], f.const("usize", 8), "usize"), "usize")
    next_offset = f.calc("add", offset, f.const("usize", 4), "usize")
    p = f.cast("u64", f.call("load32ro", "u32", v["c"], offset))
    h = f.cast("u64", f.call("load32ro", "u32", v["c"], next_offset))
    a = f.cast("u64", f.call("load32rw", "u32", v["s"], offset))
    b = f.cast("u64", f.call("load32rw", "u32", v["s"], next_offset))
    return a, b, p, h, offset, next_offset


def pair_mass(f, v, a, b, p, h):
    k = f.cast("u64", v["k"])
    a = f.call("regime_redraw64", "u64", a, v["sa"], v["r"], k, v["t"])
    b = f.call("regime_redraw64", "u64", b, v["sb"], v["r"], k, v["t"])
    q, o = f.const("u64", 65536), f.cast("u64", v["o"])
    not_o = f.calc("sub", f.const("u64", 1), o)
    lp = f.calc("add", f.calc("mul", o, p), f.calc("mul", not_o, f.calc("sub", q, p)))
    lm = f.calc("sub", q, lp)
    return (f.call("bayes_mass64", "u64", a, b, lp, h, v["t"]),
            f.call("bayes_mass64", "u64", b, a, lm, h, v["t"]))


def kernel():
    f = Function("regime_q30_step", "c:readbuf s:mutbuf o:u32", "u32", "read,write,trap")
    v = f.args
    cn, sn = f.op("usize", "buffer.len", v["c"]), f.op("usize", "buffer.len", v["s"])
    valid = f.all(f.cmp("ge", cn, f.const("usize", 12)),
                  f.cmp("ge", sn, f.const("usize", 12)), f.cmp("le", v["o"], f.const("u32", 1)))
    f.branch(valid, "header", vals(v, "c s o")+[cn, sn], "error10")
    v = f.block("header", "c:readbuf s:mutbuf o:u32 cn:usize sn:usize")
    cm = f.call("load32ro", "u32", v["c"], f.const("usize", 0))
    sm = f.call("load32rw", "u32", v["s"], f.const("usize", 0))
    k = f.call("load32ro", "u32", v["c"], f.const("usize", 4))
    sk = f.call("load32rw", "u32", v["s"], f.const("usize", 4))
    rho = f.call("load32ro", "u32", v["c"], f.const("usize", 8))
    cursor = f.call("load32rw", "u32", v["s"], f.const("usize", 8))
    valid = f.all(f.cmp("eq", cm, f.const("u32", int.from_bytes(b"RQ16", "little"))),
                  f.cmp("eq", sm, f.const("u32", int.from_bytes(b"RQ30", "little"))),
                  f.cmp("eq", k, sk), f.cmp("ge", k, f.const("u32", 1)),
                  f.cmp("le", k, f.const("u32", 64)))
    f.branch(valid, "extent", vals(v, "c s o")+[f.cast("usize", k), cursor,
             f.cast("u64", rho)]+vals(v, "cn sn"), "error10")
    common, names = "c:readbuf s:mutbuf o:u32 k:usize t:u32 r:u64", "c s o k t r"
    v = f.block("extent", common+" cn:usize sn:usize")
    size = f.calc("add", f.calc("mul", v["k"], f.const("usize", 8), "usize"),
                  f.const("usize", 12), "usize")
    f.branch(f.all(f.cmp("eq", v["cn"], size), f.cmp("eq", v["sn"], size)),
             "clock", vals(v, names), "error10")
    v = f.block("clock", common)
    f.branch(f.cmp("lt", v["t"], f.const("u32", 0xffffffff)), "rho", vals(v, names), "error13")
    v = f.block("rho", common)
    f.branch(f.cmp("lt", v["r"], f.const("u64", 65536)), "scan_loop",
             vals(v, names)+[f.const("usize", 0), f.const("u64", 0), f.const("u64", 0)], "error11")
    scan = common+" i:usize sa:u64 sb:u64"
    v = f.block("scan_loop", scan)
    f.branch(f.cmp("lt", v["i"], v["k"]), "scan_pair", vals(v, names+" i sa sb"),
             "sum_loop", vals(v, names+" sa sb")+[f.const("usize", 0), f.const("u64", 0)])
    v = f.block("scan_pair", scan)
    a, b, p, h, _, _ = load_pair(f, v)
    sa, sb = f.calc("add", v["sa"], a), f.calc("add", v["sb"], b)
    q30 = f.const("u64", 1 << 30)
    valid = f.all(f.cmp("gt", p, f.const("u64", 0)), f.cmp("lt", p, f.const("u64", 65536)),
                  f.cmp("le", h, f.const("u64", 32768)), f.cmp("le", a, q30),
                  f.cmp("le", b, q30), f.cmp("le", f.calc("add", sa, sb), q30))
    f.branch(valid, "scan_loop", vals(v, names)+[
        f.calc("add", v["i"], f.const("usize", 1), "usize"), sa, sb], "error11")
    mass_fields, mass_names = common+" sa:u64 sb:u64 i:usize total:u64", names+" sa sb i total"
    v = f.block("sum_loop", mass_fields)
    f.branch(f.cmp("lt", v["i"], v["k"]), "sum_pair", vals(v, mass_names),
             "sum_check", vals(v, names+" sa sb total"))
    v = f.block("sum_pair", mass_fields)
    a, b, p, h, _, _ = load_pair(f, v)
    u, w = pair_mass(f, v, a, b, p, h)
    f.jump("sum_loop", vals(v, names+" sa sb")+[
        f.calc("add", v["i"], f.const("usize", 1), "usize"),
        f.calc("add", v["total"], f.calc("add", u, w))])
    v = f.block("sum_check", common+" sa:u64 sb:u64 total:u64")
    f.branch(f.cmp("gt", v["total"], f.const("u64", 0)), "write_loop",
             vals(v, names+" sa sb")+[f.const("usize", 0), v["total"]], "error12")
    v = f.block("write_loop", mass_fields)
    f.branch(f.cmp("lt", v["i"], v["k"]), "write_pair", vals(v, mass_names),
             "finish", vals(v, "s t"))
    v = f.block("write_pair", mass_fields)
    a, b, p, h, ap, bp = load_pair(f, v)
    u, w = pair_mass(f, v, a, b, p, h)
    q30 = f.const("u64", 1 << 30)
    aa = f.cast("u32", f.calc("div", f.calc("mul", u, q30), v["total"]))
    bb = f.cast("u32", f.calc("div", f.calc("mul", w, q30), v["total"]))
    f.call("store32", "u32", v["s"], ap, aa)
    f.call("store32", "u32", v["s"], bp, bb)
    f.jump("write_loop", vals(v, names+" sa sb")+[
        f.calc("add", v["i"], f.const("usize", 1), "usize"), v["total"]])
    v = f.block("finish", "s:mutbuf t:u32")
    f.call("store32", "u32", v["s"], f.const("usize", 8),
           f.calc("add", v["t"], f.const("u32", 1), "u32"))
    f.ret(f.const("u32", 0))
    for code in (10, 11, 12, 13):
        f.block("error"+str(code))
        f.ret(f.const("u32", code))
    return f.text()


def source(hepta_root):
    patch = (Path(hepta_root)/"examples/hia_f32_patch/patch_f32.hepta").read_text()
    helpers = patch.split("fn patch_f32(", 1)[0].split("\n", 1)[1]
    return ("hia-asm.v1 hepta.hia.program.v8 regime_bayes_q30_v1\n"
            +helpers+helper()+redraw_helper()+kernel())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, text = Path(args.output), source(args.hepta_root)
    if path.exists() and path.read_text() != text:
        raise ValueError("refusing to replace a different generated source")
    path.write_text(text)
