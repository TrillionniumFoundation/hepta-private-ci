#!/usr/bin/env python3
"""Generate the complete canonical-projection typed construction owner.

A new candidate, not recovery of the lost projection-fold source. Source
generation is distinct from assembly, VM, native and Rust qualification.
"""

import argparse
import hashlib
import importlib.util
import json
import re
from pathlib import Path

BASE = "d5c767efe11f76e024f3e34d2f54ee8a1cb03a00"
AUTHOR_SHA = "f904021db08657da1d79b0207b15bd892c7337a32e7dd52c371df3155f7f7640"
MAX_SOURCE = (1 << 61) - 4096
BAD = (1 << 64) - 1
GRAPH_MAGIC = int.from_bytes(b"HKGCAC01", "little")
DOMAINS = (
    b"hepta:cognitive:kg-node-support:v1",
    b"hepta:cognitive:kg-validity:v1",
    b"hepta:cognitive:kg-node-kind:v1",
    b"hepta:cognitive:kg-node-payload:v1",
    b"hepta:cognitive:kg-edge-support:v1",
    b"hepta:cognitive:kg-relation-kind:v1",
    b"hepta:cognitive:kg-edge-validity-set:v1",
)


def author_api(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != AUTHOR_SHA:
        raise ValueError("the existing complete source author differs")
    spec = importlib.util.spec_from_file_location("canonical_fold_source_api", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def memo_api():
    path = Path(__file__).with_name("memory_projection_canonical_memo.py")
    spec = importlib.util.spec_from_file_location("canonical_projection_hia_memo", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ordered_sort_api():
    path = Path(__file__).with_name("ordered_stable_sort.py")
    spec = importlib.util.spec_from_file_location("ordered_sort_source_author", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Generator:
    def __init__(self, api):
        self.a = api
        self.functions = []

    def function(self, name, fields, result, effects=("read", "write", "trap")):
        f = self.a.Function(name, fields, result, effects)
        self.functions.append(f)
        return f

    def c(self, f, value, kind="usize"):
        return self.a.c(f, value, kind)

    def add(self, f, a, b):
        return self.a.add(f, a, b)

    def mul(self, f, a, b):
        return f.op(a.kind, "int.mul.checked", [a, b])

    def plus(self, f, a, value):
        return self.add(f, a, self.c(f, value, a.kind))

    def load(self, f, buf, offset, extra=0, endian="le"):
        at = self.plus(f, offset, extra) if extra else offset
        return f.op("u64", "buffer.load.u64." + endian, [buf, at])

    def store(self, f, buf, offset, value, extra=0, endian="le"):
        at = self.plus(f, offset, extra) if extra else offset
        f.op(None, "buffer.store.u64." + endian, [buf, at, value])

    def cast(self, f, value, kind="usize"):
        return self.a.cast(f, value, kind)

    def cmp(self, f, op, a, b):
        return self.a.compare(f, op, a, b)

    def eq(self, f, value, number):
        return self.a.eq(f, value, number)

    def count(self, f, source, edge=False):
        return self.cast(f, self.load(f, source, self.c(f, 16 if edge else 8)))

    def total(self, f, source):
        return self.add(f, self.count(f, source), self.count(f, source, True))

    def row(self, f, source, index, edge=False):
        base = self.cast(f, self.load(f, source, self.c(f, 32))) if edge else self.c(f, 64)
        return self.add(f, base, self.mul(f, index, self.c(f, 160 if edge else 144)))

    def derived(self, f, source, index, edge=False):
        if edge:
            index = self.add(f, index, self.count(f, source))
        return self.plus(f, self.mul(f, index, self.c(f, 160)), 640)

    def array(self, f, source, number):
        return self.plus(f, self.mul(f, self.total(f, source), self.c(f, 160 + 8 * number)), 640)

    def at_index(self, f, base, index):
        return self.add(f, base, self.mul(f, index, self.c(f, 8)))

    def span(self, f, source, row, field):
        return (self.cast(f, self.load(f, source, row, field * 16)),
                self.cast(f, self.load(f, source, row, field * 16 + 8)))

    def scalar_cmp(self, f, a, b):
        return self.a.select(f, self.cmp(f, "lt", a, b), self.c(f, 1, "u64"),
                             self.a.select(f, self.cmp(f, "gt", a, b),
                                           self.c(f, 2, "u64"), self.c(f, 0, "u64")))

    def byte_comparator(self, mutable=False):
        fields = [("bytes", "mutbuf" if mutable else "readbuf"),
                  ("left", "usize"), ("left_len", "usize"),
                  ("right", "usize"), ("right_len", "usize")]
        f = self.function("compare_work_bytes" if mutable else "compare_source_bytes",
                          fields, "u64", ("read", "trap"))
        p = f.params
        f.jump("scan", list(p.values()) + [self.c(f, 0)])
        p = f.block("scan", fields + [("i", "usize")])
        both = self.a.both(f, self.cmp(f, "lt", p["i"], p["left_len"]),
                           self.cmp(f, "lt", p["i"], p["right_len"]))
        f.branch(both, "width", list(p.values()), "length", [p["left_len"], p["right_len"]])
        p = f.block("width", fields + [("i", "usize")])
        wide = self.a.both(
            f,
            self.cmp(f, "ge", self.a.sub(f, p["left_len"], p["i"]), self.c(f, 8)),
            self.cmp(f, "ge", self.a.sub(f, p["right_len"], p["i"]), self.c(f, 8)),
        )
        f.branch(wide, "word", list(p.values()), "byte", list(p.values()))
        p = f.block("word", fields + [("i", "usize")])
        left = self.load(f, p["bytes"], self.add(f, p["left"], p["i"]), endian="be")
        right = self.load(f, p["bytes"], self.add(f, p["right"], p["i"]), endian="be")
        result = self.scalar_cmp(f, left, right)
        f.branch(self.eq(f, result, 0), "word_next", list(p.values()), "done", [result])
        p = f.block("word_next", fields + [("i", "usize")])
        f.jump("scan", [p[name] for name, _ in fields] + [self.plus(f, p["i"], 8)])
        p = f.block("byte", fields + [("i", "usize")])
        left = f.op("u8", "buffer.load", [p["bytes"], self.add(f, p["left"], p["i"])])
        right = f.op("u8", "buffer.load", [p["bytes"], self.add(f, p["right"], p["i"])])
        result = self.scalar_cmp(f, left, right)
        f.branch(self.eq(f, result, 0), "next", list(p.values()), "done", [result])
        p = f.block("next", fields + [("i", "usize")])
        f.jump("scan", [p[name] for name, _ in fields] + [self.plus(f, p["i"], 1)])
        p = f.block("length", [("left", "usize"), ("right", "usize")])
        f.jump("done", [self.scalar_cmp(f, p["left"], p["right"])])
        p = f.block("done", [("result", "u64")])
        f.ret(p["result"])

    def stable_code(self):
        fields = [("source", "readbuf"), ("start", "usize"), ("length", "usize")]
        f = self.function("stable_code", fields, "u64", ("read", "trap"))
        p = f.params
        f.branch(self.eq(f, p["length"], 0), "empty", [], "bound", list(p.values()))
        p = f.block("bound", fields)
        f.branch(self.cmp(f, "gt", p["length"], self.c(f, 128)), "large", [], "begin", list(p.values()))
        p = f.block("begin", fields)
        f.jump("scan", list(p.values()) + [self.c(f, 0), self.c(f, False, "bool")])
        loop = fields + [("i", "usize"), ("bad", "bool")]
        p = f.block("scan", loop)
        f.branch(self.cmp(f, "lt", p["i"], p["length"]), "byte", list(p.values()), "finish", [p["bad"]])
        p = f.block("byte", loop)
        byte = f.op("u8", "buffer.load", [p["source"], self.add(f, p["start"], p["i"])])
        f.branch(self.eq(f, byte, 0), "nul", [], "grammar", list(p.values()) + [byte])
        p = f.block("grammar", loop + [("byte", "u8")])
        byte = p["byte"]
        choices = [self.a.both(f, self.cmp(f, "ge", byte, self.c(f, lo, "u8")),
                               self.cmp(f, "le", byte, self.c(f, hi, "u8")))
                   for lo, hi in ((48, 57), (65, 90), (97, 122))]
        choices += [self.eq(f, byte, value) for value in (46, 95, 45, 58)]
        invalid = self.eq(f, self.a.either(f, *choices), False)
        f.jump("scan", [p[name] for name, _ in fields] + [self.plus(f, p["i"], 1),
                        self.a.either(f, p["bad"], invalid)])
        p = f.block("finish", [("bad", "bool")])
        f.ret(self.a.select(f, p["bad"], self.c(f, 4, "u64"), self.c(f, 0, "u64")))
        for name, value in (("empty", 1), ("large", 2), ("nul", 3)):
            f.block(name, [])
            f.ret(self.c(f, value, "u64"))

    def record_shape(self):
        fields = [("source", "readbuf"), ("row", "usize"), ("texts", "usize"),
                  ("cursor", "usize")]
        f = self.function("record_shape", fields, "u64", ("read", "trap"))
        p = f.params
        f.jump("scan", list(p.values()) + [self.c(f, 0)])
        loop = fields + [("i", "usize")]
        p = f.block("scan", loop)
        f.branch(self.cmp(f, "lt", p["i"], p["texts"]), "span", list(p.values()), "tail", list(p.values()))
        p = f.block("span", loop)
        at = self.add(f, p["row"], self.mul(f, p["i"], self.c(f, 16)))
        start, length = self.load(f, p["source"], at), self.load(f, p["source"], at, 8)
        remaining = self.a.sub(f, f.op("usize", "buffer.len", [p["source"]]), p["cursor"])
        valid = self.a.both(f, self.cmp(f, "eq", start, self.cast(f, p["cursor"], "u64")),
                           self.cmp(f, "le", length, self.cast(f, remaining, "u64")))
        f.branch(valid, "next", list(p.values()) + [length], "bad", [])
        p = f.block("next", loop + [("length", "u64")])
        f.jump("scan", [p["source"], p["row"], p["texts"],
                        self.add(f, p["cursor"], self.cast(f, p["length"])), self.plus(f, p["i"], 1)])
        p = f.block("tail", loop)
        base = self.add(f, p["row"], self.mul(f, p["texts"], self.c(f, 16)))
        tag, value, reserved = [self.load(f, p["source"], base, off) for off in (8, 16, 40)]
        valid = self.a.both(f, self.eq(f, reserved, 0),
                           self.a.either(f, self.eq(f, tag, 1),
                                         self.a.both(f, self.eq(f, tag, 0), self.eq(f, value, 0))))
        f.branch(valid, "good", [p["cursor"]], "bad", [])
        p = f.block("good", [("cursor", "usize")])
        f.ret(self.cast(f, p["cursor"], "u64"))
        f.block("bad", [])
        f.ret(self.c(f, BAD, "u64"))

    def field_comparator(self):
        fields = [("source", "readbuf"), ("left", "usize"), ("right", "usize"), ("field", "usize")]
        f = self.function("compare_fields", fields, "u64", ("read", "trap"))
        p = f.params
        shift = self.mul(f, p["field"], self.c(f, 16))
        a, b = self.add(f, p["left"], shift), self.add(f, p["right"], shift)
        args = [p["source"]] + [self.cast(f, self.load(f, p["source"], row, off))
                               for row in (a, b) for off in (0, 8)]
        f.ret(f.call("u64", "compare_source_bytes", args))

    def stream_helpers(self):
        # These private helpers batch unchanged stream bytes. The retained
        # compression, padding and scalar boundary helpers stay byte-exact.
        fields = [("source", "readbuf"), ("work", "mutbuf"),
                  ("offset", "usize"), ("end", "usize"),
                  ("used", "u64"), ("total", "u64")]
        f = self.function("canonical_absorb_bytes",
                          fields[:2] + [("start", "usize"), ("length", "usize")], None)
        p = f.params
        end = self.add(f, p["start"], p["length"])
        used = self.load(f, p["work"], self.c(f, 24))
        total = self.load(f, p["work"], self.c(f, 16))
        f.jump("loop", [p["source"], p["work"], p["start"], end, used, total])
        p = f.block("loop", fields)
        f.branch(self.cmp(f, "lt", p["offset"], p["end"]), "width", list(p.values()),
                 "done", [p["work"], p["used"], p["total"]])
        p = f.block("width", fields)
        remaining = self.a.sub(f, p["end"], p["offset"])
        wide = self.a.both(f, self.cmp(f, "ge", remaining, self.c(f, 8)),
                          self.cmp(f, "le", p["used"], self.c(f, 56, "u64")))
        f.branch(wide, "word", list(p.values()), "byte", list(p.values()))
        for name, step in (("word", 8), ("byte", 1)):
            p = f.block(name, fields)
            at = self.plus(f, self.cast(f, p["used"]), 64)
            if step == 8:
                value = self.load(f, p["source"], p["offset"])
                self.store(f, p["work"], at, value)
            else:
                value = f.op("u8", "buffer.load", [p["source"], p["offset"]])
                f.op(None, "buffer.store", [p["work"], at, value])
            f.jump("advance", [p["source"], p["work"], self.plus(f, p["offset"], step),
                               p["end"], self.plus(f, p["used"], step),
                               self.plus(f, p["total"], step)])
        p = f.block("advance", fields)
        f.branch(self.eq(f, p["used"], 64), "compress", list(p.values()),
                 "loop", list(p.values()))
        p = f.block("compress", fields)
        f.call(None, "compress_block", [p["work"]])
        f.jump("loop", [p["source"], p["work"], p["offset"], p["end"],
                        self.c(f, 0, "u64"), p["total"]])
        p = f.block("done", [("work", "mutbuf"), ("used", "u64"), ("total", "u64")])
        self.store(f, p["work"], self.c(f, 16), p["total"])
        self.store(f, p["work"], self.c(f, 24), p["used"])
        f.ret()

        fields = [("work", "mutbuf"), ("value", "u64")]
        f = self.function("canonical_append_u64_be", fields, None)
        p = f.params
        used = self.load(f, p["work"], self.c(f, 24))
        f.branch(self.cmp(f, "le", used, self.c(f, 56, "u64")),
                 "word", list(p.values()) + [used], "split", list(p.values()))
        p = f.block("word", fields + [("used", "u64")])
        self.store(f, p["work"], self.plus(f, self.cast(f, p["used"]), 64),
                   p["value"], endian="be")
        used = self.plus(f, p["used"], 8)
        total = self.plus(f, self.load(f, p["work"], self.c(f, 16)), 8)
        f.branch(self.eq(f, used, 64), "compress", [p["work"], total],
                 "done", [p["work"], used, total])
        p = f.block("compress", [("work", "mutbuf"), ("total", "u64")])
        f.call(None, "compress_block", [p["work"]])
        f.jump("done", [p["work"], self.c(f, 0, "u64"), p["total"]])
        p = f.block("done", [("work", "mutbuf"), ("used", "u64"), ("total", "u64")])
        self.store(f, p["work"], self.c(f, 16), p["total"])
        self.store(f, p["work"], self.c(f, 24), p["used"])
        f.ret()
        p = f.block("split", fields)
        f.call(None, "append_u64_be", list(p.values()))
        f.ret()

    def hashes(self):
        f = self.function("hash_begin", [("work", "mutbuf"), ("domain", "u64")], None)
        p = f.params
        f.op(None, "buffer.fill_range", [p["work"], self.c(f, 0), self.c(f, 608), self.c(f, 0, "u8")])
        f.call(None, "initialize", [p["work"]])
        f.call(None, "memo_begin", [p["work"]])
        for i, domain in enumerate(DOMAINS):
            next_name = "choose" + str(i + 1)
            f.branch(self.eq(f, p["domain"], i), "domain" + str(i), [p["work"]], next_name, list(p.values()))
            w = f.block("domain" + str(i), [("work", "mutbuf")])["work"]
            f.call(None, "memo_append_u64_be", [w, self.c(f, len(domain), "u64")])
            complete_words = len(domain) // 8
            for index in range(complete_words):
                value = int.from_bytes(domain[8 * index:8 * index + 8], "big")
                f.call(None, "memo_append_u64_be", [w, self.c(f, value, "u64")])
            for byte in domain[8 * complete_words:]:
                f.call(None, "memo_append_one_byte", [w, self.c(f, byte, "u8")])
            f.ret()
            p = f.block(next_name, [("work", "mutbuf"), ("domain", "u64")])
        # All generated callers use a literal valid domain.
        f.ret()
        f = self.function("hash_text", [("source", "readbuf"), ("work", "mutbuf"), ("row", "usize"), ("field", "usize")], None)
        p = f.params
        at = self.add(f, p["row"], self.mul(f, p["field"], self.c(f, 16)))
        start, length = self.load(f, p["source"], at), self.load(f, p["source"], at, 8)
        f.call(None, "memo_append_u64_be", [p["work"], length])
        f.call(None, "memo_absorb_bytes", [p["source"], p["work"], self.cast(f, start), self.cast(f, length)])
        f.ret()
        f = self.function("hash_number", [("work", "mutbuf"), ("bits", "u64")], None)
        p = f.params
        f.call(None, "memo_append_u64_be", [p["work"], self.c(f, 8, "u64")])
        f.call(None, "memo_append_u64_be", [p["work"], p["bits"]])
        f.ret()
        f = self.function("hash_end", [("work", "mutbuf"), ("destination", "usize")], None)
        p = f.params
        f.call(None, "memo_finish", [p["work"]])
        for off in range(0, 32, 8):
            word = self.load(f, p["work"], self.c(f, 320 + off))
            self.store(f, p["work"], p["destination"], word, off, "be")
        f.ret()

    def record_hashes(self, edge=False):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("index", "usize")]
        f = self.function("hash_edge" if edge else "hash_node", fields, None)
        p = f.params
        row = self.row(f, p["source"], p["index"], edge)
        destination = self.derived(f, p["source"], p["index"], edge)
        if edge:
            specs = [(4, 64, [("t", i) for i in (0, 2, 3, 4, 5)] + [("n", 136), ("t", 6), ("n", 144)]),
                     (5, 32, [("t", 4)])]
            validity, scalar = 96, 112
        else:
            specs = [(0, 96, [("t", i) for i in (0, 1, 2, 3, 4)] + [("n", 120), ("t", 5), ("n", 128)]),
                     (2, 32, [("t", 2)]), (3, 64, [("t", 1), ("t", 2), ("t", 3)])]
            validity, scalar = 128, 96
        for domain, output, parts in specs:
            f.call(None, "hash_begin", [p["work"], self.c(f, domain, "u64")])
            for kind, at in parts:
                if kind == "t":
                    f.call(None, "hash_text", [p["source"], p["work"], row, self.c(f, at)])
                else:
                    f.call(None, "hash_number", [p["work"], self.load(f, p["source"], row, at)])
            f.call(None, "hash_end", [p["work"], self.plus(f, destination, output)])
        f.call(None, "hash_begin", [p["work"], self.c(f, 1, "u64")])
        f.call(None, "hash_number", [p["work"], self.load(f, p["source"], row, scalar)])
        to_value = self.a.select(f, self.eq(f, self.load(f, p["source"], row, scalar + 8), 0),
                                 self.c(f, 1 << 63, "u64"), self.load(f, p["source"], row, scalar + 16))
        f.call(None, "hash_number", [p["work"], to_value])
        f.call(None, "hash_end", [p["work"], self.plus(f, destination, validity)])
        f.ret()

    def edge_identity_comparator(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("left", "usize"), ("right", "usize")]
        f = self.function("compare_edge_identity", fields, "u64", ("read", "trap"))
        p = f.params
        for label, offset in (("source", 8), ("relation", 32), ("target", 16)):
            a = self.derived(f, p["source"], p["left"], True)
            b = self.derived(f, p["source"], p["right"], True)
            if label == "relation":
                result = f.call("u64", "compare_work_bytes", [p["work"], self.plus(f, a, 32), self.c(f, 32),
                                                              self.plus(f, b, 32), self.c(f, 32)])
            else:
                ai = self.cast(f, self.load(f, p["work"], a, offset))
                bi = self.cast(f, self.load(f, p["work"], b, offset))
                ar, br = self.row(f, p["source"], ai), self.row(f, p["source"], bi)
                result = f.call("u64", "compare_fields", [p["source"], ar, br, self.c(f, 1)])
            f.branch(self.eq(f, result, 0), "after_" + label, list(p.values()), "done", [result])
            p = f.block("after_" + label, fields)
        f.jump("done", [self.c(f, 0, "u64")])
        p = f.block("done", [("result", "u64")])
        f.ret(p["result"])

    def index_comparator(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("mode", "u64"),
                  ("left", "usize"), ("right", "usize")]
        f = self.function("compare_indices", fields, "u64", ("read", "trap"))
        p = f.params
        f.branch(self.cmp(f, "le", p["mode"], self.c(f, 2, "u64")), "nodes", list(p.values()), "edges", list(p.values()))
        p = f.block("nodes", fields)
        field = self.a.select(f, self.eq(f, p["mode"], 1), self.c(f, 1), self.c(f, 0))
        f.ret(f.call("u64", "compare_fields", [p["source"], self.row(f, p["source"], p["left"]),
                                                self.row(f, p["source"], p["right"]), field]))
        p = f.block("edges", fields)
        result = f.call("u64", "compare_edge_identity", [p["source"], p["work"], p["left"], p["right"]])
        f.branch(self.eq(f, result, 0), "support_id", list(p.values()), "done", [result])
        p = f.block("support_id", fields)
        ar, br = self.row(f, p["source"], p["left"], True), self.row(f, p["source"], p["right"], True)
        result = f.call("u64", "compare_fields", [p["source"], ar, br, self.c(f, 0)])
        f.branch(self.eq(f, result, 0), "revision", list(p.values()), "done", [result])
        p = f.block("revision", fields)
        ar, br = self.row(f, p["source"], p["left"], True), self.row(f, p["source"], p["right"], True)
        result = self.scalar_cmp(f, self.load(f, p["source"], ar, 136), self.load(f, p["source"], br, 136))
        f.branch(self.eq(f, result, 0), "fact", list(p.values()), "done", [result])
        for label, offset, next_label in (("fact", 64, "validity"), ("validity", 96, "from")):
            p = f.block(label, fields)
            a = self.plus(f, self.derived(f, p["source"], p["left"], True), offset)
            b = self.plus(f, self.derived(f, p["source"], p["right"], True), offset)
            result = f.call("u64", "compare_work_bytes", [p["work"], a, self.c(f, 32), b, self.c(f, 32)])
            f.branch(self.eq(f, result, 0), next_label, list(p.values()), "done", [result])
        for label, offset, next_label, signed in (("from", 112, "to_tag", True),
                                                  ("to_tag", 120, "to_value", False),
                                                  ("to_value", 128, "equal", True)):
            p = f.block(label, fields)
            ar, br = self.row(f, p["source"], p["left"], True), self.row(f, p["source"], p["right"], True)
            a, b = self.load(f, p["source"], ar, offset), self.load(f, p["source"], br, offset)
            if signed:
                a = f.op("u64", "bit.xor", [a, self.c(f, 1 << 63, "u64")])
                b = f.op("u64", "bit.xor", [b, self.c(f, 1 << 63, "u64")])
            result = self.scalar_cmp(f, a, b)
            f.branch(self.eq(f, result, 0), next_label, list(p.values()), "done", [result])
        f.block("equal", fields)
        f.jump("done", [self.c(f, 0, "u64")])
        p = f.block("done", [("result", "u64")])
        f.ret(p["result"])

    def merge_sort(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("base", "usize"),
                  ("temp", "usize"), ("count", "usize"), ("mode", "u64")]
        f = self.function("sort_indices", fields, None)
        p = f.params
        f.jump("width", list(p.values()) + [self.c(f, 1)])
        width = fields + [("width", "usize")]
        p = f.block("width", width)
        f.branch(self.cmp(f, "lt", p["width"], p["count"]), "start", list(p.values()) + [self.c(f, 0)], "done", [])
        start = width + [("start", "usize")]
        p = f.block("start", start)
        f.branch(self.cmp(f, "lt", p["start"], p["count"]), "bounds", list(p.values()), "copy", [p[name] for name, _ in width])
        p = f.block("bounds", start)
        mid = self.add(f, p["start"], p["width"])
        mid = self.a.select(f, self.cmp(f, "lt", mid, p["count"]), mid, p["count"])
        end = self.add(f, mid, p["width"])
        end = self.a.select(f, self.cmp(f, "lt", end, p["count"]), end, p["count"])
        merge = width + [("mid", "usize"), ("end", "usize"), ("left", "usize"), ("right", "usize"), ("out", "usize")]
        f.jump("merge", [p[name] for name, _ in width] + [mid, end, p["start"], mid, p["start"]])
        p = f.block("merge", merge)
        f.branch(self.cmp(f, "lt", p["out"], p["end"]), "left_available", list(p.values()), "run_done", [p[name] for name, _ in width] + [p["end"]])
        p = f.block("left_available", merge)
        f.branch(self.cmp(f, "lt", p["left"], p["mid"]), "right_available", list(p.values()), "take_right", list(p.values()))
        p = f.block("right_available", merge)
        f.branch(self.cmp(f, "lt", p["right"], p["end"]), "compare", list(p.values()), "take_left", list(p.values()))
        p = f.block("compare", merge)
        left = self.cast(f, self.load(f, p["work"], self.at_index(f, p["base"], p["left"])))
        right = self.cast(f, self.load(f, p["work"], self.at_index(f, p["base"], p["right"])))
        result = f.call("u64", "compare_indices", [p["source"], p["work"], p["mode"], left, right])
        f.branch(self.eq(f, result, 2), "take_right", list(p.values()), "take_left", list(p.values()))
        for label, chosen in (("take_left", "left"), ("take_right", "right")):
            p = f.block(label, merge)
            value = self.load(f, p["work"], self.at_index(f, p["base"], p[chosen]))
            self.store(f, p["work"], self.at_index(f, p["temp"], p["out"]), value)
            p = p | {chosen: self.plus(f, p[chosen], 1), "out": self.plus(f, p["out"], 1)}
            f.jump("merge", [p[name] for name, _ in merge])
        p = f.block("run_done", width + [("end", "usize")])
        f.jump("start", [p[name] for name, _ in width] + [p["end"]])
        p = f.block("copy", width)
        f.op(None, "buffer.move_within", [p["work"], p["base"], p["temp"], self.mul(f, p["count"], self.c(f, 8))])
        f.jump("width", [p[name] for name, _ in fields] + [self.mul(f, p["width"], self.c(f, 2))])
        f.block("done", [])
        f.ret()

    def find_node(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("base", "usize"),
                  ("count", "usize"), ("key", "usize"), ("length", "usize"),
                  ("field", "usize"), ("last", "bool")]
        f = self.function("find_node", fields, "u64", ("read", "trap"))
        p = f.params
        f.jump("search", list(p.values()) + [self.c(f, 0), p["count"]])
        loop = fields + [("low", "usize"), ("high", "usize")]
        p = f.block("search", loop)
        f.branch(self.cmp(f, "lt", p["low"], p["high"]), "middle", list(p.values()), "bound", list(p.values()))
        p = f.block("middle", loop)
        mid = f.op("usize", "int.div.checked", [self.add(f, p["low"], p["high"]), self.c(f, 2)])
        index = self.cast(f, self.load(f, p["work"], self.at_index(f, p["base"], mid)))
        row = self.row(f, p["source"], index)
        at = self.add(f, row, self.mul(f, p["field"], self.c(f, 16)))
        start, length = self.cast(f, self.load(f, p["source"], at)), self.cast(f, self.load(f, p["source"], at, 8))
        result = f.call("u64", "compare_source_bytes", [p["source"], start, length, p["key"], p["length"]])
        lower = self.a.either(f, self.eq(f, result, 1), self.a.both(f, self.eq(f, result, 0), p["last"]))
        f.branch(lower, "raise", list(p.values()) + [mid], "lower", list(p.values()) + [mid])
        p = f.block("raise", loop + [("mid", "usize")])
        f.jump("search", [p[name] for name, _ in fields] + [self.plus(f, p["mid"], 1), p["high"]])
        p = f.block("lower", loop + [("mid", "usize")])
        f.jump("search", [p[name] for name, _ in fields] + [p["low"], p["mid"]])
        p = f.block("bound", loop)
        f.branch(p["last"], "last_guard", list(p.values()), "candidate", [p[name] for name, _ in fields] + [p["low"]])
        p = f.block("last_guard", loop)
        f.branch(self.eq(f, p["low"], 0), "missing", [], "last", list(p.values()))
        p = f.block("last", loop)
        f.jump("candidate", [p[name] for name, _ in fields] + [self.a.sub(f, p["low"], self.c(f, 1))])
        candidate = fields + [("position", "usize")]
        p = f.block("candidate", candidate)
        f.branch(self.cmp(f, "lt", p["position"], p["count"]), "check", list(p.values()), "missing", [])
        p = f.block("check", candidate)
        index = self.load(f, p["work"], self.at_index(f, p["base"], p["position"]))
        row = self.row(f, p["source"], self.cast(f, index))
        at = self.add(f, row, self.mul(f, p["field"], self.c(f, 16)))
        start, length = self.cast(f, self.load(f, p["source"], at)), self.cast(f, self.load(f, p["source"], at, 8))
        result = f.call("u64", "compare_source_bytes", [p["source"], start, length, p["key"], p["length"]])
        f.branch(self.eq(f, result, 0), "found", [index], "missing", [])
        p = f.block("found", [("index", "u64")])
        f.ret(p["index"])
        f.block("missing", [])
        f.ret(self.c(f, BAD, "u64"))

    def error_value(self, f, work, code, index, detail=None):
        self.store(f, work, self.c(f, 616), self.cast(f, index, "u64"))
        self.store(f, work, self.c(f, 624), detail if detail is not None else self.c(f, 0, "u64"))
        return self.c(f, code, "u64")

    def prepare_nodes(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("index", "usize")]
        f = self.function("prepare_nodes", fields[:2], "u64")
        p = f.params
        f.jump("scan", list(p.values()) + [self.c(f, 0)])
        p = f.block("scan", fields)
        f.branch(self.cmp(f, "lt", p["index"], self.count(f, p["source"])), "canonical", list(p.values()), "done", [])
        for label, slot, code, next_label in (("canonical", 1, 1, "occurrence"), ("occurrence", 0, 2, "revision")):
            p = f.block(label, fields)
            row = self.row(f, p["source"], p["index"])
            start, size = self.span(f, p["source"], row, slot)
            detail = f.call("u64", "stable_code", [p["source"], start, size])
            error = self.error_value(f, p["work"], code, p["index"], detail)
            f.branch(self.eq(f, detail, 0), next_label, list(p.values()), "error", [error])
        p = f.block("revision", fields)
        row = self.row(f, p["source"], p["index"])
        value = self.load(f, p["source"], row, 120)
        f.branch(self.cmp(f, "ge", value, self.c(f, 1 << 63, "u64")), "error",
                 [self.error_value(f, p["work"], 3, p["index"])], "positive", list(p.values()))
        p = f.block("positive", fields)
        row = self.row(f, p["source"], p["index"])
        f.branch(self.eq(f, self.load(f, p["source"], row, 120), 0), "error",
                 [self.error_value(f, p["work"], 4, p["index"])], "representative", list(p.values()))
        p = f.block("representative", fields)
        row = self.row(f, p["source"], p["index"])
        start, size = self.span(f, p["source"], row, 1)
        representative = f.call("u64", "find_node", [p["source"], p["work"], self.array(f, p["source"], 0),
                                                       self.count(f, p["source"]), start, size,
                                                       self.c(f, 1), self.c(f, False, "bool")])
        f.branch(self.eq(f, representative, BAD), "error", [self.error_value(f, p["work"], 255, p["index"])],
                 "kind", list(p.values()) + [self.cast(f, representative)])
        same = fields + [("representative", "usize")]
        for label, field, detail, next_label in (("kind", 2, 1, "payload"), ("payload", 3, 2, "accept")):
            p = f.block(label, same)
            row = self.row(f, p["source"], p["index"])
            first = self.row(f, p["source"], p["representative"])
            difference = f.call("u64", "compare_fields", [p["source"], first, row, self.c(f, field)])
            f.branch(self.eq(f, difference, 0), next_label, list(p.values()), "error",
                     [self.error_value(f, p["work"], 5, p["index"], self.c(f, detail, "u64"))])
        p = f.block("accept", same)
        destination = self.derived(f, p["source"], p["index"])
        self.store(f, p["work"], destination, self.cast(f, p["index"], "u64"))
        self.store(f, p["work"], destination, self.cast(f, p["representative"], "u64"), 8)
        f.call(None, "hash_node", [p["source"], p["work"], p["index"]])
        f.jump("scan", [p["source"], p["work"], self.plus(f, p["index"], 1)])
        f.block("done", [])
        f.ret(self.c(f, 0, "u64"))
        p = f.block("error", [("value", "u64")])
        f.ret(p["value"])

    def prepare_edges(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("index", "usize")]
        f = self.function("prepare_edges", fields[:2], "u64")
        p = f.params
        f.jump("scan", list(p.values()) + [self.c(f, 0)])
        p = f.block("scan", fields)
        f.branch(self.cmp(f, "lt", p["index"], self.count(f, p["source"], True)), "source", list(p.values()), "done", [])
        for label, field, offset, code, next_label in (("source", 2, 8, 6, "target"), ("target", 3, 16, 7, "occurrence")):
            p = f.block(label, fields)
            row = self.row(f, p["source"], p["index"], True)
            start, size = self.span(f, p["source"], row, field)
            found = f.call("u64", "find_node", [p["source"], p["work"], self.array(f, p["source"], 2),
                                                self.count(f, p["source"]), start, size,
                                                self.c(f, 0), self.c(f, True, "bool")])
            f.branch(self.eq(f, found, BAD), "error", [self.error_value(f, p["work"], code, p["index"])],
                     label + "_save", list(p.values()) + [found])
            p = f.block(label + "_save", fields + [("found", "u64")])
            self.store(f, p["work"], self.derived(f, p["source"], p["index"], True), p["found"], offset)
            f.jump(next_label, [p[name] for name, _ in fields])
        p = f.block("occurrence", fields)
        row = self.row(f, p["source"], p["index"], True)
        start, size = self.span(f, p["source"], row, 0)
        detail = f.call("u64", "stable_code", [p["source"], start, size])
        f.branch(self.eq(f, detail, 0), "revision", list(p.values()), "error",
                 [self.error_value(f, p["work"], 8, p["index"], detail)])
        p = f.block("revision", fields)
        row = self.row(f, p["source"], p["index"], True)
        value = self.load(f, p["source"], row, 136)
        f.branch(self.cmp(f, "ge", value, self.c(f, 1 << 63, "u64")), "error",
                 [self.error_value(f, p["work"], 9, p["index"])], "positive", list(p.values()))
        p = f.block("positive", fields)
        row = self.row(f, p["source"], p["index"], True)
        f.branch(self.eq(f, self.load(f, p["source"], row, 136), 0), "error",
                 [self.error_value(f, p["work"], 10, p["index"])], "accept", list(p.values()))
        p = f.block("accept", fields)
        self.store(f, p["work"], self.derived(f, p["source"], p["index"], True), self.cast(f, p["index"], "u64"))
        f.call(None, "hash_edge", [p["source"], p["work"], p["index"]])
        f.jump("scan", [p["source"], p["work"], self.plus(f, p["index"], 1)])
        f.block("done", [])
        f.ret(self.c(f, 0, "u64"))
        p = f.block("error", [("value", "u64")])
        f.ret(p["value"])

    def index_setup(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("index", "usize")]
        f = self.function("initialize_indices", fields[:2], None)
        p = f.params
        f.jump("nodes", list(p.values()) + [self.c(f, 0)])
        p = f.block("nodes", fields)
        f.branch(self.cmp(f, "lt", p["index"], self.count(f, p["source"])), "node", list(p.values()),
                 "edges", [p["source"], p["work"], self.c(f, 0)])
        p = f.block("node", fields)
        for array in (0, 2):
            self.store(f, p["work"], self.at_index(f, self.array(f, p["source"], array), p["index"]),
                       self.cast(f, p["index"], "u64"))
        f.jump("nodes", [p["source"], p["work"], self.plus(f, p["index"], 1)])
        p = f.block("edges", fields)
        f.branch(self.cmp(f, "lt", p["index"], self.count(f, p["source"], True)), "edge", list(p.values()), "done", [])
        p = f.block("edge", fields)
        at = self.add(f, self.count(f, p["source"]), p["index"])
        self.store(f, p["work"], self.at_index(f, self.array(f, p["source"], 0), at),
                   self.cast(f, p["index"], "u64"))
        f.jump("edges", [p["source"], p["work"], self.plus(f, p["index"], 1)])
        f.block("done", [])
        f.ret()

    def assign_nodes(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("position", "usize"), ("groups", "u64")]
        f = self.function("assign_node_groups", fields[:2], "u64")
        p = f.params
        f.jump("scan", list(p.values()) + [self.c(f, 0), self.c(f, 0, "u64")])
        p = f.block("scan", fields)
        f.branch(self.cmp(f, "lt", p["position"], self.count(f, p["source"])), "row", list(p.values()), "done", [p["groups"]])
        p = f.block("row", fields)
        index = self.load(f, p["work"], self.at_index(f, self.array(f, p["source"], 0), p["position"]))
        destination = self.derived(f, p["source"], self.cast(f, index))
        first = self.load(f, p["work"], destination, 8)
        increment = self.a.select(f, self.cmp(f, "eq", first, index), self.c(f, 1, "u64"), self.c(f, 0, "u64"))
        groups = self.add(f, p["groups"], increment)
        self.store(f, p["work"], destination, self.a.sub(f, groups, self.c(f, 1, "u64")), 16)
        f.jump("scan", [p["source"], p["work"], self.plus(f, p["position"], 1), groups])
        p = f.block("done", [("groups", "u64")])
        f.ret(p["groups"])

    def assign_edges(self):
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("start", "usize"), ("groups", "u64")]
        f = self.function("assign_edge_groups", fields[:2], "u64")
        p = f.params
        f.jump("group", list(p.values()) + [self.c(f, 0), self.c(f, 0, "u64")])
        p = f.block("group", fields)
        f.branch(self.cmp(f, "lt", p["start"], self.count(f, p["source"], True)), "begin", list(p.values()), "done", [p["groups"]])
        p = f.block("begin", fields)
        f.call(None, "hash_begin", [p["work"], self.c(f, 6, "u64")])
        f.jump("hash", list(p.values()) + [p["start"]])
        loop = fields + [("position", "usize")]
        p = f.block("hash", loop)
        array = self.at_index(f, self.array(f, p["source"], 0), self.count(f, p["source"]))
        index = self.cast(f, self.load(f, p["work"], self.at_index(f, array, p["position"])))
        row = self.derived(f, p["source"], index, True)
        self.store(f, p["work"], row, p["groups"], 24)
        f.call(None, "memo_append_u64_be", [p["work"], self.c(f, 32, "u64")])
        for offset in range(96, 128, 8):
            f.call(None, "memo_append_u64_be", [p["work"], self.load(f, p["work"], row, offset, "be")])
        f.jump("next", [p[name] for name, _ in fields] + [self.plus(f, p["position"], 1)])
        p = f.block("next", loop)
        f.branch(self.cmp(f, "lt", p["position"], self.count(f, p["source"], True)), "compare", list(p.values()), "finish", list(p.values()))
        p = f.block("compare", loop)
        array = self.at_index(f, self.array(f, p["source"], 0), self.count(f, p["source"]))
        first = self.cast(f, self.load(f, p["work"], self.at_index(f, array, p["start"])))
        next_index = self.cast(f, self.load(f, p["work"], self.at_index(f, array, p["position"])))
        result = f.call("u64", "compare_edge_identity", [p["source"], p["work"], first, next_index])
        f.branch(self.eq(f, result, 0), "hash", list(p.values()), "finish", list(p.values()))
        p = f.block("finish", loop)
        f.call(None, "memo_finish", [p["work"]])
        f.jump("copy", list(p.values()) + [p["start"]])
        copy = loop + [("cursor", "usize")]
        p = f.block("copy", copy)
        f.branch(self.cmp(f, "lt", p["cursor"], p["position"]), "store", list(p.values()), "advance", [p[name] for name, _ in loop])
        p = f.block("store", copy)
        array = self.at_index(f, self.array(f, p["source"], 0), self.count(f, p["source"]))
        index = self.cast(f, self.load(f, p["work"], self.at_index(f, array, p["cursor"])))
        destination = self.derived(f, p["source"], index, True)
        for offset in range(0, 32, 8):
            self.store(f, p["work"], destination, self.load(f, p["work"], self.c(f, 320 + offset)), 128 + offset, "be")
        f.jump("copy", [p[name] for name, _ in loop] + [self.plus(f, p["cursor"], 1)])
        p = f.block("advance", loop)
        f.jump("group", [p["source"], p["work"], p["position"], self.plus(f, p["groups"], 1)])
        p = f.block("done", [("groups", "u64")])
        f.ret(p["groups"])

    def reply(self):
        fields = [("source", "readbuf"), ("output", "mutbuf"), ("work", "mutbuf"), ("result", "u64")]
        f = self.function("write_reply", fields, None)
        p = f.params
        f.op(None, "buffer.fill_range", [p["output"], self.c(f, 0), self.c(f, 64), self.c(f, 0, "u8")])
        status = p["result"]
        success = self.eq(f, status, 0)
        detail = self.a.select(f, success, self.c(f, 0, "u64"), self.load(f, p["work"], self.c(f, 624)))
        index = self.a.select(f, success, self.c(f, 0, "u64"), self.load(f, p["work"], self.c(f, 616)))
        values = [
            self.c(f, 1, "u64"), status, index, detail,
            self.load(f, p["source"], self.c(f, 8)),
            self.load(f, p["source"], self.c(f, 16)),
            self.a.select(f, success, self.load(f, p["work"], self.c(f, 608)), self.c(f, 0, "u64")),
            self.a.select(f, success, self.load(f, p["work"], self.c(f, 616)), self.c(f, 0, "u64")),
        ]
        for i, value in enumerate(values):
            self.store(f, p["output"], self.c(f, i * 8), value)
        f.ret()

    def entry(self):
        fields = [("source", "readbuf"), ("output", "mutbuf"), ("work", "mutbuf")]
        f = self.function("canonical_graph", fields, "u32")
        p = f.params
        size = f.op("usize", "buffer.len", [p["source"]])
        bounded = self.a.both(f, self.cmp(f, "ge", size, self.c(f, 64)),
                              self.cmp(f, "le", size, self.c(f, MAX_SOURCE)))
        f.branch(bounded, "counts", list(p.values()), "invalid", [])
        p = f.block("counts", fields)
        nodes, edges = self.load(f, p["source"], self.c(f, 8)), self.load(f, p["source"], self.c(f, 16))
        available = self.cast(f, self.a.sub(f, f.op("usize", "buffer.len", [p["source"]]), self.c(f, 64)), "u64")
        node_extent_bound = f.op("u64", "int.div.checked", [available, self.c(f, 144, "u64")])
        edge_extent_bound = f.op("u64", "int.div.checked", [available, self.c(f, 160, "u64")])
        version = self.load(f, p["source"], self.c(f, 0))
        valid = self.a.both(f, self.a.either(f, self.eq(f, version, 1), self.eq(f, version, GRAPH_MAGIC)),
                            self.cmp(f, "le", nodes, node_extent_bound),
                            self.cmp(f, "le", edges, edge_extent_bound),
                            self.a.either(f, self.eq(f, version, GRAPH_MAGIC),
                                          self.eq(f, self.load(f, p["source"], self.c(f, 56)), 0)))
        f.branch(valid, "tables", list(p.values()), "invalid", [])
        p = f.block("tables", fields)
        edge_table = self.plus(f, self.mul(f, self.count(f, p["source"]), self.c(f, 144)), 64)
        payload = self.add(f, edge_table, self.mul(f, self.count(f, p["source"], True), self.c(f, 160)))
        size = f.op("usize", "buffer.len", [p["source"]])
        valid = self.a.both(
            f, self.eq(f, self.load(f, p["source"], self.c(f, 24)), 64),
            self.cmp(f, "eq", self.load(f, p["source"], self.c(f, 32)), self.cast(f, edge_table, "u64")),
            self.cmp(f, "eq", self.load(f, p["source"], self.c(f, 40)), self.cast(f, payload, "u64")),
            self.cmp(f, "eq", self.load(f, p["source"], self.c(f, 48)), self.cast(f, size, "u64")),
            self.cmp(f, "le", payload, size))
        f.branch(valid, "node_shape", list(p.values()) + [self.c(f, 0), payload], "invalid", [])
        loop = fields + [("index", "usize"), ("cursor", "usize")]
        p = f.block("node_shape", loop)
        f.branch(self.cmp(f, "lt", p["index"], self.count(f, p["source"])), "node_span", list(p.values()),
                 "edge_shape", [p[name] for name, _ in fields] + [self.c(f, 0), p["cursor"]])
        p = f.block("node_span", loop)
        cursor = f.call("u64", "record_shape", [p["source"], self.row(f, p["source"], p["index"]),
                                               self.c(f, 6), p["cursor"]])
        f.branch(self.eq(f, cursor, BAD), "invalid", [], "node_next",
                 [p[name] for name, _ in fields] + [p["index"], cursor])
        p = f.block("node_next", fields + [("index", "usize"), ("cursor", "u64")])
        f.jump("node_shape", [p[name] for name, _ in fields] + [self.plus(f, p["index"], 1), self.cast(f, p["cursor"])])
        p = f.block("edge_shape", loop)
        f.branch(self.cmp(f, "lt", p["index"], self.count(f, p["source"], True)), "edge_span", list(p.values()),
                 "payload_end", [p[name] for name, _ in fields] + [p["cursor"]])
        p = f.block("edge_span", loop)
        cursor = f.call("u64", "record_shape", [p["source"], self.row(f, p["source"], p["index"], True),
                                               self.c(f, 7), p["cursor"]])
        f.branch(self.eq(f, cursor, BAD), "invalid", [], "edge_next",
                 [p[name] for name, _ in fields] + [p["index"], cursor])
        p = f.block("edge_next", fields + [("index", "usize"), ("cursor", "u64")])
        f.jump("edge_shape", [p[name] for name, _ in fields] + [self.plus(f, p["index"], 1), self.cast(f, p["cursor"])])
        p = f.block("payload_end", fields + [("cursor", "usize")])
        f.branch(self.cmp(f, "eq", p["cursor"], f.op("usize", "buffer.len", [p["source"]])),
                 "capacity", [p[name] for name, _ in fields], "invalid", [])
        p = f.block("capacity", fields)
        count = self.total(f, p["source"])
        output = self.c(f, 64)
        workspace = self.plus(f, self.mul(f, count, self.c(f, 184)), 640)
        enough = self.a.both(f, self.cmp(f, "ge", f.op("usize", "buffer.len", [p["output"]]), output),
                             self.cmp(f, "ge", f.op("usize", "buffer.len", [p["work"]]), workspace))
        f.branch(enough, "initialize", list(p.values()), "short", [])
        p = f.block("initialize", fields)
        workspace = self.plus(f, self.mul(f, self.total(f, p["source"]), self.c(f, 184)), 640)
        f.op(None, "buffer.fill_range", [p["work"], self.c(f, 0), workspace, self.c(f, 0, "u8")])
        memo_base = self.a.select(f, self.eq(f, self.load(f, p["source"], self.c(f, 0)), GRAPH_MAGIC),
                                  self.load(f, p["source"], self.c(f, 56)), self.c(f, 0, "u64"))
        self.store(f, p["work"], self.c(f, 632), memo_base)
        f.call(None, "initialize_indices", [p["source"], p["work"]])
        f.call(None, "sort_indices", [p["source"], p["work"], self.array(f, p["source"], 0),
                                       self.array(f, p["source"], 1), self.count(f, p["source"]), self.c(f, 1, "u64")])
        result = f.call("u64", "prepare_nodes", [p["source"], p["work"]])
        f.branch(self.eq(f, result, 0), "occurrences", list(p.values()), "semantic", list(p.values()) + [result])
        p = f.block("occurrences", fields)
        f.call(None, "sort_indices", [p["source"], p["work"], self.array(f, p["source"], 2),
                                       self.array(f, p["source"], 1), self.count(f, p["source"]), self.c(f, 2, "u64")])
        result = f.call("u64", "prepare_edges", [p["source"], p["work"]])
        f.branch(self.eq(f, result, 0), "edge_order", list(p.values()), "semantic", list(p.values()) + [result])
        p = f.block("edge_order", fields)
        edge_indices = self.at_index(f, self.array(f, p["source"], 0), self.count(f, p["source"]))
        f.call(None, "sort_indices", [p["source"], p["work"], edge_indices, self.array(f, p["source"], 1),
                                       self.count(f, p["source"], True), self.c(f, 3, "u64")])
        nodes = f.call("u64", "assign_node_groups", [p["source"], p["work"]])
        self.store(f, p["work"], self.c(f, 608), nodes)
        edges = f.call("u64", "assign_edge_groups", [p["source"], p["work"]])
        self.store(f, p["work"], self.c(f, 616), edges)
        f.call(None, "write_reply", list(p.values()) + [self.c(f, 0, "u64")])
        f.ret(self.c(f, 64, "u32"))
        p = f.block("semantic", fields + [("result", "u64")])
        f.call(None, "write_reply", list(p.values()))
        f.ret(self.c(f, 64, "u32"))
        f.block("invalid", [])
        f.ret(self.c(f, 0xFFFFFFFF, "u32"))
        f.block("short", [])
        f.ret(self.c(f, 0xFFFFFFFE, "u32"))

    def generate(self, sha_source):
        helpers = self.a.imported_helpers(sha_source)
        memo_api().emit(self)
        self.entry()
        self.byte_comparator()
        self.byte_comparator(True)
        self.stable_code()
        self.record_shape()
        self.field_comparator()
        self.stream_helpers()
        self.hashes()
        self.record_hashes()
        self.record_hashes(True)
        self.edge_identity_comparator()
        self.index_comparator()
        self.merge_sort()
        self.find_node()
        self.prepare_nodes()
        self.prepare_edges()
        self.index_setup()
        self.assign_nodes()
        self.assign_edges()
        self.reply()
        signatures = {f.name: (tuple(v.kind for v in f.params.values()), f.result) for f in self.functions}
        if len(signatures) != len(self.functions):
            raise ValueError("duplicate generated function")
        for name, body in helpers.items():
            declaration = re.match(r"fn \w+\((.*?)\) -> \((.*?)\) effects", body)
            arguments = tuple(arg.split(":")[1] for arg in declaration.group(1).split(",") if arg)
            if name in signatures:
                raise ValueError("generated function shadows retained SHA helper")
            signatures[name] = (arguments, declaration.group(2) or None)
        for f in self.functions:
            for name, kinds, result in f.calls:
                if signatures.get(name) != (kinds, result):
                    raise ValueError(f"call signature changed: {f.name} -> {name}")
        source = "hia-asm.v1 hepta.hia.program.v9 codex_memory_projection_canonicalize\n"
        source += "".join(f.render() for f in self.functions)
        source += "".join(helpers.values())
        raw, ordered_sort = ordered_sort_api().generate(source.encode(), "canonical")
        return raw, {
            "schema": "codex.hia.memory-projection-canonicalize.source-generation.v1",
            "source_base": BASE,
            "source_bytes": len(raw),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
            "source_author_sha256": AUTHOR_SHA,
            "sha_helpers": {name: {"bytes": len(body.encode()), "sha256": hashlib.sha256(body.encode()).hexdigest()}
                            for name, body in helpers.items()},
            "functions": [f.name for f in self.functions] + ["sort_indices_full_stable", "complete_ordered_indices"],
            "ordered_stable_sort": ordered_sort,
            "assembler_executed": False, "vm_cases": 0, "native_calls": 0, "rust_tests": 0,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    api = author_api(args.repo / "hia/tests/fixtures/memory_projection_digest_stateless_author_v1.py")
    raw, receipt = Generator(api).generate((args.repo / api.SHA_SOURCE).read_bytes())
    path = args.repo / "hia/memory_projection_canonicalize.hepta"
    if args.write:
        path.write_bytes(raw)
    elif path.read_bytes() != raw:
        raise SystemExit("canonical-projection source differs from its complete author")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
