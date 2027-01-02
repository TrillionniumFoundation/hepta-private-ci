"""Emit bounded loops; all floating arithmetic uses unchanged original helpers."""

import abi
from hia_dsl import Function


def index_offset(f, index, base):
    return f.op("usize", "int.add.checked", f.offset(base),
                f.op("usize", "int.mul.checked", index, f.offset(8)))


def prior_product(f, model, index):
    p_index = f.op("usize", "int.div.checked", index, f.offset(33))
    h_index = f.op("usize", "int.rem.checked", index, f.offset(33))
    p = f.op("u64", "buffer.load.u64.le", model,
             index_offset(f, p_index, 1184))
    h = f.op("u64", "buffer.load.u64.le", model,
             index_offset(f, h_index, 1448))
    return f.call("u64", "mul64", p, h)


def emit_prior_sum():
    args = (("model", "readbuf"), ("scratch", "mutbuf"))
    loop = args + (("i", "usize"),)
    f = Function("gm_prior_sum", args, "u64")
    f.jump("scan", *f.context.values(), f.offset(0))
    p = f.block("scan", loop)
    f.branch(f.compare("lt", p["i"], f.offset(abi.NODES)),
             "node", tuple(p.values()), "reduce",
             (p["model"], p["scratch"]))
    p = f.block("node", loop)
    product = prior_product(f, p["model"], p["i"])
    address = index_offset(f, p["i"], 0)
    f.op(None, "buffer.store.u64.le", p["scratch"], address, product)
    next_index = f.op("usize", "int.add.checked", p["i"], f.offset(1))
    f.jump("scan", p["model"], p["scratch"], next_index)
    p = f.block("reduce", args)
    f.ret(f.call("u64", "gp_pairwise", p["scratch"],
                 f.offset(0), f.offset(abi.NODES)))
    return f.finish()


def emit_mass_sum():
    f = Function("gm_mass_sum", (("frame", "mutbuf"),
                                ("scratch", "mutbuf")), "u64")
    p = f.context
    readable = f.op("readbuf", "borrow.read", p["frame"])
    f.call(None, "gp_copy_words", readable, p["scratch"],
           f.offset(160), f.offset(0), f.offset(abi.MASSES))
    f.op(None, "loan.end", readable)
    f.ret(f.call("u64", "gp_pairwise", p["scratch"],
                 f.offset(0), f.offset(abi.MASSES)))
    return f.finish()


def emit_weight():
    args = (("old", "readbuf"), ("new", "readbuf"),
            ("state", "readbuf"), ("frame", "mutbuf"))
    loop = args + (("i", "usize"),)
    f = Function("gm_weight", args, "bool")
    f.jump("scan", *f.context.values(), f.offset(0))
    p = f.block("scan", loop)
    f.branch(f.compare("lt", p["i"], f.offset(abi.NODES)),
             "node", tuple(p.values()), "good")
    p = f.block("node", loop)
    old_product = prior_product(f, p["old"], p["i"])
    new_product = prior_product(f, p["new"], p["i"])
    ratio = f.call("u64", "gp_div_normal", new_product, old_product)
    valid = f.within(ratio, abi.QUARTER, abi.FOUR)
    f.branch(valid, "apply", tuple(p.values()) + (ratio,), "bad")
    p = f.block("apply", loop + (("ratio", "u64"),))
    for base in (160, 8872):
        address = index_offset(f, p["i"], base)
        mass = f.op("u64", "buffer.load.u64.le", p["state"], address)
        weighted = f.call("u64", "mul64", mass, p["ratio"])
        f.op(None, "buffer.store.u64.le", p["frame"], address, weighted)
    next_index = f.op("usize", "int.add.checked", p["i"], f.offset(1))
    f.jump("scan", p["old"], p["new"], p["state"], p["frame"], next_index)
    for label, result in (("good", True), ("bad", False)):
        f.block(label)
        f.ret(f.constant(result, "bool"))
    return f.finish()


