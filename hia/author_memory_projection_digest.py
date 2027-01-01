#!/usr/bin/env python3
"""Reproduce the complete Memory projection digest HIA source.

Only the byte-identical standard SHA streaming helpers are imported from the
pinned existing HIA owner. The projection protocol, field parser and framing
are generated here. Generation is not assembly, native execution or admission.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

BASE_COMMIT = "33b63dd09444742fa2329df2c0ab58c54d8f0bc5"
SHA_SOURCE = "hia/control_candidate_digest.hepta"
SHA_SOURCE_DIGEST = "d754b276c6a541c67c9c65122093ad869d9e3aea85f1c0c0ae05b79711b7983b"
SHA_HELPERS = (
    "initialize", "expand", "compress_rounds_0_31", "compress_rounds_32_63",
    "append_u64_be", "append_one_byte", "absorb_bytes", "compress_block",
    "finish_stream",
)
CAPACITY = 1_048_576
HEADER = 64
REPLY = 160
WORKSPACE = 608
MAX_SHA_BYTES = (1 << 61) - 1
MAX_U64 = (1 << 64) - 1
DOMAINS = (
    b"hepta:cognitive:kg-projection-input:v1",
    b"hepta:cognitive:kg-projection-output:v1",
)


class Value:
    def __init__(self, name, kind):
        self.name = name
        self.kind = kind


class Function:
    def __init__(self, name, parameters, result, effects):
        self.name = name
        self.count = 0
        self.lines = []
        self.blocks = {}
        self.edges = []
        self.calls = []
        self.closed = True
        self.result = result
        self.params = self._values(parameters)
        args = ",".join(f"{v.name}:{v.kind}" for v in self.params.values())
        self.lines.append(
            f"fn {name}({args}) -> ({result or ''}) "
            f"effects({','.join(effects)}) entry(entry)"
        )
        self._start("entry", self.params)

    def _values(self, fields):
        result = {}
        for name, kind in fields:
            result[name] = Value(f"v{self.count}", kind)
            self.count += 1
        return result

    def _start(self, name, values):
        if not self.closed or name in self.blocks:
            raise ValueError(f"invalid block boundary {self.name}.{name}")
        self.blocks[name] = tuple(v.kind for v in values.values())
        self.visible = {v.name for v in values.values()}
        self.closed = False
        args = ",".join(f"{v.name}:{v.kind}" for v in values.values())
        self.lines.append(f"block {name}({args})")

    def block(self, name, fields):
        values = self._values(fields)
        self._start(name, values)
        return values

    def _args(self, args):
        if self.closed:
            raise ValueError(f"operation after terminator in {self.name}")
        if any(v.name not in self.visible for v in args):
            raise ValueError(f"non-local SSA use in {self.name}")
        return ",".join(v.name for v in args)

    def op(self, kind, operation, args=(), attributes=None):
        operands = self._args(args)
        result = Value(f"v{self.count}", kind) if kind else None
        if result:
            self.count += 1
            self.visible.add(result.name)
        target = f"{result.name}:{kind}" if result else "_"
        attrs = "" if attributes is None else " " + json.dumps(attributes, separators=(",", ":"))
        self.lines.append(f"  {target} = {operation}({operands}){attrs}")
        return result

    def call(self, kind, name, args):
        self.calls.append((name, tuple(v.kind for v in args), kind))
        return self.op(kind, "call", args, {"function": name})

    def jump(self, name, args=()):
        operands = self._args(args)
        self.edges.append((name, tuple(v.kind for v in args)))
        self.lines.append(f"  jump {name}({operands})")
        self.closed = True

    def branch(self, condition, yes, yes_args, no, no_args=()):
        self._args([condition])
        left = self._args(yes_args)
        right = self._args(no_args)
        self.edges.extend(((yes, tuple(v.kind for v in yes_args)),
                           (no, tuple(v.kind for v in no_args))))
        self.lines.append(f"  branch {condition.name} {yes}({left}) {no}({right})")
        self.closed = True

    def ret(self, value=None):
        args = [] if value is None else [value]
        operands = self._args(args)
        if (value.kind if value else None) != self.result:
            raise ValueError(f"return type mismatch in {self.name}")
        self.lines.append(f"  ret({operands})")
        self.closed = True

    def render(self):
        if not self.closed:
            raise ValueError(f"unterminated function {self.name}")
        for name, kinds in self.edges:
            if self.blocks.get(name) != kinds:
                raise ValueError(f"edge type mismatch {self.name}.{name}: {kinds}")
        return "\n".join(self.lines + ["end"]) + "\n"


def c(f, value, kind="u64"):
    return f.op(kind, "const", (), {"value": value})


def compare(f, relation, left, right):
    return f.op("bool", f"compare.{relation}", [left, right])


def both(f, *values):
    result = values[0]
    for value in values[1:]:
        result = f.op("bool", "bool.and", [result, value])
    return result


def either(f, *values):
    result = values[0]
    for value in values[1:]:
        result = f.op("bool", "bool.or", [result, value])
    return result


def add(f, left, right):
    return f.op(left.kind, "int.add.checked", [left, right])


def sub(f, left, right):
    return f.op(left.kind, "int.sub.checked", [left, right])


def cast(f, value, kind):
    return f.op(kind, "int.cast", [value], {"mode": "checked"})


def read(f, buffer, offset):
    return f.op("u64", "buffer.load.u64.le", [buffer, c(f, offset, "usize")])


def write(f, buffer, offset, value, endian="le"):
    f.op(None, f"buffer.store.u64.{endian}", [buffer, c(f, offset, "usize"), value])


def eq(f, value, number):
    return compare(f, "eq", value, c(f, number, value.kind))


def select(f, test, yes, no):
    return f.op(yes.kind, "select", [test, yes, no])


def field_kind():
    f = Function("field_kind", [("phase", "u64"), ("field", "u64")], "u64", [])
    p = f.params
    f.branch(eq(f, p["phase"], 0), "scope", [p["field"]], "rows", list(p.values()))
    p = f.block("scope", [("field", "u64")])
    f.ret(select(f, eq(f, p["field"], 0), c(f, 0), c(f, 3)))
    p = f.block("rows", [("phase", "u64"), ("field", "u64")])
    f.branch(eq(f, p["phase"], 1), "head", [p["field"]], "output", list(p.values()))
    p = f.block("head", [("field", "u64")])
    kind = select(f, eq(f, p["field"], 1), c(f, 1), c(f, 0))
    f.ret(select(f, compare(f, "lt", p["field"], c(f, 6)), kind, c(f, 3)))
    p = f.block("output", [("phase", "u64"), ("field", "u64")])
    f.branch(eq(f, p["phase"], 2), "node", [p["field"]], "edge_or_done", list(p.values()))
    p = f.block("node", [("field", "u64")])
    numeric = either(f, *(eq(f, p["field"], n) for n in (4, 7, 9)))
    kind = select(f, numeric, c(f, 1), c(f, 0))
    kind = select(f, eq(f, p["field"], 5), c(f, 2), kind)
    f.ret(select(f, compare(f, "lt", p["field"], c(f, 10)), kind, c(f, 3)))
    p = f.block("edge_or_done", [("phase", "u64"), ("field", "u64")])
    numeric = either(f, *(eq(f, p["field"], n) for n in (5, 8, 10)))
    kind = select(f, numeric, c(f, 1), c(f, 0))
    kind = select(f, eq(f, p["field"], 6), c(f, 2), kind)
    valid = both(f, eq(f, p["phase"], 3), compare(f, "lt", p["field"], c(f, 11)))
    f.ret(select(f, valid, kind, c(f, 3)))
    return f


def state_valid():
    f = Function("projection_state_valid", [("work", "mutbuf")], "bool", ["read", "trap"])
    w = f.params["work"]
    total, have = read(f, w, 16), read(f, w, 176)
    good = both(f, compare(f, "le", total, c(f, MAX_SHA_BYTES)),
                compare(f, "le", have, c(f, 7)))
    f.branch(good, "layout", [w], "invalid", [])
    w = f.block("layout", [("work", "mutbuf")])["work"]
    version, life, total, used, domain, sequence, typed = [read(f, w, n) for n in (0, 8, 16, 24, 32, 40, 48)]
    phase, row, field, stage, remaining, accum, have, first, second = [
        read(f, w, n) for n in (128, 136, 144, 152, 160, 168, 176, 184, 192)
    ]
    kind = f.call("u64", "field_kind", [phase, field])
    done = eq(f, phase, 4)
    scope = both(f, eq(f, phase, 0), eq(f, row, 0), eq(f, field, 0))
    first_row = both(f, either(f, eq(f, phase, 1), eq(f, phase, 2)),
                     compare(f, "lt", row, first))
    edge_row = both(f, eq(f, phase, 3), compare(f, "lt", row, second))
    row_valid = either(f, scope, first_row, edge_row, both(f, done, eq(f, row, 0), eq(f, field, 0)))
    phase_valid = either(
        f, scope, done,
        both(f, eq(f, domain, 1), eq(f, phase, 1)),
        both(f, eq(f, domain, 2), either(f, eq(f, phase, 2), eq(f, phase, 3))),
    )
    shift = f.op("u64", "int.mul.checked", [have, c(f, 8)])
    high = f.op("u64", "int.shr.checked", [accum, shift])
    scalar = both(f, eq(f, stage, 0), eq(f, remaining, 0), eq(f, high, 0))
    text = both(f, eq(f, stage, 1), eq(f, kind, 0),
                compare(f, "gt", remaining, c(f, 0)), eq(f, have, 0), eq(f, accum, 0))
    option = both(f, eq(f, stage, 2), eq(f, kind, 2), eq(f, remaining, 0),
                  eq(f, have, 0), eq(f, accum, 0))
    done_shape = both(f, done, eq(f, stage, 0), eq(f, remaining, 0),
                      eq(f, accum, 0), eq(f, have, 0))
    active_shape = both(f, compare(f, "lt", kind, c(f, 3)), either(f, scalar, text, option))
    reserved = [eq(f, read(f, w, n), 0) for n in [56] + list(range(200, 320, 8))]
    valid = both(
        f, eq(f, version, 1), eq(f, life, 1),
        either(f, eq(f, domain, 1), eq(f, domain, 2)),
        either(f, eq(f, domain, 2), eq(f, second, 0)),
        compare(f, "gt", sequence, c(f, 0)), compare(f, "lt", sequence, c(f, MAX_U64)),
        compare(f, "le", typed, total),
        compare(f, "eq", used, f.op("u64", "bit.and", [total, c(f, 63)])),
        compare(f, "le", remaining, sub(f, c(f, MAX_SHA_BYTES), total)),
        row_valid, phase_valid, either(f, done_shape, active_shape), *reserved,
    )
    f.ret(valid)
    f.block("invalid", [])
    f.ret(c(f, False, "bool"))
    return f


def begin_projection(memo=False):
    params = [("work", "mutbuf"), ("domain", "u64"), ("first", "u64"), ("second", "u64")]
    f = Function("begin_projection_cached" if memo else "begin_projection", params, None, ["read", "write", "trap"])
    p = f.params
    f.op(None, "buffer.fill_range", [p["work"], c(f, 0, "usize"),
                                    c(f, WORKSPACE, "usize"), c(f, 0, "u8")])
    for offset, value in ((0, c(f, 1)), (8, c(f, 1)), (32, p["domain"]),
                          (40, c(f, 1)), (184, p["first"]), (192, p["second"])):
        write(f, p["work"], offset, value)
    f.call(None, "initialize", [p["work"]])
    if memo:
        f.call(None, "memo_begin", [p["work"]])
    f.branch(eq(f, p["domain"], 1), "input", [p["work"]], "output", [p["work"]])
    for name, domain in zip(("input", "output"), DOMAINS, strict=True):
        w = f.block(name, [("work", "mutbuf")])["work"]
        f.call(None, "memo_append_u64_be" if memo else "projection_append_u64_be", [w, c(f, len(domain))])
        for byte in domain:
            f.call(None, "memo_append_one_byte" if memo else "append_one_byte", [w, c(f, byte, "u8")])
        f.ret()
    return f



def stream_helpers():
    # These private helpers copy the same admitted stream in whole words when
    # both extents permit it. Compression, padding and split-word behavior use
    # the unchanged complete SHA helpers retained below.
    functions = []
    fields = [
        ("source", "readbuf"), ("work", "mutbuf"), ("position", "usize"),
        ("end", "usize"), ("used", "u64"), ("total", "u64"),
    ]
    f = Function("projection_absorb_bytes",
                 fields[:2] + [("start", "usize"), ("length", "usize")],
                 None, ["read", "write", "trap"])
    p = f.params
    end = add(f, p["start"], p["length"])
    f.jump("loop", [p["source"], p["work"], p["start"], end,
                    read(f, p["work"], 24), read(f, p["work"], 16)])
    p = f.block("loop", fields)
    f.branch(compare(f, "lt", p["position"], p["end"]), "width", list(p.values()),
             "done", [p["work"], p["used"], p["total"]])
    p = f.block("width", fields)
    wide = both(f, compare(f, "ge", sub(f, p["end"], p["position"]), c(f, 8, "usize")),
                compare(f, "le", p["used"], c(f, 56)))
    f.branch(wide, "word", list(p.values()), "byte", list(p.values()))
    for label, step in (("word", 8), ("byte", 1)):
        p = f.block(label, fields)
        destination = add(f, cast(f, p["used"], "usize"), c(f, 64, "usize"))
        if step == 8:
            value = f.op("u64", "buffer.load.u64.le", [p["source"], p["position"]])
            f.op(None, "buffer.store.u64.le", [p["work"], destination, value])
        else:
            value = f.op("u8", "buffer.load", [p["source"], p["position"]])
            f.op(None, "buffer.store", [p["work"], destination, value])
        f.jump("advance", [p["source"], p["work"], add(f, p["position"], c(f, step, "usize")),
                           p["end"], add(f, p["used"], c(f, step)),
                           add(f, p["total"], c(f, step))])
    p = f.block("advance", fields)
    f.branch(eq(f, p["used"], 64), "compress", list(p.values()), "loop", list(p.values()))
    p = f.block("compress", fields)
    f.call(None, "compress_block", [p["work"]])
    f.jump("loop", [p["source"], p["work"], p["position"], p["end"], c(f, 0), p["total"]])
    p = f.block("done", [("work", "mutbuf"), ("used", "u64"), ("total", "u64")])
    write(f, p["work"], 16, p["total"])
    write(f, p["work"], 24, p["used"])
    f.ret()
    functions.append(f)

    fields = [("work", "mutbuf"), ("value", "u64")]
    f = Function("projection_append_u64_be", fields, None, ["read", "write", "trap"])
    p = f.params
    used = read(f, p["work"], 24)
    f.branch(compare(f, "le", used, c(f, 56)),
             "word", list(p.values()) + [used], "split", list(p.values()))
    p = f.block("word", fields + [("used", "u64")])
    destination = add(f, cast(f, p["used"], "usize"), c(f, 64, "usize"))
    f.op(None, "buffer.store.u64.be", [p["work"], destination, p["value"]])
    used = add(f, p["used"], c(f, 8))
    total = add(f, read(f, p["work"], 16), c(f, 8))
    f.branch(eq(f, used, 64), "compress", [p["work"], total],
             "done", [p["work"], used, total])
    p = f.block("compress", [("work", "mutbuf"), ("total", "u64")])
    f.call(None, "compress_block", [p["work"]])
    f.jump("done", [p["work"], c(f, 0), p["total"]])
    p = f.block("done", [("work", "mutbuf"), ("used", "u64"), ("total", "u64")])
    write(f, p["work"], 16, p["total"])
    write(f, p["work"], 24, p["used"])
    f.ret()
    p = f.block("split", fields)
    f.call(None, "append_u64_be", list(p.values()))
    f.ret()
    functions.append(f)
    return functions


def frame_number(memo=False):
    f = Function("frame_number_cached" if memo else "frame_number", [("work", "mutbuf"), ("bits", "u64")],
                 None, ["read", "write", "trap"])
    p = f.params
    f.call(None, "memo_append_u64_be" if memo else "projection_append_u64_be", [p["work"], c(f, 8)])
    f.call(None, "memo_append_u64_be" if memo else "projection_append_u64_be", [p["work"], p["bits"]])
    f.ret()
    return f


def reply():
    f = Function("projection_reply", [("output", "mutbuf"), ("work", "mutbuf"), ("action", "u64")],
                 None, ["read", "write", "trap"])
    p = f.params
    f.op(None, "buffer.fill_range", [p["output"], c(f, 0, "usize"),
                                    c(f, REPLY, "usize"), c(f, 0, "u8")])
    write(f, p["output"], 0, c(f, 1))
    write(f, p["output"], 8, p["action"])
    for destination, origin in ((16, 40), (24, 32), (32, 48), (40, 16), (48, 128),
                                (56, 136), (64, 144), (72, 152), (80, 160), (88, 176),
                                (96, 184), (104, 192), (144, 8)):
        write(f, p["output"], destination, read(f, p["work"], origin))
    f.branch(eq(f, read(f, p["work"], 8), 2), "digest", [p["output"], p["work"]], "done", [])
    p = f.block("digest", [("output", "mutbuf"), ("work", "mutbuf")])
    for source, destination in zip(range(320, 352, 8), range(112, 144, 8), strict=True):
        write(f, p["output"], destination, read(f, p["work"], source), "be")
    f.jump("done")
    f.block("done", [])
    f.ret()
    return f


PARSER_FIELDS = [
    ("source", "readbuf"), ("work", "mutbuf"), ("commit", "bool"),
    ("position", "usize"), ("end", "usize"), ("phase", "u64"),
    ("row", "u64"), ("field", "u64"), ("stage", "u64"),
    ("remaining", "u64"), ("accum", "u64"), ("have", "u64"), ("total", "u64"),
]
PARSER_NAMES = [name for name, _ in PARSER_FIELDS]


def values(p):
    return [p[name] for name in PARSER_NAMES]


def changed(p, **updates):
    return p | updates


# Complete-row fast path. Failure to prove a whole row returns to the original
# streaming parser without changing its error order or any mutable byte.
FAST_ROW_FIELDS = {
    1: ("text", "number", "text", "text", "text", "text"),
    2: ("text", "text", "text", "text", "number", "optional",
        "text", "number", "text", "number"),
    3: ("text", "text", "text", "text", "text", "number",
        "optional", "text", "number", "text", "number"),
}
FAST_PROBE_FIELDS = [
    ("source", "readbuf"), ("position", "usize"), ("start", "usize"),
    ("total", "u64"), ("none", "u64"),
]
FAST_COMMIT_FIELDS = [
    ("source", "readbuf"), ("work", "mutbuf"), ("position", "usize"),
]


def fast_probe_values(p):
    return [p[name] for name, _ in FAST_PROBE_FIELDS]


def fast_commit_values(p):
    return [p[name] for name, _ in FAST_COMMIT_FIELDS]


def fast_row_probe(phase):
    f = Function(f"projection_fast_row_probe_{phase}", [
        ("source", "readbuf"), ("start", "usize"), ("total", "u64"),
    ], "u64", ["read", "trap"])
    p = f.params | {"position": f.params["start"], "none": c(f, 0)}
    f.jump("field_0", fast_probe_values(p))
    schema = FAST_ROW_FIELDS[phase]
    for index, kind in enumerate(schema):
        name, following = f"field_{index}", f"field_{index + 1}"
        p = f.block(name, FAST_PROBE_FIELDS)
        left = sub(f, f.op("usize", "buffer.len", [p["source"]]), p["position"])
        need = 1 if kind == "optional" else 8
        f.branch(compare(f, "ge", left, c(f, need, "usize")),
                 name + "_read", fast_probe_values(p), "slow", [])
        p = f.block(name + "_read", FAST_PROBE_FIELDS)
        if kind == "text":
            length = f.op("u64", "buffer.load.u64.le", [p["source"], p["position"]])
            p = changed(p, position=add(f, p["position"], c(f, 8, "usize")))
            left = cast(f, sub(f, f.op("usize", "buffer.len", [p["source"]]), p["position"]), "u64")
            f.branch(compare(f, "le", length, left), name + "_text",
                     fast_probe_values(p) + [length], "slow", [])
            p = f.block(name + "_text", FAST_PROBE_FIELDS + [("length", "u64")])
            p = changed(p, position=add(f, p["position"], cast(f, p["length"], "usize")))
            f.jump(following, fast_probe_values(p))
        elif kind == "number":
            f.jump(following, fast_probe_values(changed(
                p, position=add(f, p["position"], c(f, 8, "usize")))))
        else:
            tag = f.op("u8", "buffer.load", [p["source"], p["position"]])
            p = changed(p, position=add(f, p["position"], c(f, 1, "usize")))
            f.branch(eq(f, tag, 0), following,
                     fast_probe_values(changed(p, none=c(f, 1))),
                     name + "_some", fast_probe_values(p) + [tag])
            p = f.block(name + "_some", FAST_PROBE_FIELDS + [("tag", "u8")])
            left = sub(f, f.op("usize", "buffer.len", [p["source"]]), p["position"])
            valid = both(f, eq(f, p["tag"], 1),
                         compare(f, "ge", left, c(f, 8, "usize")))
            f.branch(valid, following,
                     fast_probe_values(changed(p, position=add(f, p["position"], c(f, 8, "usize")))),
                     "slow", [])
    p = f.block(f"field_{len(schema)}", FAST_PROBE_FIELDS)
    extra = c(f, 8) if phase == 1 else select(f, eq(f, p["none"], 1), c(f, 39), c(f, 31))
    canonical = add(f, cast(f, sub(f, p["position"], p["start"]), "u64"), extra)
    room = compare(f, "le", p["total"], sub(f, c(f, MAX_SHA_BYTES), canonical))
    encoded = f.op("u64", "bit.or", [
        f.op("u64", "int.shl.checked", [cast(f, p["position"], "u64"), c(f, 1)]), p["none"],
    ])
    f.branch(room, "yes", [encoded], "slow", [])
    p = f.block("yes", [("encoded", "u64")])
    f.ret(p["encoded"])
    f.block("slow", [])
    f.ret(c(f, 0))
    return f


def fast_row_commit(phase, memo=False):
    suffix = "_cached" if memo else ""
    f = Function(f"projection_fast_row_commit_{phase}{suffix}",
                 FAST_COMMIT_FIELDS, None, ["read", "write", "trap"])
    p = f.params
    f.jump("field_0", fast_commit_values(p))
    append = "memo_append_u64_be" if memo else "projection_append_u64_be"
    absorb = "memo_absorb_bytes" if memo else "projection_absorb_bytes"
    frame = "frame_number_cached" if memo else "frame_number"
    schema = FAST_ROW_FIELDS[phase]
    for index, kind in enumerate(schema):
        name, following = f"field_{index}", f"field_{index + 1}"
        p = f.block(name, FAST_COMMIT_FIELDS)
        if kind == "text":
            length = f.op("u64", "buffer.load.u64.le", [p["source"], p["position"]])
            position = add(f, p["position"], c(f, 8, "usize"))
            f.call(None, append, [p["work"], length])
            count = cast(f, length, "usize")
            f.call(None, absorb, [p["source"], p["work"], position, count])
            f.jump(following, fast_commit_values(changed(p, position=add(f, position, count))))
        elif kind == "number":
            number = f.op("u64", "buffer.load.u64.le", [p["source"], p["position"]])
            f.call(None, frame, [p["work"], number])
            f.jump(following, fast_commit_values(changed(
                p, position=add(f, p["position"], c(f, 8, "usize")))))
        else:
            tag = f.op("u8", "buffer.load", [p["source"], p["position"]])
            p = changed(p, position=add(f, p["position"], c(f, 1, "usize")))
            f.branch(eq(f, tag, 0), name + "_none", fast_commit_values(p),
                     name + "_some", fast_commit_values(p))
            p = f.block(name + "_none", FAST_COMMIT_FIELDS)
            f.call(None, frame, [p["work"], c(f, 1 << 63)])
            f.jump(following, fast_commit_values(p))
            p = f.block(name + "_some", FAST_COMMIT_FIELDS)
            number = f.op("u64", "buffer.load.u64.le", [p["source"], p["position"]])
            f.call(None, frame, [p["work"], number])
            f.jump(following, fast_commit_values(changed(
                p, position=add(f, p["position"], c(f, 8, "usize")))))
    f.block(f"field_{len(schema)}", FAST_COMMIT_FIELDS)
    f.ret()
    return f


def parser(memo=False):
    f = Function("projection_chunk_cached" if memo else "projection_chunk", [
        ("source", "readbuf"), ("work", "mutbuf"), ("commit", "bool"),
    ], "bool", ["read", "write", "trap"])
    p = f.params | {
        "position": c(f, HEADER, "usize"),
        "end": f.op("usize", "buffer.len", [f.params["source"]]),
    }
    for key, offset in (("phase", 128), ("row", 136), ("field", 144), ("stage", 152),
                        ("remaining", 160), ("accum", 168), ("have", 176), ("total", 16)):
        p[key] = read(f, p["work"], offset)
    f.jump("scan", values(p))

    p = f.block("scan", PARSER_FIELDS)
    f.branch(compare(f, "lt", p["position"], p["end"]), "maybe_fast_row", values(p), "finish", values(p))
    p = f.block("maybe_fast_row", PARSER_FIELDS)
    ready = both(f, compare(f, "ge", p["phase"], c(f, 1)),
                 compare(f, "le", p["phase"], c(f, 3)), eq(f, p["field"], 0),
                 eq(f, p["stage"], 0), eq(f, p["have"], 0),
                 eq(f, p["remaining"], 0), eq(f, p["accum"], 0))
    f.branch(ready, "fast_dispatch", values(p), "body", values(p))
    p = f.block("fast_dispatch", PARSER_FIELDS)
    f.branch(eq(f, p["phase"], 1), "fast_probe_1", values(p), "fast_output", values(p))
    p = f.block("fast_output", PARSER_FIELDS)
    f.branch(eq(f, p["phase"], 2), "fast_probe_2", values(p), "fast_probe_3", values(p))
    for phase in (1, 2, 3):
        p = f.block(f"fast_probe_{phase}", PARSER_FIELDS)
        encoded = f.call("u64", f"projection_fast_row_probe_{phase}",
                         [p["source"], p["position"], p["total"]])
        f.branch(compare(f, "gt", encoded, c(f, 0)), "fast_valid",
                 values(p) + [encoded], "body", values(p))
    fields = PARSER_FIELDS + [("encoded", "u64")]
    p = f.block("fast_valid", fields)
    f.branch(p["commit"], "fast_commit_dispatch", values(p) + [p["encoded"]],
             "fast_after", values(p) + [p["encoded"]])
    p = f.block("fast_commit_dispatch", fields)
    f.branch(eq(f, p["phase"], 1), "fast_commit_1", values(p) + [p["encoded"]],
             "fast_commit_output", values(p) + [p["encoded"]])
    p = f.block("fast_commit_output", fields)
    f.branch(eq(f, p["phase"], 2), "fast_commit_2", values(p) + [p["encoded"]],
             "fast_commit_3", values(p) + [p["encoded"]])
    for phase in (1, 2, 3):
        p = f.block(f"fast_commit_{phase}", fields)
        f.call(None, f"projection_fast_row_commit_{phase}" + ("_cached" if memo else ""),
               [p["source"], p["work"], p["position"]])
        f.jump("fast_after", values(p) + [p["encoded"]])
    p = f.block("fast_after", fields)
    position = cast(f, f.op("u64", "int.shr.checked", [p["encoded"], c(f, 1)]), "usize")
    none = f.op("u64", "bit.and", [p["encoded"], c(f, 1)])
    extra = select(f, eq(f, p["phase"], 1), c(f, 8),
                   select(f, eq(f, none, 1), c(f, 39), c(f, 31)))
    total = add(f, p["total"], add(f, cast(f, sub(f, position, p["position"]), "u64"), extra))
    f.jump("next_row", values(changed(p, position=position, total=total)))
    p = f.block("body", PARSER_FIELDS)
    f.branch(eq(f, p["phase"], 4), "invalid", [], "choose_stage", values(p))
    p = f.block("choose_stage", PARSER_FIELDS)
    f.branch(eq(f, p["stage"], 1), "text", values(p), "choose_option", values(p))
    p = f.block("choose_option", PARSER_FIELDS)
    f.branch(eq(f, p["stage"], 2), "option_tag", values(p), "scalar", values(p))

    p = f.block("text", PARSER_FIELDS)
    available = cast(f, sub(f, p["end"], p["position"]), "u64")
    take = select(f, compare(f, "lt", p["remaining"], available), p["remaining"], available)
    take = cast(f, take, "usize")
    args = values(p) + [take]
    f.branch(p["commit"], "text_hash", args, "text_after", args)
    p = f.block("text_hash", PARSER_FIELDS + [("take", "usize")])
    f.call(None, "memo_absorb_bytes" if memo else "projection_absorb_bytes", [p["source"], p["work"], p["position"], p["take"]])
    f.jump("text_after", values(p) + [p["take"]])
    p = f.block("text_after", PARSER_FIELDS + [("take", "usize")])
    take = cast(f, p["take"], "u64")
    p = changed(p, position=add(f, p["position"], p["take"]),
                remaining=sub(f, p["remaining"], take), total=add(f, p["total"], take))
    f.branch(eq(f, p["remaining"], 0), "advance", values(p), "scan", values(p))

    p = f.block("option_tag", PARSER_FIELDS)
    tag = f.op("u8", "buffer.load", [p["source"], p["position"]])
    p = changed(p, position=add(f, p["position"], c(f, 1, "usize")))
    f.branch(eq(f, tag, 0), "none_value", values(p), "some_tag", values(p) + [tag])
    p = f.block("none_value", PARSER_FIELDS)
    f.jump("number_guard", values(changed(p, accum=c(f, 1 << 63), have=c(f, 8))))
    p = f.block("some_tag", PARSER_FIELDS + [("tag", "u8")])
    next_p = changed(p, stage=c(f, 0), accum=c(f, 0), have=c(f, 0))
    f.branch(eq(f, p["tag"], 1), "scan", values(next_p), "invalid", [])

    p = f.block("scalar", PARSER_FIELDS)
    wide = both(f, eq(f, p["have"], 0),
                compare(f, "ge", sub(f, p["end"], p["position"]), c(f, 8, "usize")))
    f.branch(wide, "scalar_word", values(p), "scalar_byte", values(p))
    p = f.block("scalar_word", PARSER_FIELDS)
    word = f.op("u64", "buffer.load.u64.le", [p["source"], p["position"]])
    p = changed(p, position=add(f, p["position"], c(f, 8, "usize")),
                accum=f.op("u64", "bit.or", [p["accum"], word]), have=c(f, 8))
    f.jump("scalar_complete", values(p))
    p = f.block("scalar_byte", PARSER_FIELDS)
    byte = cast(f, f.op("u8", "buffer.load", [p["source"], p["position"]]), "u64")
    shift = f.op("u64", "int.mul.checked", [p["have"], c(f, 8)])
    part = f.op("u64", "int.shl.checked", [byte, shift])
    p = changed(p, position=add(f, p["position"], c(f, 1, "usize")),
                accum=f.op("u64", "bit.or", [p["accum"], part]),
                have=add(f, p["have"], c(f, 1)))
    f.branch(eq(f, p["have"], 8), "scalar_complete", values(p), "scan", values(p))
    p = f.block("scalar_complete", PARSER_FIELDS)
    kind = f.call("u64", "field_kind", [p["phase"], p["field"]])
    f.branch(eq(f, kind, 0), "text_length_guard", values(p), "number_guard", values(p))

    p = f.block("text_length_guard", PARSER_FIELDS)
    room = compare(f, "le", p["total"], c(f, MAX_SHA_BYTES - 8))
    f.branch(room, "text_length_size", values(p), "invalid", [])
    p = f.block("text_length_size", PARSER_FIELDS)
    available = sub(f, c(f, MAX_SHA_BYTES - 8), p["total"])
    f.branch(compare(f, "le", p["accum"], available), "text_length_valid", values(p), "invalid", [])
    p = f.block("text_length_valid", PARSER_FIELDS)
    f.branch(p["commit"], "text_length_hash", values(p), "text_length_after", values(p))
    p = f.block("text_length_hash", PARSER_FIELDS)
    f.call(None, "memo_append_u64_be" if memo else "projection_append_u64_be", [p["work"], p["accum"]])
    f.jump("text_length_after", values(p))
    p = f.block("text_length_after", PARSER_FIELDS)
    p = changed(p, total=add(f, p["total"], c(f, 8)), remaining=p["accum"],
                accum=c(f, 0), have=c(f, 0), stage=c(f, 1))
    f.branch(eq(f, p["remaining"], 0), "advance", values(p), "scan", values(p))

    p = f.block("number_guard", PARSER_FIELDS)
    f.branch(compare(f, "le", p["total"], c(f, MAX_SHA_BYTES - 16)),
             "number_valid", values(p), "invalid", [])
    p = f.block("number_valid", PARSER_FIELDS)
    f.branch(p["commit"], "number_hash", values(p), "number_after", values(p))
    p = f.block("number_hash", PARSER_FIELDS)
    f.call(None, "frame_number_cached" if memo else "frame_number", [p["work"], p["accum"]])
    f.jump("number_after", values(p))
    p = f.block("number_after", PARSER_FIELDS)
    p = changed(p, total=add(f, p["total"], c(f, 16)), accum=c(f, 0),
                have=c(f, 0), remaining=c(f, 0), stage=c(f, 0))
    f.jump("advance", values(p))

    p = f.block("advance", PARSER_FIELDS)
    f.branch(eq(f, p["phase"], 0), "first_count_guard", values(p), "next_field", values(p))
    p = f.block("next_field", PARSER_FIELDS)
    limit = select(f, eq(f, p["phase"], 1), c(f, 6),
                   select(f, eq(f, p["phase"], 2), c(f, 10), c(f, 11)))
    next_field = add(f, p["field"], c(f, 1))
    f.branch(compare(f, "lt", next_field, limit),
             "new_field", values(changed(p, field=next_field)), "next_row", values(p))
    p = f.block("next_row", PARSER_FIELDS)
    row_count = select(f, eq(f, p["phase"], 3), read(f, p["work"], 192), read(f, p["work"], 184))
    next_row = add(f, p["row"], c(f, 1))
    f.branch(compare(f, "lt", next_row, row_count),
             "new_field", values(changed(p, row=next_row, field=c(f, 0))),
             "rows_finished", values(p))
    p = f.block("rows_finished", PARSER_FIELDS)
    f.branch(eq(f, p["phase"], 2), "edge_count_guard", values(p), "complete", values(p))

    for prefix, offset in (("first", 184), ("edge", 192)):
        p = f.block(f"{prefix}_count_guard", PARSER_FIELDS)
        f.branch(compare(f, "le", p["total"], c(f, MAX_SHA_BYTES - 16)),
                 f"{prefix}_count_valid", values(p), "invalid", [])
        p = f.block(f"{prefix}_count_valid", PARSER_FIELDS)
        f.branch(p["commit"], f"{prefix}_count_hash", values(p),
                 f"{prefix}_count_after", values(p))
        p = f.block(f"{prefix}_count_hash", PARSER_FIELDS)
        f.call(None, "frame_number_cached" if memo else "frame_number", [p["work"], read(f, p["work"], offset)])
        f.jump(f"{prefix}_count_after", values(p))
        p = f.block(f"{prefix}_count_after", PARSER_FIELDS)
        p = changed(p, total=add(f, p["total"], c(f, 16)))
        if prefix == "first":
            f.branch(eq(f, read(f, p["work"], 32), 1),
                     "heads_begin", values(p), "nodes_begin", values(p))
        else:
            f.branch(compare(f, "gt", read(f, p["work"], 192), c(f, 0)),
                     "new_field", values(changed(p, phase=c(f, 3), row=c(f, 0), field=c(f, 0))),
                     "complete", values(p))

    p = f.block("heads_begin", PARSER_FIELDS)
    f.branch(compare(f, "gt", read(f, p["work"], 184), c(f, 0)),
             "new_field", values(changed(p, phase=c(f, 1), row=c(f, 0), field=c(f, 0))),
             "complete", values(p))
    p = f.block("nodes_begin", PARSER_FIELDS)
    f.branch(compare(f, "gt", read(f, p["work"], 184), c(f, 0)),
             "new_field", values(changed(p, phase=c(f, 2), row=c(f, 0), field=c(f, 0))),
             "edge_count_guard", values(p))

    p = f.block("new_field", PARSER_FIELDS)
    kind = f.call("u64", "field_kind", [p["phase"], p["field"]])
    stage = select(f, eq(f, kind, 2), c(f, 2), c(f, 0))
    f.jump("scan", values(changed(p, stage=stage, remaining=c(f, 0), accum=c(f, 0), have=c(f, 0))))
    p = f.block("complete", PARSER_FIELDS)
    f.jump("scan", values(changed(p, phase=c(f, 4), row=c(f, 0), field=c(f, 0),
                                stage=c(f, 0), remaining=c(f, 0), accum=c(f, 0), have=c(f, 0))))

    p = f.block("finish", PARSER_FIELDS)
    f.branch(p["commit"], "commit_check", values(p), "yes", [])
    p = f.block("commit_check", PARSER_FIELDS)
    f.branch(compare(f, "eq", read(f, p["work"], 16), p["total"]),
             "commit_state", values(p), "invalid", [])
    p = f.block("commit_state", PARSER_FIELDS)
    for name, offset in (("phase", 128), ("row", 136), ("field", 144), ("stage", 152),
                         ("remaining", 160), ("accum", 168), ("have", 176)):
        write(f, p["work"], offset, p[name])
    f.jump("yes")
    f.block("yes", [])
    f.ret(c(f, True, "bool"))
    f.block("invalid", [])
    f.ret(c(f, False, "bool"))
    return f


IO_FIELDS = [("source", "readbuf"), ("output", "mutbuf"), ("work", "mutbuf")]


def io(p):
    return [p[name] for name, _ in IO_FIELDS]


def entry(memo=None):
    f = Function("projection_cached" if memo else "projection_stateless", IO_FIELDS, "u32", ["read", "write", "trap"])
    p = f.params
    source_len = f.op("usize", "buffer.len", [p["source"]])
    output_len = f.op("usize", "buffer.len", [p["output"]])
    work_len = f.op("usize", "buffer.len", [p["work"]])
    valid = both(
        f, compare(f, "ge", source_len, c(f, HEADER, "usize")),
        compare(f, "le", source_len, c(f, CAPACITY, "usize")),
        compare(f, "le", output_len, c(f, CAPACITY, "usize")),
        compare(f, "le", work_len, c(f, memo.MAX_WORKSPACE if memo else CAPACITY, "usize")),
    )
    f.branch(valid, "header", io(p), "invalid", [])
    p = f.block("header", IO_FIELDS)
    version, action, domain, second, payload = [read(f, p["source"], n) for n in (0, 8, 16, 40, 48)]
    exact_payload = cast(f, sub(f, f.op("usize", "buffer.len", [p["source"]]),
                               c(f, HEADER, "usize")), "u64")
    is_chunk = eq(f, action, 2)
    body_shape = either(
        f, both(f, is_chunk, compare(f, "gt", payload, c(f, 0))),
        both(f, either(f, eq(f, action, 1), eq(f, action, 3)), eq(f, payload, 0)),
    )
    valid = both(f, eq(f, version, memo.CACHED_MAGIC if memo else 1), either(f, eq(f, domain, 1), eq(f, domain, 2)),
                 either(f, eq(f, domain, 2), eq(f, second, 0)),
                 compare(f, "eq", payload, exact_payload), body_shape)
    f.branch(valid, "capacity", io(p), "invalid", [])
    p = f.block("capacity", IO_FIELDS)
    room = both(f, compare(f, "ge", f.op("usize", "buffer.len", [p["output"]]), c(f, REPLY, "usize")),
                compare(f, "ge", f.op("usize", "buffer.len", [p["work"]]), c(f, memo.BASE + memo.DESCRIPTOR_START if memo else WORKSPACE, "usize")))
    f.branch(room, "memo_admit" if memo else "dispatch", io(p), "short", [])
    if memo:
        p = f.block("memo_admit", IO_FIELDS)
        admitted = f.call("bool", "memo_admit", [p["work"], c(f, memo.BASE, "usize")])
        f.branch(admitted, "dispatch", io(p), "invalid", [])
    p = f.block("dispatch", IO_FIELDS)
    f.branch(eq(f, read(f, p["source"], 8), 1), "begin_check", io(p), "state_check", io(p))

    p = f.block("begin_check", IO_FIELDS)
    ready = eq(f, read(f, p["work"], 0), 0)
    if memo:
        ready = either(f, ready, both(f, eq(f, read(f, p["work"], 0), 1), eq(f, read(f, p["work"], 8), 2)))
    fresh = both(f, ready, eq(f, read(f, p["source"], 24), 0), eq(f, read(f, p["source"], 56), 0))
    f.branch(fresh, "begin", io(p), "invalid", [])
    p = f.block("begin", IO_FIELDS)
    f.call(None, "begin_projection_cached" if memo else "begin_projection", [p["work"], read(f, p["source"], 16),
                                      read(f, p["source"], 32), read(f, p["source"], 40)])
    f.jump("reply", io(p))

    p = f.block("state_check", IO_FIELDS)
    valid = f.call("bool", "projection_state_valid", [p["work"]])
    f.branch(valid, "identity_check", io(p), "invalid", [])
    p = f.block("identity_check", IO_FIELDS)
    matches = [compare(f, "eq", read(f, p["source"], a), read(f, p["work"], b))
               for a, b in ((16, 32), (24, 40), (32, 184), (40, 192), (56, 48))]
    f.branch(both(f, *matches), "continue", io(p), "invalid", [])
    p = f.block("continue", IO_FIELDS)
    f.branch(eq(f, read(f, p["source"], 8), 2), "validate_chunk", io(p), "finish_check", io(p))
    p = f.block("validate_chunk", IO_FIELDS)
    valid = f.call("bool", "projection_chunk_cached" if memo else "projection_chunk", [p["source"], p["work"], c(f, False, "bool")])
    f.branch(valid, "commit_chunk", io(p), "invalid", [])
    p = f.block("commit_chunk", IO_FIELDS)
    committed = f.call("bool", "projection_chunk_cached" if memo else "projection_chunk", [p["source"], p["work"], c(f, True, "bool")])
    f.branch(committed, "advance_chunk", io(p), "invalid", [])
    p = f.block("advance_chunk", IO_FIELDS)
    consumed = add(f, read(f, p["work"], 48), read(f, p["source"], 48))
    write(f, p["work"], 48, consumed)
    f.jump("advance_sequence", io(p))

    p = f.block("finish_check", IO_FIELDS)
    f.branch(eq(f, read(f, p["work"], 128), 4), "finish_hash", io(p), "invalid", [])
    p = f.block("finish_hash", IO_FIELDS)
    f.call(None, "memo_finish" if memo else "finish_stream", [p["work"]])
    f.jump("advance_sequence", io(p))
    p = f.block("advance_sequence", IO_FIELDS)
    write(f, p["work"], 40, add(f, read(f, p["work"], 40), c(f, 1)))
    f.jump("reply", io(p))
    p = f.block("reply", IO_FIELDS)
    f.call(None, "projection_reply", [p["output"], p["work"], read(f, p["source"], 8)])
    f.ret(c(f, REPLY, "u32"))
    f.block("invalid", [])
    f.ret(c(f, 0xFFFFFFFF, "u32"))
    f.block("short", [])
    f.ret(c(f, 0xFFFFFFFE, "u32"))
    return f


def imported_helpers(source):
    import re

    if hashlib.sha256(source).hexdigest() != SHA_SOURCE_DIGEST:
        raise ValueError("standard SHA source does not match the pinned complete original")
    text = source.decode("utf-8")
    starts = list(re.finditer(r"(?m)^fn ([a-zA-Z0-9_]+)\(", text))
    functions = {}
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        name = match.group(1)
        if name in functions:
            raise ValueError(f"duplicate original function {name}")
        functions[name] = text[match.start():end]
    helpers = {name: functions[name] for name in SHA_HELPERS}
    for name, body in helpers.items():
        if not body.endswith("end\n"):
            raise ValueError(f"incomplete original helper {name}")
        for callee in re.findall(r'"function":"([^"]+)"', body):
            if callee not in helpers:
                raise ValueError(f"unretained SHA helper dependency {callee}")
    return helpers


def generate(source):
    import re

    helpers = imported_helpers(source)
    memo_path = Path(__file__).with_name("memory_projection_digest_memo.py")
    spec = importlib.util.spec_from_file_location("projection_digest_complete_memo_author", memo_path)
    if spec is None or spec.loader is None:
        raise ValueError("complete projection memo author is unavailable")
    memo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(memo)
    functions = [*memo.emit(SimpleNamespace(**globals())), entry(), field_kind(), state_valid(),
                 begin_projection(), frame_number(), reply(), parser(), *stream_helpers(),
                 entry(memo), begin_projection(True), frame_number(True), parser(True),
                 *(fast_row_probe(phase) for phase in (1, 2, 3)),
                 *(fast_row_commit(phase, cached) for cached in (False, True) for phase in (1, 2, 3))]
    signatures = {f.name: (tuple(v.kind for v in f.params.values()), f.result) for f in functions}
    for name, body in helpers.items():
        declaration = re.match(r"fn \w+\((.*?)\) -> \((.*?)\) effects", body)
        if declaration is None:
            raise ValueError(f"unrecognized helper declaration {name}")
        arguments = tuple(p.split(":")[1] for p in declaration.group(1).split(",") if p)
        signatures[name] = (arguments, declaration.group(2) or None)
    for f in functions:
        for name, kinds, result in f.calls:
            if signatures.get(name) != (kinds, result):
                raise ValueError(f"call type mismatch {f.name} -> {name}")
    assembled_text = "hia-asm.v1 hepta.hia.program.v9 codex_memory_projection_digest\n"
    assembled_text += "".join(f.render() for f in functions)
    assembled_text += "".join(helpers.values())
    raw = assembled_text.encode("utf-8")
    manifest = {
        "schema": "codex.hia.memory-projection-digest.source-generation.v1",
        "base_commit": BASE_COMMIT,
        "source": "hia/memory_projection_digest.hepta",
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
        "reused_source": {"path": SHA_SOURCE, "sha256": SHA_SOURCE_DIGEST},
        "reused_complete_functions": {
            name: {"bytes": len(body.encode()), "sha256": hashlib.sha256(body.encode()).hexdigest()}
            for name, body in helpers.items()
        },
        "generated_functions": [f.name for f in functions],
        "source_author_checks": "Complete block edges, local SSA uses, call and return types",
        "hia_assembler_executed": False,
        "native_calls": 0,
        "rust_tests": 0,
    }
    return raw, manifest


def main():
    parser_ = argparse.ArgumentParser(description=__doc__)
    parser_.add_argument("--repo", type=Path, required=True)
    mode = parser_.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser_.parse_args()
    source, manifest = generate((args.repo / SHA_SOURCE).read_bytes())
    output = args.repo / "hia/memory_projection_digest.hepta"
    if args.write:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(source)
    elif output.read_bytes() != source:
        raise SystemExit("memory_projection_digest.hepta differs from its complete author")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
