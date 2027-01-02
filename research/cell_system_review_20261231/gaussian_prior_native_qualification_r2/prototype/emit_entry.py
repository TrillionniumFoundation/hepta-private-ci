"""Emit the independent f0 entry and bounded input copies."""

import abi
from hia_dsl import Function, close_owner, copied_owner


def emit_entry():
    args = (("src", "readbuf"), ("out", "mutbuf"), ("work", "mutbuf"))
    f = Function("f0", args, "u32", "alloc,read,write,trap")
    p = f.context
    lengths = []
    for key, size in (("src", abi.INPUT_BYTES), ("out", abi.OUTPUT_BYTES),
                      ("work", 0)):
        lengths.append(f.compare(
            "eq", f.op("usize", "buffer.len", p[key]), f.offset(size)
        ))
    f.branch(f.all(*lengths), "header", tuple(p.values()), "bad")
    p = f.block("header", args)
    checks = []
    for offset, value in (
        (0, int.from_bytes(abi.INPUT_MAGIC, "little")),
        (8, abi.VERSION), (32, abi.PROFILE), (40, 0), (48, 0), (56, 0)
    ):
        checks.append(f.compare("eq", f.load(p["src"], offset),
                                 f.constant(value)))
    f.branch(f.all(*checks), "call", tuple(p.values()), "bad")
    p = f.block("call", args)
    status = f.call("u32", "gm_unpack", p["src"], p["out"])
    numeric = f.compare("eq", status, f.constant(abi.BAD_NUMERIC, "u32"))
    result = f.op("u32", "select", numeric,
                   f.constant(abi.ABI_BAD_NUMERIC, "u32"),
                   f.constant(abi.ABI_BAD_COMPATIBILITY, "u32"))
    structure = f.compare("eq", status, f.constant(abi.BAD_STRUCTURE, "u32"))
    result = f.op("u32", "select", structure,
                   f.constant(abi.ABI_BAD_STRUCTURE, "u32"), result)
    success = f.compare("eq", status, f.constant(0, "u32"))
    result = f.op("u32", "select", success,
                   f.constant(abi.OUTPUT_BYTES, "u32"), result)
    f.ret(result)
    f.block("bad")
    f.ret(f.constant(abi.ABI_BAD_STRUCTURE, "u32"))
    return f.finish()


def emit_unpack():
    f = Function("gm_unpack", (("src", "readbuf"), ("out", "mutbuf")),
                 "u32", "alloc,read,write,trap")
    p = f.context
    old = copied_owner(f, p["src"], abi.OLD_MODEL_OFFSET, abi.MODEL_BYTES)
    new = copied_owner(f, p["src"], abi.NEW_MODEL_OFFSET, abi.MODEL_BYTES)
    state = copied_owner(f, p["src"], abi.OLD_FRAME_OFFSET, abi.FRAME_BYTES)
    header = copied_owner(f, p["src"], 0, abi.HEADER_BYTES)
    status = f.call("u32", "gm_main", old[2], new[2], state[2],
                    header[2], p["out"])
    for allocated in (header, state, new, old):
        close_owner(f, *allocated)
    f.ret(status)
    return f.finish()


def emit():
    return emit_entry() + emit_unpack()
