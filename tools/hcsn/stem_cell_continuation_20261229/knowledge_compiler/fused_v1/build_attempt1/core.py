"""Generic external-CSR threshold layers and fixed-point loop in HIA Core.

No relation name, rule, entity or task answer appears in this program.
All layer coefficients, row pointers and input indices arrive as weights data.
"""

Q = 1 << 24


def op(name, args=(), out=None, kind="usize", **attrs):
    return dict(op=name, args=list(args), out=[] if out is None else [dict(name=out, type=kind)], attrs=attrs)


def const(name, value, kind="usize"):
    return op("const", out=name, kind=kind, value=value)


def names(params):
    return [name for name, _ in params]


def block(name, params, ops, term):
    return dict(id=name, params=[dict(name=n, type=t) for n, t in params], ops=ops, term=term)


def jump(target, args):
    return dict(op="jump", target=target, args=args)


def branch(condition, yes, no):
    return {"op": "branch", "cond": condition, "then": {"target": yes[0], "args": yes[1]},
            "else": {"target": no[0], "args": no[1]}}


def load(buffer, at, result, kind="usize"):
    return [op("buffer.load.u64.le", [buffer, at], result + "_raw", "u64"),
            op("int.cast", [result + "_raw"], result, kind, mode="wrap")]


def store(buffer, at, value, prefix):
    return [op("int.cast", [value], prefix + "_raw", "u64", mode="wrap"),
            op("buffer.store.u64.le", [buffer, at, prefix + "_raw"])]


def function(name, params, blocks, result="u32"):
    # Every block is closed SSA, and HIA identifiers are function-wide.
    for item in blocks:
        if item["id"] == "entry":
            continue
        declarations = item["params"] + [v for instruction in item["ops"] for v in instruction["out"]]
        renames = {v["name"]: item["id"] + "_" + v["name"] for v in declarations}
        if len(renames) != len(declarations):
            raise ValueError("duplicate SSA name within a block")
        for value in declarations:
            value["name"] = renames[value["name"]]
        for instruction in item["ops"]:
            instruction["args"] = [renames[a] for a in instruction["args"]]
        term = item["term"]
        if term["op"] == "ret":
            term["values"] = [renames[a] for a in term["values"]]
        elif term["op"] == "jump":
            term["args"] = [renames[a] for a in term["args"]]
        else:
            term["cond"] = renames[term["cond"]]
            for edge in ("then", "else"):
                term[edge]["args"] = [renames[a] for a in term[edge]["args"]]
    return dict(name=name, params=[dict(name=n, type=t) for n, t in params], returns=[result],
                effects=["read", "write", "trap"], entry="entry", blocks=blocks)


def sparse_layer():
    p = [("weights", "readbuf"), ("work", "mutbuf"), ("rows", "usize"),
         ("rp", "usize"), ("cols", "usize"), ("vals", "usize"),
         ("bias", "usize"), ("outbase", "usize")]
    loop = p + [("row", "usize"), ("active", "usize")]
    edge = loop + [("position", "usize"), ("end", "usize"), ("acc", "i64")]
    ops = [const("one", 1), const("eight", 8), const("scale", Q, "i64"),
           op("int.add.checked", ["rp", "row"], "rp_index"),
           op("int.mul.checked", ["rp_index", "eight"], "rp_at"),
           op("int.add.checked", ["rp_at", "eight"], "rp_next_at"),
           op("int.add.checked", ["bias", "row"], "bias_index"),
           op("int.mul.checked", ["bias_index", "eight"], "bias_at")]
    ops += load("weights", "rp_at", "start") + load("weights", "rp_next_at", "end")
    ops += load("weights", "bias_at", "offset", "i64")
    ops += [op("int.mul.checked", ["offset", "scale"], "acc", "i64")]
    dot = [const("eight", 8), const("one", 1),
           op("int.add.checked", ["cols", "position"], "col_index"),
           op("int.mul.checked", ["col_index", "eight"], "col_at"),
           op("int.add.checked", ["vals", "position"], "val_index"),
           op("int.mul.checked", ["val_index", "eight"], "val_at")]
    dot += load("weights", "col_at", "column") + load("weights", "val_at", "weight", "i64")
    dot += [op("int.mul.checked", ["column", "eight"], "feature_at")]
    dot += load("work", "feature_at", "feature", "i64")
    dot += [op("int.mul.checked", ["weight", "feature"], "product", "i64"),
            op("int.add.checked", ["acc", "product"], "next_acc", "i64"),
            op("int.add.checked", ["position", "one"], "next_position")]
    write = [const("scale", Q, "i64"), const("zero_i", 0, "i64"), const("zero", 0),
             const("one", 1), const("eight", 8),
             op("int.div.checked", ["acc", "scale"], "score", "i64"),
             op("compare.gt", ["score", "zero_i"], "positive", "bool"),
             op("select", ["positive", "scale", "zero_i"], "activation", "i64"),
             op("select", ["positive", "one", "zero"], "increment"),
             op("int.add.checked", ["active", "increment"], "next_active"),
             op("int.add.checked", ["outbase", "row"], "output_index"),
             op("int.mul.checked", ["output_index", "eight"], "output_at")]
    write += store("work", "output_at", "activation", "activation")
    write += [op("int.add.checked", ["row", "one"], "next_row")]
    return function("sparse_threshold", p, [
        block("entry", p, [const("zero", 0)], jump("row_loop", names(p) + ["zero", "zero"])),
        block("row_loop", loop, [op("compare.lt", ["row", "rows"], "more", "bool")],
              branch("more", ("row_start", names(loop)), ("done", ["weights", "work", "active"]))),
        block("row_start", loop, ops, jump("edge_loop", names(loop) + ["start", "end", "acc"])),
        block("edge_loop", edge, [op("compare.lt", ["position", "end"], "more", "bool")],
              branch("more", ("edge_body", names(edge)), ("write", names(loop) + ["acc"]))),
        block("edge_body", edge, dot, jump("edge_loop", names(loop) + ["next_position", "end", "next_acc"])),
        block("write", loop + [("acc", "i64")], write, jump("row_loop", names(p) + ["next_row", "next_active"])),
        block("done", [("weights", "readbuf"), ("work", "mutbuf"), ("active", "usize")], [],
              dict(op="ret", values=["active"])),
    ], result="usize")


