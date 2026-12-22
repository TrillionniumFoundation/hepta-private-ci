#!/usr/bin/env python3
"""Author the bounded SQLite resource-state Core policy using existing v9 ops.

This writes data only. It does not load Hepta, compile code, open SQLite, perform
foreign calls, or claim native resource ownership. The output is reviewed Core.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

MAX_U64 = (1 << 64) - 1
REQUEST_BYTES = 200
REPLY_BYTES = 160

class Block:
    def __init__(self, function, name, params):
        self.function = function
        self.name = name
        self.params = [{"name": name + "_" + n, "type": t} for n, t in params]
        self.args = {n: name + "_" + n for n, _ in params}
        self.ops = []
        self.term = None

    def op(self, opcode, args=(), typ=None, attrs=None):
        out = []
        if typ is not None:
            name = "v" + str(self.function.serial)
            self.function.serial += 1
            out = [{"name": name, "type": typ}]
        self.ops.append({"op": opcode, "args": list(args), "out": out,
                         "attrs": {} if attrs is None else attrs})
        return out[0]["name"] if out else None

    def const(self, value, typ="u64"):
        return self.op("const", typ=typ, attrs={"value": value})

    def word(self, source, index):
        return self.op("buffer.load.u64.le",
                       (source, self.const(index * 8, "usize")), "u64")

    def setword(self, output, index, value):
        self.op("buffer.store.u64.le",
                (output, self.const(index * 8, "usize"), value))

    def eq(self, left, value):
        return self.op("compare.eq", (left, self.const(value)), "bool")

    def ne(self, left, value):
        return self.op("compare.ne", (left, self.const(value)), "bool")

    def all(self, *values):
        if not values:
            return self.const(True, "bool")
        result = values[0]
        for value in values[1:]:
            result = self.op("bool.and", (result, value), "bool")
        return result

    def any(self, *values):
        if not values:
            return self.const(False, "bool")
        result = values[0]
        for value in values[1:]:
            result = self.op("bool.or", (result, value), "bool")
        return result

    def isone(self, value, values):
        return self.any(*(self.eq(value, x) for x in values))

    def call(self, name, args, typ=None):
        return self.op("call", args, typ, {"function": name})

    def ret(self, *values):
        self.term = {"op": "ret", "values": list(values)}

    def branch(self, condition, yes, yes_args, no, no_args):
        self.term = {"op": "branch", "cond": condition,
                     "then": {"target": yes.name, "args": list(yes_args)},
                     "else": {"target": no.name, "args": list(no_args)}}

    def jump(self, target, args):
        self.term = {"op": "jump", "target": target.name, "args": list(args)}

    def document(self):
        if self.term is None:
            raise ValueError("unterminated block: " + self.name)
        return {"id": self.name, "params": self.params, "ops": self.ops, "term": self.term}

class Function:
    def __init__(self, name, params, returns, effects):
        self.name, self.returns, self.effects = name, returns, effects
        self.serial, self.blocks = 0, []
        self.entry = self.block("entry", params)

    def block(self, name, params=()):
        block = Block(self, name, params)
        self.blocks.append(block)
        return block

    def document(self):
        return {"name": self.name, "params": self.entry.params, "returns": self.returns,
                "effects": self.effects, "entry": self.entry.name,
                "blocks": [b.document() for b in self.blocks]}

def state_valid():
    f = Function("state_valid", (("s", "readbuf"),), ["bool"], ["read", "trap"])
    b = f.entry
    x = [b.word(b.args["s"], i) for i in range(16)]
    version, owner, db, rev, cg, cs, tg, ts, tp, sg, ss, spc, spt, cancel, pending, last = x
    eqv = lambda a, c: b.op("compare.eq", (a, c), "bool")
    le = lambda a, c: b.op("compare.le", (a, c), "bool")
    ranges = b.all(b.eq(version, 1), b.ne(owner, 0), b.ne(db, 0),
                   le(cs, b.const(4)), le(ts, b.const(5)), le(ss, b.const(8)),
                   le(cancel, b.const(1)), le(last, b.const(3)),
                   le(cg, rev), le(tg, rev), le(sg, rev), le(pending, rev))
    virgin = b.any(b.ne(cg, 0),
                   b.all(b.eq(rev, 0), b.eq(tg, 0), b.eq(sg, 0),
                         b.eq(cs, 0), b.eq(ts, 0), b.eq(ss, 0), b.eq(last, 0)))
    statement_history = b.any(b.ne(tg, 0), b.eq(sg, 0))
    conn_generation = b.any(b.eq(cs, 0), b.ne(cg, 0))
    tx_shape = b.any(
        b.all(b.eq(ts, 0), b.eq(tp, 0), b.eq(cancel, 0)),
        b.all(b.ne(ts, 0), b.ne(tg, 0), b.ne(cg, 0), eqv(tp, cg), b.eq(last, 0)))
    statement_shape = b.any(
        b.all(b.eq(ss, 0), b.eq(spc, 0), b.eq(spt, 0)),
        b.all(b.ne(ss, 0), b.ne(sg, 0), eqv(spc, cg), eqv(spt, tg),
              b.isone(ts, (2, 5))))
    tx_none = b.all(b.eq(ts, 0), b.eq(ss, 0), b.eq(pending, 0))
    tx_begin = b.all(b.eq(ts, 1), b.eq(ss, 0), b.ne(pending, 0))
    stmt_quiet = b.all(b.isone(ss, (0, 2, 4, 5, 7)), b.eq(pending, 0))
    stmt_pending = b.all(b.isone(ss, (1, 3, 6)), b.ne(pending, 0))
    tx_active = b.all(b.eq(ts, 2), b.any(stmt_quiet, stmt_pending))
    tx_ending = b.all(b.isone(ts, (3, 4)), b.eq(ss, 0), b.ne(pending, 0))
    closed = b.all(b.eq(cs, 0), b.isone(ts, (0, 5)), b.eq(ss, 0), b.eq(pending, 0), b.eq(cancel, 0))
    opening = b.all(b.eq(cs, 1), b.eq(ts, 0), b.eq(ss, 0), b.ne(pending, 0))
    opened = b.all(b.eq(cs, 2), b.any(tx_none, tx_begin, tx_active, tx_ending))
    closing = b.all(b.eq(cs, 3), b.eq(ts, 0), b.eq(ss, 0), b.ne(pending, 0))
    quarantine = b.all(b.eq(cs, 4), b.isone(ts, (0, 5)),
                       b.isone(ss, (0, 8)), b.eq(pending, 0))
    b.ret(b.all(ranges, virgin, statement_history, conn_generation, tx_shape,
                statement_shape, b.any(closed, opening, opened, closing, quarantine)))
    return f

def frame_valid():
    f = Function("frame_valid", (("s", "readbuf"),), ["bool"], ["read", "trap"])
    b = f.entry
    fields = f.block("fields", (("s", "readbuf"),))
    bad = f.block("bad")
    length = b.op("buffer.len", (b.args["s"],), "usize")
    match = b.op("compare.eq", (length, b.const(REQUEST_BYTES, "usize")), "bool")
    b.branch(match, fields, (b.args["s"],), bad, ())
    s = fields.args["s"]
    event = fields.word(s, 16)
    legal_event = fields.all(
        fields.op("compare.ge", (event, fields.const(1)), "bool"),
        fields.op("compare.le", (event, fields.const(28)), "bool"))
    fields.ret(fields.all(legal_event, fields.eq(fields.word(s, 24), 0),
                          fields.call("state_valid", (s,), "bool")))
    bad.ret(bad.const(False, "bool"))
    return f

def event_allowed():
    f = Function("event_allowed", (("s", "readbuf"),), ["bool"], ["read", "trap"])
    b = f.entry
    x = [b.word(b.args["s"], i) for i in range(17)]
    cs, ts, ss, cancel, pending, event = x[5], x[7], x[10], x[13], x[14], x[16]
    idle_open = b.all(b.eq(cs, 2), b.eq(ts, 0), b.eq(ss, 0))
    active_empty = b.all(b.eq(ts, 2), b.eq(ss, 0))
    guards = {
        1: b.all(b.eq(cs, 0), b.eq(ts, 0)),
        2: b.eq(cs, 1), 3: b.eq(cs, 1),
        4: idle_open, 5: b.eq(ts, 1), 6: b.eq(ts, 1),
        7: b.all(active_empty, b.eq(cancel, 0)),
        8: b.eq(ss, 1), 9: b.eq(ss, 1),
        10: b.all(b.eq(ts, 2), b.isone(ss, (2, 4)), b.eq(cancel, 0)),
        11: b.eq(ss, 3), 12: b.eq(ss, 3), 13: b.eq(ss, 3),
        14: b.all(b.eq(ts, 2), b.isone(ss, (2, 4, 5, 7))),
        15: b.eq(ss, 6),
        16: b.isone(ts, (1, 2, 3, 4)),
        17: b.all(active_empty, b.eq(cancel, 0)),
        18: b.eq(ts, 3), 19: b.eq(ts, 3), 20: b.eq(ts, 3),
        21: active_empty, 22: b.eq(ts, 4),
        23: idle_open, 24: b.eq(cs, 3),
        25: b.ne(pending, 0), 26: b.eq(cs, 4),
        27: b.all(b.eq(cs, 0), b.eq(ts, 5)),
        28: b.all(b.eq(cs, 0), b.eq(ts, 5)),
    }
    b.ret(b.any(*(b.all(b.eq(event, number), guards[number]) for number in range(1, 29))))
    return f

def cleanup_headroom():
    """Worst-case finite close path, including unknown classification/readback."""
    f = Function("cleanup_headroom", (("s", "readbuf"),), ["u64"], ["read", "trap"])
    b = f.entry
    s = b.args["s"]
    cs, ts, ss = b.word(s, 5), b.word(s, 7), b.word(s, 10)
    choose = lambda condition, yes, no: b.op("select", (condition, yes, no), "u64")
    statement = choose(b.eq(ss, 0), b.const(5), b.const(7))
    statement = choose(b.isone(ss, (1, 3)), b.const(8), statement)
    statement = choose(b.eq(ss, 6), b.const(6), statement)
    opened = choose(b.eq(ts, 0), b.const(3), statement)
    opened = choose(b.isone(ts, (1, 3)), b.const(6), opened)
    opened = choose(b.eq(ts, 4), b.const(4), opened)
    closed = choose(b.eq(ts, 5), b.const(1), b.const(0))
    quarantine = choose(b.eq(ts, 5), b.const(2), b.const(1))
    result = choose(b.eq(cs, 0), closed, opened)
    result = choose(b.eq(cs, 1), b.const(4), result)
    result = choose(b.eq(cs, 3), b.const(2), result)
    result = choose(b.eq(cs, 4), quarantine, result)
    b.ret(result)
    return f

def cleanup_after():
    """Required reserve of the exact admitted post-state; no state is written."""
    f = Function("cleanup_after", (("s", "readbuf"),), ["u64"], ["read", "trap"])
    b = f.entry
    s = b.args["s"]
    event, transaction = b.word(s, 16), b.word(s, 7)
    choose = lambda condition, yes, no: b.op("select", (condition, yes, no), "u64")
    costs = {
        1: 4, 2: 3, 3: 0, 4: 6, 5: 5, 6: 3, 7: 8, 8: 7, 9: 5,
        10: 8, 11: 7, 12: 7, 13: 7, 14: 6, 15: 5, 17: 6, 18: 3,
        19: 5, 20: 3, 21: 4, 22: 3, 23: 2, 24: 0, 27: 0, 28: 0,
    }
    result = b.const(0)
    for number, cost in costs.items():
        result = choose(b.eq(event, number), b.const(cost), result)
    current = b.call("cleanup_headroom", (s,), "u64")
    unknown = choose(b.eq(transaction, 0), b.const(1), b.const(2))
    disposed = choose(b.eq(transaction, 0), b.const(0), b.const(1))
    result = choose(b.eq(event, 16), current, result)
    result = choose(b.eq(event, 25), unknown, result)
    result = choose(b.eq(event, 26), disposed, result)
    b.ret(result)
    return f

def decision():
    f = Function("decision", (("s", "readbuf"),), ["u64"], ["read", "trap"])
    checks = ((17, 1), (18, 2), (19, 3), (20, 4), (21, 6), (22, 9), (23, 14))
    b = f.entry
    for error, (request_index, state_index) in enumerate(checks, 1):
        following = f.block("identity_" + str(error), (("s", "readbuf"),))
        rejected = f.block("error_" + str(error))
        s = b.args["s"]
        same = b.op("compare.eq", (b.word(s, request_index), b.word(s, state_index)), "bool")
        b.branch(same, following, (s,), rejected, ())
        rejected.ret(rejected.const(error))
        b = following
    generations = f.block("generations", (("s", "readbuf"),))
    illegal = f.block("illegal")
    s = b.args["s"]
    b.branch(b.call("event_allowed", (s,), "bool"), generations, (s,), illegal, ())
    illegal.ret(illegal.const(8))
    b = generations
    s = b.args["s"]
    event = b.word(s, 16)
    exhausted = b.any(*(b.all(b.eq(event, action), b.eq(b.word(s, index), MAX_U64))
                        for action, index in ((1, 4), (4, 6), (7, 9))))
    revision = f.block("revision", (("s", "readbuf"),))
    gen_error = f.block("generation_exhausted")
    b.branch(exhausted, gen_error, (), revision, (s,))
    gen_error.ret(gen_error.const(9))
    b = revision
    rev_error, success = f.block("revision_exhausted"), f.block("success")
    remaining = b.op("int.sub.checked", (b.const(MAX_U64), b.word(b.args["s"], 3)), "u64")
    needed = b.call("cleanup_after", (b.args["s"],), "u64")
    exhausted = b.op("compare.le", (remaining, needed), "bool")
    b.branch(exhausted, rev_error, (), success, ())
    rev_error.ret(rev_error.const(10))
    success.ret(success.const(0))
    return f

def apply():
    f = Function("apply", (("s", "readbuf"), ("o", "mutbuf")), [], ["read", "write", "trap"])
    b = f.entry
    s, o = b.args["s"], b.args["o"]
    event = b.word(s, 16)
    rev = b.op("int.add.checked", (b.word(s, 3), b.const(1)), "u64")
    b.setword(o, 4 + 3, rev)
    dispatcher_params = (("s", "readbuf"), ("o", "mutbuf"), ("event", "u64"), ("revision", "u64"))
    current = b
    values = (s, o, event, rev)
    # Each map changes only declared resource fields. Unlisted fields were copied unchanged.
    constants = {
        1: {5: 1}, 2: {5: 2, 14: 0}, 3: {5: 0, 14: 0},
        4: {7: 1, 13: 0, 15: 0}, 5: {7: 2, 14: 0},
        6: {7: 0, 8: 0, 13: 0, 14: 0, 15: 0},
        7: {10: 1}, 8: {10: 2, 14: 0},
        9: {10: 0, 11: 0, 12: 0, 14: 0},
        10: {10: 3}, 11: {10: 4, 14: 0}, 12: {10: 5, 14: 0},
        13: {10: 7, 14: 0}, 14: {10: 6},
        15: {10: 0, 11: 0, 12: 0, 14: 0},
        16: {13: 1}, 17: {7: 3},
        18: {7: 0, 8: 0, 13: 0, 14: 0, 15: 1},
        19: {7: 2, 14: 0},
        20: {7: 0, 8: 0, 13: 0, 14: 0, 15: 2},
        21: {7: 4},
        22: {7: 0, 8: 0, 13: 0, 14: 0, 15: 2},
        23: {5: 3}, 24: {5: 0, 14: 0}, 25: {5: 4, 14: 0},
        26: {5: 0, 10: 0, 11: 0, 12: 0, 13: 0, 14: 0},
        27: {7: 0, 8: 0, 13: 0, 14: 0, 15: 1},
        28: {7: 0, 8: 0, 13: 0, 14: 0, 15: 3},
    }
    requests = {1, 4, 7, 10, 14, 17, 21, 23}
    for event_number in range(1, 29):
        action = f.block("event_" + str(event_number), (("s", "readbuf"), ("o", "mutbuf"), ("revision", "u64")))
        following = f.block("dispatch_" + str(event_number), dispatcher_params) if event_number < 28 else f.block("unreachable_event")
        current.branch(current.eq(values[2], event_number), action,
                       (values[0], values[1], values[3]), following,
                       values if event_number < 28 else ())
        a_s, a_o, a_rev = action.args["s"], action.args["o"], action.args["revision"]
        for index, value in constants[event_number].items():
            action.setword(a_o, 4 + index, action.const(value))
        if event_number in requests:
            action.setword(a_o, 4 + 14, a_rev)
        if event_number in (1, 4, 7):
            generation_index = {1: 4, 4: 6, 7: 9}[event_number]
            generation = action.op("int.add.checked", (action.word(a_s, generation_index), action.const(1)), "u64")
            action.setword(a_o, 4 + generation_index, generation)
        if event_number == 4:
            action.setword(a_o, 4 + 8, action.word(a_s, 4))
        if event_number == 7:
            action.setword(a_o, 4 + 11, action.word(a_s, 4))
            action.setword(a_o, 4 + 12, action.word(a_s, 6))
        if event_number == 25:
            for index, unknown in ((7, 5), (10, 8)):
                old = action.word(a_s, index)
                replacement = action.op("select", (action.eq(old, 0), action.const(0), action.const(unknown)), "u64")
                action.setword(a_o, 4 + index, replacement)
        action.ret()
        current = following
        if event_number < 28:
            values = tuple(current.args[name] for name in ("s", "o", "event", "revision"))
        else:
            current.ret()
    return f

def entry():
    f = Function("sqlite_resource_state", (("s", "readbuf"), ("o", "mutbuf"), ("w", "mutbuf")),
                 ["u32"], ["read", "write", "trap"])
    b = f.entry
    capacity = f.block("capacity", (("s", "readbuf"), ("o", "mutbuf")))
    invalid = f.block("invalid")
    b.branch(b.call("frame_valid", (b.args["s"],), "bool"),
             capacity, (b.args["s"], b.args["o"]), invalid, ())
    invalid.ret(invalid.const((1 << 32) - 1, "u32"))
    b = capacity
    reply = f.block("reply", (("s", "readbuf"), ("o", "mutbuf")))
    short = f.block("short")
    length = b.op("buffer.len", (b.args["o"],), "usize")
    enough = b.op("compare.ge", (length, b.const(REPLY_BYTES, "usize")), "bool")
    b.branch(enough, reply, (b.args["s"], b.args["o"]), short, ())
    short.ret(short.const((1 << 32) - 2, "u32"))
    b = reply
    s, o = b.args["s"], b.args["o"]
    code = b.call("decision", (s,), "u64")
    for index in range(16):
        b.setword(o, 4 + index, b.word(s, index))
    b.setword(o, 0, b.const(1))
    b.setword(o, 1, code)
    b.setword(o, 2, b.word(s, 16))
    change = f.block("change", (("s", "readbuf"), ("o", "mutbuf")))
    finish = f.block("finish", (("o", "mutbuf"),))
    b.branch(b.eq(code, 0), change, (s, o), finish, (o,))
    change.call("apply", (change.args["s"], change.args["o"]))
    change.jump(finish, (change.args["o"],))
    finish.setword(finish.args["o"], 3, finish.word(finish.args["o"], 4 + 14))
    finish.ret(finish.const(REPLY_BYTES, "u32"))
    return f

def document():
    functions = [entry(), frame_valid(), state_valid(), decision(), event_allowed(), apply(),
                 cleanup_headroom(), cleanup_after()]
    return {"schema": "hepta.hia.program.v9", "module": "sqlite_resource_state",
            "functions": [fn.document() for fn in functions]}

def source_bytes():
    return (json.dumps(document(), ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] /
                        "examples/hia_program/sqlite_resource_state.core.hepta")
    args = parser.parse_args()
    data = source_bytes()
    if args.check:
        if args.output.read_bytes() != data:
            raise SystemExit("checked-in Core differs from the data-only authoring source")
        print("Core source bytes match")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(data)
        print(args.output, len(data))

if __name__ == "__main__":
    main()

