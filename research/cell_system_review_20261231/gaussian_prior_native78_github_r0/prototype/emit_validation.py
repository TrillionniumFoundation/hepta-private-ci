"""Emit structural, compatibility, and numeric admission functions."""

import abi
from hia_dsl import Function

INPUTS = (("old", "readbuf"), ("new", "readbuf"),
          ("state", "readbuf"), ("header", "readbuf"))


def emit_history():
    f = Function("gm_history_valid", (("t", "u64"), ("history", "u64")), "bool")
    p = f.context
    bounded = f.compare("le", p["t"], f.constant(64))
    f.branch(bounded, "bounded", tuple(p.values()), "bad")
    p = f.block("bounded", (("t", "u64"), ("history", "u64")))
    full = f.compare("eq", p["t"], f.constant(64))
    f.branch(full, "good", (), "short", tuple(p.values()))
    p = f.block("short", (("t", "u64"), ("history", "u64")))
    limit = f.op("u64", "int.shl.checked", f.constant(1), p["t"])
    f.ret(f.compare("lt", p["history"], limit))
    f.block("good")
    f.ret(f.constant(True, "bool"))
    f.block("bad")
    f.ret(f.constant(False, "bool"))
    return f.finish()



def emit_identity():
    f = Function("gm_identity_present", (("model", "readbuf"),), "bool")
    model = f.context["model"]
    present = []
    for base in (32, 64, 96):
        aggregate = f.constant(0)
        for offset in range(base, base + 32, 8):
            aggregate = f.op("u64", "bit.or", aggregate, f.load(model, offset))
        present.append(f.compare("ne", aggregate, f.constant(0)))
    f.ret(f.all(*present))
    return f.finish()


def emit_input():
    f = Function("gm_input_valid", INPUTS, "u32")
    p = f.context
    old_valid = f.call("bool", "gp_model_valid", p["old"])
    new_valid = f.call("bool", "gp_model_valid", p["new"])
    identities = f.all(f.call("bool", "gm_identity_present", p["old"]),
                       f.call("bool", "gm_identity_present", p["new"]))
    header_valid = f.all(*(
        f.compare("eq", f.load(p["state"], offset), f.constant(value))
        for offset, value in (
            (0, int.from_bytes(abi.FRAME_MAGIC, "little")),
            (8, 1), (24, 64), (120, 1), (152, 0)
        )
    ))
    f.branch(f.all(old_valid, new_valid, identities, header_valid),
             "structure", tuple(p.values()), "bad_structure")
    p = f.block("structure", INPUTS)
    cursor = f.load(p["state"], 16)
    history = f.load(p["state"], 64)
    sequence = f.load(p["state"], 80)
    history_valid = f.call("bool", "gm_history_valid", cursor, history)
    sequence_valid = f.compare("eq", sequence, cursor)
    f.branch(f.all(history_valid, sequence_valid),
             "binding", tuple(p.values()), "bad_structure")
    p = f.block("binding", INPUTS)
    bound = f.call("bool", "gp_equal_words", p["state"], p["old"],
                   f.offset(32), f.offset(32), f.offset(4))
    nodes = f.call("bool", "gp_equal_words", p["old"], p["new"],
                   f.offset(128), f.offset(128), f.offset(132))
    generation = f.compare(
        "gt", f.load(p["header"], 24), f.load(p["state"], 72)
    )
    same_model = f.call("bool", "gp_equal_words", p["old"], p["new"],
                        f.offset(0), f.offset(0), f.offset(214))
    same_tag = f.call("bool", "gp_equal_words", p["old"], p["new"],
                      f.offset(32), f.offset(32), f.offset(4))
    tag_changed = f.compare("eq", same_tag, f.constant(False, "bool"))
    tag_consistent = f.op("bool", "bool.or", same_model, tag_changed)
    f.branch(f.all(bound, nodes, generation, tag_consistent),
             "numeric", tuple(p.values()), "bad_compatibility")
    p = f.block("numeric", INPUTS)
    cursor = f.load(p["state"], 16)
    exponent = f.op("u64", "int.sub.checked", f.constant(959),
                    f.op("u64", "int.mul.checked", cursor, f.constant(14)))
    floor = f.op("u64", "int.shl.checked", exponent, f.constant(52))
    mass_valid = f.call("bool", "gp_scan_range", p["state"], f.offset(160),
                        f.offset(abi.MASSES), floor, f.constant(abi.ONE))
    c_valid = f.within(f.load(p["state"], 128),
                       abi.MIN_NORMAL, abi.METADATA_HIGH)
    q_valid = f.within(f.load(p["state"], 136),
                       abi.MIN_NORMAL, abi.METADATA_HIGH)
    sum_valid = f.within(f.load(p["state"], 144),
                         abi.PRIOR_LOW, abi.PRIOR_HIGH)
    f.branch(f.all(mass_valid, c_valid, q_valid, sum_valid),
             "seed_check", tuple(p.values()), "bad_numeric")
    p = f.block("seed_check", INPUTS)
    seed = f.compare("eq", f.load(p["state"], 16), f.constant(0))
    f.branch(seed, "seed", tuple(p.values()), "good")
    p = f.block("seed", INPUTS)
    c = f.compare("eq", f.load(p["state"], 128), f.constant(abi.ONE))
    q = f.compare("eq", f.load(p["state"], 136), f.constant(abi.HALF))
    f.branch(f.all(c, q), "good", (), "bad_structure")
    for label, code in (("good", 0), ("bad_structure", abi.BAD_STRUCTURE),
                        ("bad_numeric", abi.BAD_NUMERIC),
                        ("bad_compatibility", abi.BAD_COMPATIBILITY)):
        f.block(label)
        f.ret(f.constant(code, "u32"))
    return f.finish()


def emit_sum():
    f = Function("gm_sum_valid", (("sum", "u64"),), "bool")
    f.ret(f.within(f.context["sum"], abi.SUM_LOW, abi.SUM_HIGH))
    return f.finish()


def emit():
    return emit_history() + emit_identity() + emit_input() + emit_sum()