def closure():
    p = [("weights", "readbuf"), ("work", "mutbuf"), ("trace", "mutbuf"),
         ("max_rounds", "usize"), ("trace_stride", "usize")]
    fields = ("atoms", "rules", "and_rp", "and_cols", "and_vals", "and_bias",
              "or_rp", "or_cols", "or_vals", "or_bias")
    state = p + [(f, "usize") for f in fields] + [("nextbase", "usize")]
    loop = state + [("round", "usize")]
    commit = loop + [("active", "usize"), ("tracebase", "usize"), ("index", "usize"), ("changed", "usize")]
    entry = [const("zero", 0)]
    for i, name in enumerate(fields):
        entry += [const(name + "_at", i * 8)] + load("weights", name + "_at", name)
    entry += [op("int.add.checked", ["atoms", "rules"], "nextbase")]
    entry += store("trace", "zero", "zero", "initial_rounds")
    layers = [const("one", 1), const("zero", 0),
              op("call", ["weights", "work", "rules", "and_rp", "and_cols", "and_vals", "and_bias", "atoms"],
                 "active", function="sparse_threshold"),
              op("call", ["weights", "work", "atoms", "or_rp", "or_cols", "or_vals", "or_bias", "nextbase"],
                 "total_active", function="sparse_threshold"),
              op("int.mul.checked", ["round", "trace_stride"], "trace_offset"),
              op("int.add.checked", ["trace_offset", "one"], "tracebase")]
    body = [const("eight", 8), const("zero", 0), const("one", 1), const("two", 2),
            op("int.mul.checked", ["index", "eight"], "old_at"),
            op("int.add.checked", ["nextbase", "index"], "new_index"),
            op("int.mul.checked", ["new_index", "eight"], "new_at")]
    body += load("work", "old_at", "old", "i64") + load("work", "new_at", "new", "i64")
    body += [op("compare.ne", ["old", "new"], "different", "bool"),
             op("select", ["different", "one", "zero"], "increment"),
             op("int.add.checked", ["changed", "increment"], "next_changed"),
             op("int.add.checked", ["index", "one"], "next_index"),
             op("compare.gt", ["trace_stride", "two"], "save_state", "bool")]
    body += store("work", "old_at", "new", "committed")
    traceparams = loop + [("active", "usize"), ("tracebase", "usize"), ("index", "usize"),
                         ("next_index", "usize"), ("next_changed", "usize"), ("new", "i64")]
    tracewrite = [const("two", 2), const("eight", 8),
                  op("int.add.checked", ["tracebase", "two"], "start"),
                  op("int.add.checked", ["start", "index"], "at_index"),
                  op("int.mul.checked", ["at_index", "eight"], "at")]
    tracewrite += store("trace", "at", "new", "saved_state")
    finishparams = loop + [("active", "usize"), ("tracebase", "usize"), ("changed", "usize")]
    finish = [const("zero", 0), const("one", 1), const("eight", 8),
              op("int.mul.checked", ["tracebase", "eight"], "changed_at"),
              op("int.add.checked", ["changed_at", "eight"], "active_at"),
              op("int.add.checked", ["round", "one"], "next_round"),
              op("compare.eq", ["changed", "zero"], "stable", "bool")]
    finish += store("trace", "changed_at", "changed", "changed_count")
    finish += store("trace", "active_at", "active", "active_count")
    finish += store("trace", "zero", "next_round", "round_count")
    finalp = p[:3]
    return function("sparse_closure", p, [
        block("entry", p, entry, jump("round_loop", names(state) + ["zero"])),
        block("round_loop", loop, [op("compare.lt", ["round", "max_rounds"], "more", "bool")],
              branch("more", ("layers", names(loop)), ("exhausted", names(finalp)))),
        block("layers", loop, layers, jump("commit_loop", names(loop) + ["active", "tracebase", "zero", "zero"])),
        block("commit_loop", commit, [op("compare.lt", ["index", "atoms"], "more", "bool")],
              branch("more", ("commit_body", names(commit)), ("round_finish", names(loop) + ["active", "tracebase", "changed"]))),
        block("commit_body", commit, body,
              branch("save_state", ("trace_state", names(traceparams)),
                     ("commit_loop", names(loop) + ["active", "tracebase", "next_index", "next_changed"]))),
        block("trace_state", traceparams, tracewrite,
              jump("commit_loop", names(loop) + ["active", "tracebase", "next_index", "next_changed"])),
        block("round_finish", finishparams, finish,
              branch("stable", ("done", names(finalp)), ("round_loop", names(state) + ["next_round"]))),
        block("done", finalp, [const("ok", 0, "u32")], dict(op="ret", values=["ok"])),
        block("exhausted", finalp, [const("budget_exhausted", 1, "u32")], dict(op="ret", values=["budget_exhausted"])),
    ])


def core_program():
    return dict(schema="hepta.hia.program.v9", module="hcsn_sparse_threshold_closure_q24_v1",
                functions=[sparse_layer(), closure()])
