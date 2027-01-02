"""Emit calculation and final publication with no caller writes on rejection."""

import abi
from hia_dsl import Function, close_owner
from emit_validation import INPUTS

CALC = INPUTS + (("frame", "mutbuf"), ("scratch", "mutbuf"))


def emit_calculate():
    f = Function("gm_calculate", CALC, "u32")
    p = f.context
    f.call(None, "gp_copy_words", p["state"], p["frame"],
           f.offset(0), f.offset(0), f.offset(abi.FRAME_BYTES // 8))
    old_sum = f.call("u64", "gm_mass_sum", p["frame"], p["scratch"])
    f.branch(f.call("bool", "gm_sum_valid", old_sum),
             "priors", tuple(p.values()), "bad_numeric")
    p = f.block("priors", CALC)
    old_prior = f.call("u64", "gm_prior_sum", p["old"], p["scratch"])
    new_prior = f.call("u64", "gm_prior_sum", p["new"], p["scratch"])
    bound = f.compare("eq", old_prior, f.load(p["state"], 144))
    new_valid = f.within(new_prior, abi.PRIOR_LOW, abi.PRIOR_HIGH)
    f.branch(f.all(bound, new_valid), "weight",
             tuple(p.values()) + (new_prior,), "bad_compatibility")
    p = f.block("weight", CALC + (("prior", "u64"),))
    f.store(p["frame"], 144, p["prior"])
    f.call(None, "gp_copy_words", p["new"], p["frame"],
           f.offset(32), f.offset(32), f.offset(4))
    f.store(p["frame"], 72, f.load(p["header"], 24))
    weighted = f.call("bool", "gm_weight", p["old"], p["new"],
                      p["state"], p["frame"])
    f.branch(weighted, "total", tuple(p[key] for key, _ in CALC),
             "bad_numeric")
    p = f.block("total", CALC)
    total = f.call("u64", "gm_mass_sum", p["frame"], p["scratch"])
    f.branch(f.within(total, abi.MIN_NORMAL, abi.EIGHT - 1),
             "choose_metadata", tuple(p.values()) + (total,), "bad_numeric")
    with_sum = CALC + (("sum", "u64"),)
    p = f.block("choose_metadata", with_sum)
    seed = f.compare("eq", f.load(p["state"], 16), f.constant(0))
    f.branch(seed, "seed", tuple(p.values()), "observed", tuple(p.values()))
    p = f.block("seed", with_sum)
    f.jump("validate_metadata", *p.values(), f.constant(abi.ONE),
           f.constant(abi.HALF))
    p = f.block("observed", with_sum)
    last = f.op("u64", "int.sub.checked", f.load(p["state"], 16), f.constant(1))
    shifted = f.op("u64", "int.shr.checked", f.load(p["state"], 64), last)
    observation = f.op("u64", "bit.and", shifted, f.constant(1))
    readable = f.op("readbuf", "borrow.read", p["frame"])
    denominator = f.call("u64", "gm_terms", p["new"], readable,
                         p["scratch"], observation, f.constant(False, "bool"))
    numerator = f.call("u64", "gm_terms", p["new"], readable,
                       p["scratch"], observation, f.constant(True, "bool"))
    f.op(None, "loan.end", readable)
    conditional = f.call("u64", "gp_div_normal", p["sum"], denominator)
    predictive = f.call("u64", "gp_div_normal", numerator, denominator)
    f.jump("validate_metadata", *p.values(), conditional, predictive)
    with_metadata = with_sum + (("conditional", "u64"), ("predictive", "u64"))
    p = f.block("validate_metadata", with_metadata)
    valid = f.all(
        f.within(p["conditional"], abi.MIN_NORMAL, abi.METADATA_HIGH),
        f.within(p["predictive"], abi.MIN_NORMAL, abi.METADATA_HIGH),
    )
    f.branch(valid, "normalize", tuple(p.values()), "bad_numeric")
    p = f.block("normalize", with_metadata)
    cursor = f.load(p["state"], 16)
    exponent = f.op("u64", "int.sub.checked", f.constant(959),
                    f.op("u64", "int.mul.checked", cursor, f.constant(14)))
    floor = f.op("u64", "int.shl.checked", exponent, f.constant(52))
    valid = f.call("bool", "gm_normalize", p["frame"], p["scratch"],
                    p["sum"], floor)
    f.branch(valid, "complete", tuple(p.values()), "bad_numeric")
    p = f.block("complete", with_metadata)
    f.store(p["frame"], 128, p["conditional"])
    f.store(p["frame"], 136, p["predictive"])
    f.ret(f.constant(0, "u32"))
    for label, code in (("bad_numeric", abi.BAD_NUMERIC),
                        ("bad_compatibility", abi.BAD_COMPATIBILITY)):
        f.block(label)
        f.ret(f.constant(code, "u32"))
    return f.finish()


def emit_publish():
    args = (("header", "readbuf"), ("old", "readbuf"),
            ("frame", "readbuf"), ("out", "mutbuf"))
    f = Function("gm_publish", args, "")
    p = f.context
    values = (
        (0, f.constant(int.from_bytes(abi.OUTPUT_MAGIC, "little"))),
        (8, f.constant(abi.VERSION)),
        (16, f.load(p["header"], 16)),
        (24, f.load(p["old"], 72)),
        (32, f.load(p["header"], 24)),
        (40, f.load(p["old"], 16)),
        (48, f.constant(abi.PROFILE)),
        (56, f.constant(0)),
    )
    for offset, value in values:
        f.store(p["out"], offset, value)
    f.call(None, "gp_copy_words", p["frame"], p["out"],
           f.offset(0), f.offset(abi.HEADER_BYTES),
           f.offset(abi.FRAME_BYTES // 8))
    f.store(p["out"], 56, f.constant(1))
    f.ret()
    return f.finish()


def emit_main():
    args = INPUTS + (("out", "mutbuf"),)
    f = Function("gm_main", args, "u32", "alloc,read,write,trap")
    p = f.context
    status = f.call("u32", "gm_input_valid",
                    *(p[key] for key, _ in INPUTS))
    f.branch(f.compare("eq", status, f.constant(0, "u32")),
             "allocate", tuple(p.values()), "rejected", (status,))
    p = f.block("allocate", args)
    frame_owner = f.op("buffer", "buffer.new", f.offset(abi.FRAME_BYTES))
    frame = f.op("mutbuf", "borrow.mut", frame_owner)
    scratch_owner = f.op("buffer", "buffer.new", f.offset(abi.SCRATCH_BYTES))
    scratch = f.op("mutbuf", "borrow.mut", scratch_owner)
    status = f.call("u32", "gm_calculate",
                    *(p[key] for key, _ in INPUTS), frame, scratch)
    close_owner(f, scratch_owner, scratch)
    carried = (p["header"], p["state"], p["out"], frame_owner, frame, status)
    result_args = (("header", "readbuf"), ("state", "readbuf"),
                   ("out", "mutbuf"), ("owner", "buffer"),
                   ("frame", "mutbuf"), ("status", "u32"))
    f.branch(f.compare("eq", status, f.constant(0, "u32")),
             "publish", carried, "finish", (frame_owner, frame, status))
    p = f.block("publish", result_args)
    readable = f.op("readbuf", "borrow.read", p["frame"])
    f.call(None, "gm_publish", p["header"], p["state"], readable, p["out"])
    f.op(None, "loan.end", readable)
    f.jump("finish", p["owner"], p["frame"], p["status"])
    p = f.block("finish", (("owner", "buffer"), ("frame", "mutbuf"),
                          ("status", "u32")))
    close_owner(f, p["owner"], p["frame"])
    f.ret(p["status"])
    p = f.block("rejected", (("status", "u32"),))
    f.ret(p["status"])
    return f.finish()


def emit():
    return emit_calculate() + emit_publish() + emit_main()