def emit_term():
    args = (("tau", "u64"), ("l1", "u64"), ("ly", "u64"),
            ("numerator", "bool"))
    f = Function("gm_term", args, "u64")
    p = f.context
    f.branch(p["numerator"], "product", tuple(p.values()),
             "direct", tuple(p.values()))
    p = f.block("product", args)
    product = f.call("u64", "mul64", p["tau"], p["l1"])
    f.ret(f.call("u64", "gp_div_normal", product, p["ly"]))
    p = f.block("direct", args)
    f.ret(f.call("u64", "gp_div_normal", p["tau"], p["ly"]))
    return f.finish()


def emit_terms():
    args = (("model", "readbuf"), ("frame", "readbuf"),
            ("scratch", "mutbuf"), ("y", "u64"), ("numerator", "bool"))
    loop = args + (("i", "usize"),)
    f = Function("gm_terms", args, "u64")
    f.jump("scan", *f.context.values(), f.offset(0))
    p = f.block("scan", loop)
    f.branch(f.compare("lt", p["i"], f.offset(abi.MASSES)),
             "node", tuple(p.values()), "reduce",
             tuple(p[key] for key, _ in args))
    p = f.block("node", loop)
    node = f.op("usize", "int.rem.checked", p["i"], f.offset(abi.NODES))
    p_index = f.op("usize", "int.div.checked", node, f.offset(33))
    positive = f.op("u64", "buffer.load.u64.le", p["model"],
                    index_offset(f, p_index, 128))
    negative = f.op("u64", "buffer.load.u64.le", p["model"],
                    index_offset(f, p_index, 392))
    plus = f.compare("ge", p["i"], f.offset(abi.NODES))
    l1 = f.op("u64", "select", plus, positive, negative)
    l0 = f.op("u64", "select", plus, negative, positive)
    y_positive = f.compare("eq", p["y"], f.constant(1))
    ly = f.op("u64", "select", y_positive, l1, l0)
    tau = f.op("u64", "buffer.load.u64.le", p["frame"],
               index_offset(f, p["i"], 160))
    term = f.call("u64", "gm_term", tau, l1, ly, p["numerator"])
    f.op(None, "buffer.store.u64.le", p["scratch"],
         index_offset(f, p["i"], 0), term)
    next_index = f.op("usize", "int.add.checked", p["i"], f.offset(1))
    f.jump("scan", *(p[key] for key, _ in args), next_index)
    p = f.block("reduce", args)
    f.ret(f.call("u64", "gp_pairwise", p["scratch"],
                 f.offset(0), f.offset(abi.MASSES)))
    return f.finish()


def emit_normalize():
    args = (("frame", "mutbuf"), ("scratch", "mutbuf"),
            ("sum", "u64"), ("floor", "u64"))
    loop = args + (("i", "usize"),)
    f = Function("gm_normalize", args, "bool")
    f.jump("scan", *f.context.values(), f.offset(0))
    p = f.block("scan", loop)
    f.branch(f.compare("lt", p["i"], f.offset(abi.MASSES)),
             "node", tuple(p.values()), "reduce",
             tuple(p[key] for key, _ in args))
    p = f.block("node", loop)
    mass = f.op("u64", "buffer.load.u64.le", p["frame"],
                index_offset(f, p["i"], 160))
    normalized = f.call("u64", "gp_div_normal", mass, p["sum"])
    valid = f.all(f.compare("ge", normalized, p["floor"]),
                  f.compare("le", normalized, f.constant(abi.ONE)))
    f.branch(valid, "write", tuple(p.values()) + (normalized,), "bad")
    p = f.block("write", loop + (("value", "u64"),))
    f.op(None, "buffer.store.u64.le", p["frame"],
         index_offset(f, p["i"], 160), p["value"])
    f.op(None, "buffer.store.u64.le", p["scratch"],
         index_offset(f, p["i"], 0), p["value"])
    next_index = f.op("usize", "int.add.checked", p["i"], f.offset(1))
    f.jump("scan", *(p[key] for key, _ in args), next_index)
    p = f.block("reduce", args)
    mass_sum = f.call("u64", "gp_pairwise", p["scratch"],
                      f.offset(0), f.offset(abi.MASSES))
    f.ret(f.call("bool", "gm_sum_valid", mass_sum))
    f.block("bad")
    f.ret(f.constant(False, "bool"))
    return f.finish()


def emit():
    return (emit_prior_sum() + emit_mass_sum() + emit_weight()
            + emit_term() + emit_terms() + emit_normalize())
