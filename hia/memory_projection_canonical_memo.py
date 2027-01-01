"""Private HIA-owned complete-key memo for the canonical projection owner.

The host owns allocation and exclusion only. HIA owns initialization, exact
framed keys, lookup, retained-byte accounting, SHA misses and destruction.
The unchanged stateless graph protocol remains the path for contention and
graphs larger than this optional private workspace. No input is shortened.
"""

GRAPH_MAGIC = int.from_bytes(b"HKGCAC01", "little")
CONTROL_MAGIC = int.from_bytes(b"HKGMAN01", "little")
STATE_MAGIC = int.from_bytes(b"HKGMEM01", "little")
MAX_BASE = 16 * 1024 * 1024
MAX_KEY = 16 * 1024
MAX_ENTRIES = 128 * 1024
MAX_RETAINED = 48 * 1024 * 1024
HEADER = 128
BUCKETS = 65536
ENTRY = 56
BUCKET_START = HEADER + MAX_KEY
DESCRIPTOR_START = BUCKET_START + BUCKETS * 8
BAD = (1 << 64) - 1


class Memo:
    def __init__(self, generator):
        self.g = generator

    def __getattr__(self, name):
        return getattr(self.g, name)

    def header(self, f, w, base, offset):
        return self.load(f, w, self.plus(f, base, offset))

    def set_header(self, f, w, base, offset, value):
        self.store(f, w, self.plus(f, base, offset), value)

    def base(self, f, w):
        return self.cast(f, self.load(f, w, self.c(f, 632)))

    def data(self, f, w, base):
        count = self.cast(f, self.header(f, w, base, 8))
        return self.plus(f, self.add(f, base, self.mul(f, count, self.c(f, ENTRY))), DESCRIPTOR_START)

    def descriptor(self, f, base, index):
        return self.plus(f, self.add(f, base, self.mul(f, index, self.c(f, ENTRY))), DESCRIPTOR_START)

    def increment(self, f, w, base, offset):
        old = self.header(f, w, base, offset)
        value = f.op("u64", "int.add.wrap", [old, self.c(f, 1, "u64")])
        value = self.a.select(f, self.eq(f, old, BAD), old, value)
        self.set_header(f, w, base, offset, value)

    def admission(self):
        fields = [("work", "mutbuf"), ("base", "usize")]
        f = self.function("memo_admit", fields, "bool", ("read", "trap"))
        p = f.params
        extent = f.op("usize", "buffer.len", [p["work"]])
        valid = self.a.both(f, self.cmp(f, "ge", p["base"], self.c(f, 640)),
                           self.cmp(f, "le", p["base"], self.c(f, MAX_BASE)),
                           self.eq(f, f.op("usize", "int.rem.checked", [p["base"], self.c(f, 8)]), 0),
                           self.cmp(f, "ge", extent, self.plus(f, p["base"], DESCRIPTOR_START)))
        f.branch(valid, "header", list(p.values()), "bad", [])
        p = f.block("header", fields)
        w, b = p["work"], p["base"]
        entries, budget, count, used, retained = [self.header(f, w, b, n) for n in (8, 16, 24, 32, 40)]
        valid = self.a.both(f, self.eq(f, self.header(f, w, b, 0), STATE_MAGIC),
                           self.cmp(f, "le", entries, self.c(f, MAX_ENTRIES, "u64")),
                           self.cmp(f, "le", budget, self.c(f, MAX_RETAINED, "u64")),
                           self.cmp(f, "le", count, entries),
                           self.cmp(f, "le", used, budget),
                           self.cmp(f, "le", retained, budget),
                           self.cmp(f, "le", self.header(f, w, b, 48), self.c(f, MAX_KEY, "u64")),
                           *(self.eq(f, self.header(f, w, b, n), 0) for n in (56, 64, 104, 112, 120)))
        f.branch(valid, "layout", list(p.values()), "bad", [])
        p = f.block("layout", fields)
        w, b = p["work"], p["base"]
        end = self.add(f, self.data(f, w, b), self.cast(f, self.header(f, w, b, 16)))
        retained = self.add(f, self.header(f, w, b, 32),
                            self.mul(f, self.header(f, w, b, 24), self.c(f, ENTRY, "u64")))
        f.ret(self.a.both(f, self.cmp(f, "eq", end, f.op("usize", "buffer.len", [w])),
                         self.cmp(f, "eq", retained, self.header(f, w, b, 40))))
        f.block("bad", [])
        f.ret(self.c(f, False, "bool"))

    def control(self):
        fields = [("source", "readbuf"), ("output", "mutbuf"), ("work", "mutbuf")]
        f = self.function("memo_control", fields, "u32")
        p = f.params
        valid = self.a.both(f, self.eq(f, f.op("usize", "buffer.len", [p["source"]]), 64),
                           self.cmp(f, "ge", f.op("usize", "buffer.len", [p["output"]]), self.c(f, 64)))
        f.branch(valid, "shape", list(p.values()), "bad", [])
        p = f.block("shape", fields)
        s = p["source"]
        base = self.load(f, s, self.c(f, 16))
        valid = self.a.both(f, self.eq(f, self.load(f, s, self.c(f, 0)), CONTROL_MAGIC),
                           self.cmp(f, "ge", base, self.c(f, 640, "u64")),
                           self.cmp(f, "le", base, self.c(f, MAX_BASE, "u64")),
                           self.eq(f, f.op("u64", "int.rem.checked", [base, self.c(f, 8, "u64")]), 0),
                           *(self.eq(f, self.load(f, s, self.c(f, n)), 0) for n in (40, 48, 56)))
        f.branch(valid, "action", list(p.values()) + [self.cast(f, base)], "bad", [])
        body = fields + [("base", "usize")]
        p = f.block("action", body)
        action = self.load(f, p["source"], self.c(f, 8))
        f.branch(self.eq(f, action, 1), "new_limits", list(p.values()), "existing", list(p.values()))
        p = f.block("new_limits", body)
        entries, budget = [self.load(f, p["source"], self.c(f, n)) for n in (24, 32)]
        valid = self.a.both(f, self.cmp(f, "le", entries, self.c(f, MAX_ENTRIES, "u64")),
                           self.cmp(f, "le", budget, self.c(f, MAX_RETAINED, "u64")))
        f.branch(valid, "new_extent", list(p.values()) + [entries, budget], "bad", [])
        new = body + [("entries", "u64"), ("budget", "u64")]
        p = f.block("new_extent", new)
        end = self.plus(f, self.add(f, p["base"], self.add(
            f, self.mul(f, self.cast(f, p["entries"]), self.c(f, ENTRY)), self.cast(f, p["budget"]))), DESCRIPTOR_START)
        f.branch(self.cmp(f, "eq", end, f.op("usize", "buffer.len", [p["work"]])),
                 "new_state", list(p.values()), "bad", [])
        p = f.block("new_state", new)
        zero = self.a.both(f, *(self.eq(f, self.header(f, p["work"], p["base"], n), 0) for n in range(0, HEADER, 8)))
        f.branch(zero, "initialize", list(p.values()), "bad", [])
        p = f.block("initialize", new)
        size = self.a.sub(f, f.op("usize", "buffer.len", [p["work"]]), p["base"])
        f.op(None, "buffer.fill_range", [p["work"], p["base"], size, self.c(f, 0, "u8")])
        for offset, value in ((0, self.c(f, STATE_MAGIC, "u64")), (8, p["entries"]), (16, p["budget"])):
            self.set_header(f, p["work"], p["base"], offset, value)
        f.jump("reply", [p[name] for name, _ in body] + [self.c(f, 1, "u64")])
        p = f.block("existing", body)
        action = self.load(f, p["source"], self.c(f, 8))
        valid = self.a.both(f, self.a.either(f, self.eq(f, action, 2), self.eq(f, action, 3)),
                           self.eq(f, self.load(f, p["source"], self.c(f, 24)), 0),
                           self.eq(f, self.load(f, p["source"], self.c(f, 32)), 0))
        f.branch(valid, "admit", list(p.values()) + [action], "bad", [])
        reply = body + [("action", "u64")]
        p = f.block("admit", reply)
        good = f.call("bool", "memo_admit", [p["work"], p["base"]])
        f.branch(good, "reply", list(p.values()), "bad", [])
        p = f.block("reply", reply)
        values = [self.c(f, 1, "u64"), p["action"], self.cast(f, p["base"], "u64")] + [
            self.header(f, p["work"], p["base"], n) for n in (24, 72, 80, 88, 40)]
        for offset, value in zip(range(0, 64, 8), values, strict=True):
            self.store(f, p["output"], self.c(f, offset), value)
        f.branch(self.eq(f, p["action"], 2), "destroy", [p["work"], p["base"]], "done", [])
        p = f.block("destroy", [("work", "mutbuf"), ("base", "usize")])
        size = self.a.sub(f, f.op("usize", "buffer.len", [p["work"]]), p["base"])
        f.op(None, "buffer.fill_range", [p["work"], p["base"], size, self.c(f, 0, "u8")])
        self.store(f, p["work"], self.c(f, 632), self.c(f, 0, "u64"))
        f.jump("done", [])
        f.block("done", [])
        f.ret(self.c(f, 64, "u32"))
        f.block("bad", [])
        f.ret(self.c(f, 0xFFFFFFFF, "u32"))

    def entry(self):
        fields = [("source", "readbuf"), ("output", "mutbuf"), ("work", "mutbuf")]
        f = self.function("f0", fields, "u32")
        p = f.params
        f.branch(self.cmp(f, "ge", f.op("usize", "buffer.len", [p["source"]]), self.c(f, 64)),
                 "version", list(p.values()), "bad", [])
        p = f.block("version", fields)
        version = self.load(f, p["source"], self.c(f, 0))
        f.branch(self.eq(f, version, CONTROL_MAGIC), "control", list(p.values()), "graph_version", list(p.values()) + [version])
        p = f.block("control", fields)
        f.ret(f.call("u32", "memo_control", list(p.values())))
        p = f.block("graph_version", fields + [("version", "u64")])
        f.branch(self.eq(f, p["version"], GRAPH_MAGIC), "cached_bounds", [p[name] for name, _ in fields],
                 "stateless", [p[name] for name, _ in fields])
        p = f.block("stateless", fields)
        f.ret(f.call("u32", "canonical_graph", list(p.values())))
        p = f.block("cached_bounds", fields)
        base = self.load(f, p["source"], self.c(f, 56))
        valid = self.a.both(f, self.cmp(f, "ge", base, self.c(f, 640, "u64")),
                           self.cmp(f, "le", base, self.c(f, MAX_BASE, "u64")))
        f.branch(valid, "cached_count", list(p.values()) + [self.cast(f, base)], "bad", [])
        body = fields + [("base", "usize")]
        p = f.block("cached_count", body)
        maximum = self.cast(f, f.op("usize", "int.div.checked", [
            self.a.sub(f, p["base"], self.c(f, 640)), self.c(f, 184)]), "u64")
        nodes, edges = [self.load(f, p["source"], self.c(f, n)) for n in (8, 16)]
        good = self.a.both(f, self.cmp(f, "le", nodes, maximum), self.cmp(f, "le", edges, maximum))
        f.branch(good, "cached_total", list(p.values()) + [maximum, nodes, edges], "bad", [])
        p = f.block("cached_total", body + [("maximum", "u64"), ("nodes", "u64"), ("edges", "u64")])
        good = self.cmp(f, "le", self.add(f, p["nodes"], p["edges"]), p["maximum"])
        f.branch(good, "cached_admit", [p[name] for name, _ in body], "bad", [])
        p = f.block("cached_admit", body)
        good = f.call("bool", "memo_admit", [p["work"], p["base"]])
        f.branch(good, "cached_call", list(p.values()), "bad", [])
        p = f.block("cached_call", body)
        result = f.call("u32", "canonical_graph", [p[name] for name, _ in fields])
        f.branch(self.eq(f, self.header(f, p["work"], p["base"], 64), 0), "result", [result], "bad", [])
        p = f.block("result", [("result", "u32")])
        f.ret(p["result"])
        f.block("bad", [])
        f.ret(self.c(f, 0xFFFFFFFF, "u32"))

    def begin(self):
        f = self.function("memo_begin", [("work", "mutbuf")], None)
        w = f.params["work"]
        base = self.base(f, w)
        f.branch(self.eq(f, base, 0), "done", [], "start", [w, base])
        p = f.block("start", [("work", "mutbuf"), ("base", "usize")])
        self.set_header(f, p["work"], p["base"], 48, self.c(f, 0, "u64"))
        self.set_header(f, p["work"], p["base"], 56, self.c(f, 1, "u64"))
        f.jump("done", [])
        f.block("done", [])
        f.ret()

    def absorb_work(self):
        fields = [("work", "mutbuf"), ("at", "usize"), ("end", "usize"), ("used", "u64"), ("total", "u64")]
        f = self.function("memo_hash_work", fields[:1] + [("start", "usize"), ("length", "usize")], None)
        p = f.params
        f.jump("loop", [p["work"], p["start"], self.add(f, p["start"], p["length"]),
                        self.load(f, p["work"], self.c(f, 24)), self.load(f, p["work"], self.c(f, 16))])
        p = f.block("loop", fields)
        f.branch(self.cmp(f, "lt", p["at"], p["end"]), "width", list(p.values()), "done", [p["work"], p["used"], p["total"]])
        p = f.block("width", fields)
        wide = self.a.both(f, self.cmp(f, "ge", self.a.sub(f, p["end"], p["at"]), self.c(f, 8)),
                          self.cmp(f, "le", p["used"], self.c(f, 56, "u64")))
        f.branch(wide, "word", list(p.values()), "byte", list(p.values()))
        for label, step in (("word", 8), ("byte", 1)):
            p = f.block(label, fields)
            destination = self.plus(f, self.cast(f, p["used"]), 64)
            if step == 8:
                self.store(f, p["work"], destination, self.load(f, p["work"], p["at"]))
            else:
                f.op(None, "buffer.store", [p["work"], destination, f.op("u8", "buffer.load", [p["work"], p["at"]])])
            f.jump("advance", [p["work"], self.plus(f, p["at"], step), p["end"],
                               self.plus(f, p["used"], step), self.plus(f, p["total"], step)])
        p = f.block("advance", fields)
        f.branch(self.eq(f, p["used"], 64), "compress", list(p.values()), "loop", list(p.values()))
        p = f.block("compress", fields)
        f.call(None, "compress_block", [p["work"]])
        f.jump("loop", [p["work"], p["at"], p["end"], self.c(f, 0, "u64"), p["total"]])
        p = f.block("done", [("work", "mutbuf"), ("used", "u64"), ("total", "u64")])
        self.store(f, p["work"], self.c(f, 16), p["total"])
        self.store(f, p["work"], self.c(f, 24), p["used"])
        f.ret()

    def reserve(self):
        fields = [("work", "mutbuf"), ("amount", "usize")]
        f = self.function("memo_reserve", fields, "u64")
        p = f.params
        base = self.base(f, p["work"])
        f.branch(self.eq(f, base, 0), "uncached", [], "state", list(p.values()) + [base])
        state = fields + [("base", "usize")]
        p = f.block("state", state)
        collecting = self.header(f, p["work"], p["base"], 56)
        f.branch(self.eq(f, collecting, 1), "bound", list(p.values()), "uncached", [])
        p = f.block("bound", state)
        length = self.header(f, p["work"], p["base"], 48)
        remaining = self.a.sub(f, self.c(f, MAX_KEY, "u64"), length)
        f.branch(self.cmp(f, "le", self.cast(f, p["amount"], "u64"), remaining),
                 "reserve", list(p.values()) + [length], "flush", [p["work"], p["base"], length])
        p = f.block("reserve", state + [("length", "u64")])
        offset = self.plus(f, self.add(f, p["base"], self.cast(f, p["length"])), HEADER)
        self.set_header(f, p["work"], p["base"], 48, self.add(f, p["length"], self.cast(f, p["amount"], "u64")))
        f.ret(self.cast(f, offset, "u64"))
        p = f.block("flush", [("work", "mutbuf"), ("base", "usize"), ("length", "u64")])
        self.set_header(f, p["work"], p["base"], 56, self.c(f, 0, "u64"))
        self.increment(f, p["work"], p["base"], 88)
        f.call(None, "memo_hash_work", [p["work"], self.plus(f, p["base"], HEADER), self.cast(f, p["length"])])
        f.jump("uncached", [])
        f.block("uncached", [])
        f.ret(self.c(f, BAD, "u64"))

    def append(self):
        for name, kind, amount, original in (
            ("memo_append_u64_be", "u64", 8, "canonical_append_u64_be"),
            ("memo_append_one_byte", "u8", 1, "append_one_byte"),
        ):
            fields = [("work", "mutbuf"), ("value", kind)]
            f = self.function(name, fields, None)
            p = f.params
            offset = f.call("u64", "memo_reserve", [p["work"], self.c(f, amount)])
            f.branch(self.eq(f, offset, BAD), "stream", list(p.values()), "save", list(p.values()) + [self.cast(f, offset)])
            p = f.block("save", fields + [("offset", "usize")])
            if amount == 8:
                self.store(f, p["work"], p["offset"], p["value"], endian="be")
            else:
                f.op(None, "buffer.store", [p["work"], p["offset"], p["value"]])
            f.ret()
            p = f.block("stream", fields)
            f.call(None, original, list(p.values()))
            f.ret()
        fields = [("source", "readbuf"), ("work", "mutbuf"), ("start", "usize"), ("length", "usize")]
        f = self.function("memo_absorb_bytes", fields, None)
        p = f.params
        offset = f.call("u64", "memo_reserve", [p["work"], p["length"]])
        f.branch(self.eq(f, offset, BAD), "stream", list(p.values()), "save", list(p.values()) + [self.cast(f, offset)])
        p = f.block("save", fields + [("offset", "usize")])
        f.jump("copy", list(p.values()) + [self.c(f, 0)])
        copy = fields + [("offset", "usize"), ("index", "usize")]
        p = f.block("copy", copy)
        f.branch(self.cmp(f, "lt", p["index"], p["length"]), "copy_width", list(p.values()), "copy_done", [])
        p = f.block("copy_width", copy)
        wide = self.cmp(f, "ge", self.a.sub(f, p["length"], p["index"]), self.c(f, 8))
        f.branch(wide, "copy_word", list(p.values()), "copy_byte", list(p.values()))
        for label, step in (("copy_word", 8), ("copy_byte", 1)):
            p = f.block(label, copy)
            source = self.add(f, p["start"], p["index"])
            destination = self.add(f, p["offset"], p["index"])
            if step == 8:
                self.store(f, p["work"], destination, self.load(f, p["source"], source))
            else:
                f.op(None, "buffer.store", [p["work"], destination, f.op("u8", "buffer.load", [p["source"], source])])
            f.jump("copy", [p[name] for name, _ in copy[:-1]] + [self.plus(f, p["index"], step)])
        f.block("copy_done", [])
        f.ret()
        p = f.block("stream", fields)
        f.call(None, "canonical_absorb_bytes", list(p.values()))
        f.ret()

    def key_bucket(self):
        fields = [("work", "mutbuf"), ("at", "usize"), ("end", "usize"), ("hash", "u64")]
        f = self.function("memo_key_bucket", [("work", "mutbuf"), ("base", "usize")], "usize", ("read", "trap"))
        p = f.params
        start = self.plus(f, p["base"], HEADER)
        f.jump("loop", [p["work"], start, self.add(f, start, self.cast(f, self.header(f, p["work"], p["base"], 48))),
                        self.c(f, 0x9e3779b97f4a7c15, "u64")])
        p = f.block("loop", fields)
        f.branch(self.cmp(f, "lt", p["at"], p["end"]), "width", list(p.values()), "done", [p["hash"]])
        p = f.block("width", fields)
        wide = self.cmp(f, "ge", self.a.sub(f, p["end"], p["at"]), self.c(f, 8))
        f.branch(wide, "word", list(p.values()), "byte", list(p.values()))
        for label, step in (("word", 8), ("byte", 1)):
            p = f.block(label, fields)
            value = self.load(f, p["work"], p["at"]) if step == 8 else self.cast(f, f.op("u8", "buffer.load", [p["work"], p["at"]]), "u64")
            left = f.op("u64", "int.shl.checked", [p["hash"], self.c(f, 7, "u64")])
            right = f.op("u64", "int.shr.checked", [p["hash"], self.c(f, 57, "u64")])
            rotated = f.op("u64", "bit.or", [left, right])
            hashed = f.op("u64", "bit.xor", [rotated, value])
            f.jump("loop", [p["work"], self.plus(f, p["at"], step), p["end"], hashed])
        p = f.block("done", [("hash", "u64")])
        mixed = p["hash"]
        for multiplier in (0xFF51AFD7ED558CCD, 0xC4CEB9FE1A85EC53):
            shifted = f.op("u64", "int.shr.checked", [mixed, self.c(f, 33, "u64")])
            mixed = f.op("u64", "bit.xor", [mixed, shifted])
            mixed = f.op("u64", "int.mul.wrap", [mixed, self.c(f, multiplier, "u64")])
        shifted = f.op("u64", "int.shr.checked", [mixed, self.c(f, 33, "u64")])
        mixed = f.op("u64", "bit.xor", [mixed, shifted])
        bucket = f.op("u64", "bit.and", [mixed, self.c(f, BUCKETS - 1, "u64")])
        f.ret(self.cast(f, bucket))

    def equal(self):
        fields = [("work", "mutbuf"), ("left", "usize"), ("right", "usize"), ("length", "usize"), ("index", "usize")]
        f = self.function("memo_equal", fields[:4], "bool", ("read", "trap"))
        p = f.params
        f.jump("loop", list(p.values()) + [self.c(f, 0)])
        p = f.block("loop", fields)
        f.branch(self.cmp(f, "lt", p["index"], p["length"]), "width", list(p.values()), "yes", [])
        p = f.block("width", fields)
        wide = self.cmp(f, "ge", self.a.sub(f, p["length"], p["index"]), self.c(f, 8))
        f.branch(wide, "word", list(p.values()), "byte", list(p.values()))
        for label, step in (("word", 8), ("byte", 1)):
            p = f.block(label, fields)
            a, b = self.add(f, p["left"], p["index"]), self.add(f, p["right"], p["index"])
            left = self.load(f, p["work"], a) if step == 8 else f.op("u8", "buffer.load", [p["work"], a])
            right = self.load(f, p["work"], b) if step == 8 else f.op("u8", "buffer.load", [p["work"], b])
            good = self.cmp(f, "eq", left, right)
            f.branch(good, "loop", [p[n] for n, _ in fields[:4]] + [self.plus(f, p["index"], step)], "no", [])
        f.block("yes", [])
        f.ret(self.c(f, True, "bool"))
        f.block("no", [])
        f.ret(self.c(f, False, "bool"))

    def lookup(self):
        fields = [("work", "mutbuf"), ("base", "usize"), ("bucket", "usize")]
        f = self.function("memo_lookup", fields, "u64")
        p = f.params
        at = self.plus(f, self.add(f, p["base"], self.mul(f, p["bucket"], self.c(f, 8))), BUCKET_START)
        f.jump("loop", [p["work"], p["base"], self.load(f, p["work"], at)])
        loop = [("work", "mutbuf"), ("base", "usize"), ("entry", "u64")]
        p = f.block("loop", loop)
        f.branch(self.eq(f, p["entry"], 0), "missing", [], "bound", list(p.values()))
        p = f.block("bound", loop)
        good = self.cmp(f, "le", p["entry"], self.header(f, p["work"], p["base"], 24))
        f.branch(good, "descriptor", list(p.values()), "bad", [p["work"], p["base"]])
        p = f.block("descriptor", loop)
        index = self.cast(f, self.a.sub(f, p["entry"], self.c(f, 1, "u64")))
        descriptor = self.descriptor(f, p["base"], index)
        offset, length, next_entry = [self.load(f, p["work"], descriptor, n) for n in (0, 8, 16)]
        used = self.header(f, p["work"], p["base"], 32)
        good = self.a.both(f, self.cmp(f, "le", offset, used),
                           self.cmp(f, "le", length, self.c(f, MAX_KEY, "u64")),
                           self.cmp(f, "lt", next_entry, p["entry"]))
        f.branch(good, "extent", list(p.values()) + [descriptor, offset, length, next_entry], "bad", [p["work"], p["base"]])
        body = loop + [("descriptor", "usize"), ("offset", "u64"), ("length", "u64"), ("next", "u64")]
        p = f.block("extent", body)
        remaining = self.a.sub(f, self.header(f, p["work"], p["base"], 32), p["offset"])
        f.branch(self.cmp(f, "le", p["length"], remaining), "length", list(p.values()), "bad", [p["work"], p["base"]])
        p = f.block("length", body)
        same = self.cmp(f, "eq", p["length"], self.header(f, p["work"], p["base"], 48))
        f.branch(same, "equal", list(p.values()), "next", [p["work"], p["base"], p["next"]])
        p = f.block("equal", body)
        stored = self.add(f, self.data(f, p["work"], p["base"]), self.cast(f, p["offset"]))
        same = f.call("bool", "memo_equal", [p["work"], self.plus(f, p["base"], HEADER), stored, self.cast(f, p["length"])])
        f.branch(same, "found", [p["descriptor"]], "next", [p["work"], p["base"], p["next"]])
        p = f.block("next", loop)
        f.jump("loop", list(p.values()))
        p = f.block("found", [("descriptor", "usize")])
        f.ret(self.cast(f, p["descriptor"], "u64"))
        p = f.block("bad", [("work", "mutbuf"), ("base", "usize")])
        self.set_header(f, p["work"], p["base"], 64, self.c(f, 1, "u64"))
        f.ret(self.c(f, BAD, "u64"))
        f.block("missing", [])
        f.ret(self.c(f, 0, "u64"))

    def insert(self):
        fields = [("work", "mutbuf"), ("base", "usize"), ("bucket", "usize")]
        f = self.function("memo_insert", fields, None)
        p = f.params
        count = self.header(f, p["work"], p["base"], 24)
        next_bytes = self.plus(f, self.add(f, self.header(f, p["work"], p["base"], 40),
                                         self.header(f, p["work"], p["base"], 48)), ENTRY)
        good = self.a.both(f, self.cmp(f, "lt", count, self.header(f, p["work"], p["base"], 8)),
                           self.cmp(f, "le", next_bytes, self.header(f, p["work"], p["base"], 16)))
        f.branch(good, "save", list(p.values()) + [count, next_bytes], "done", [])
        p = f.block("save", fields + [("count", "u64"), ("retained", "u64")])
        w, b = p["work"], p["base"]
        key_length, used = self.header(f, w, b, 48), self.header(f, w, b, 32)
        descriptor = self.descriptor(f, b, self.cast(f, p["count"]))
        bucket = self.plus(f, self.add(f, b, self.mul(f, p["bucket"], self.c(f, 8))), BUCKET_START)
        previous = self.load(f, w, bucket)
        # Existing bucket heads were admitted by memo_lookup before insertion.
        self.store(f, w, descriptor, used)
        self.store(f, w, descriptor, key_length, 8)
        self.store(f, w, descriptor, previous, 16)
        for off in range(0, 32, 8):
            self.store(f, w, descriptor, self.load(f, w, self.c(f, 320 + off)), 24 + off)
        destination = self.add(f, self.data(f, w, b), self.cast(f, used))
        f.op(None, "buffer.move_within", [w, destination, self.plus(f, b, HEADER), self.cast(f, key_length)])
        self.store(f, w, bucket, self.plus(f, p["count"], 1))
        self.set_header(f, w, b, 24, self.plus(f, p["count"], 1))
        self.set_header(f, w, b, 32, self.add(f, used, key_length))
        self.set_header(f, w, b, 40, p["retained"])
        f.jump("done", [])
        f.block("done", [])
        f.ret()

    def finish(self):
        f = self.function("memo_finish", [("work", "mutbuf")], None)
        w = f.params["work"]
        base = self.base(f, w)
        f.branch(self.eq(f, base, 0), "stream", [w], "state", [w, base])
        fields = [("work", "mutbuf"), ("base", "usize")]
        p = f.block("state", fields)
        collecting = self.header(f, p["work"], p["base"], 56)
        f.branch(self.eq(f, collecting, 1), "lookup", list(p.values()), "stream", [p["work"]])
        p = f.block("lookup", fields)
        self.set_header(f, p["work"], p["base"], 56, self.c(f, 0, "u64"))
        bucket = f.call("usize", "memo_key_bucket", list(p.values()))
        result = f.call("u64", "memo_lookup", list(p.values()) + [bucket])
        f.branch(self.eq(f, result, BAD), "done", [], "choose", list(p.values()) + [bucket, result])
        body = fields + [("bucket", "usize"), ("result", "u64")]
        p = f.block("choose", body)
        f.branch(self.eq(f, p["result"], 0), "calculate", [p["work"], p["base"], p["bucket"]],
                 "hit", [p["work"], p["base"], self.cast(f, p["result"])])
        p = f.block("hit", fields + [("descriptor", "usize")])
        for off in range(0, 32, 8):
            self.store(f, p["work"], self.c(f, 320 + off), self.load(f, p["work"], p["descriptor"], 24 + off))
        self.store(f, p["work"], self.c(f, 8), self.c(f, 2, "u64"))
        self.store(f, p["work"], self.c(f, 16), self.header(f, p["work"], p["base"], 48))
        self.store(f, p["work"], self.c(f, 24), self.c(f, 0, "u64"))
        self.increment(f, p["work"], p["base"], 72)
        f.jump("done", [])
        p = f.block("calculate", fields + [("bucket", "usize")])
        f.call(None, "memo_hash_work", [p["work"], self.plus(f, p["base"], HEADER),
                                       self.cast(f, self.header(f, p["work"], p["base"], 48))])
        f.call(None, "finish_stream", [p["work"]])
        self.increment(f, p["work"], p["base"], 80)
        f.call(None, "memo_insert", list(p.values()))
        f.jump("done", [])
        p = f.block("stream", [("work", "mutbuf")])
        f.call(None, "finish_stream", [p["work"]])
        f.jump("done", [])
        f.block("done", [])
        f.ret()

    def generate(self):
        self.entry()
        self.admission()
        self.control()
        self.begin()
        self.absorb_work()
        self.reserve()
        self.append()
        self.key_bucket()
        self.equal()
        self.lookup()
        self.insert()
        self.finish()


def emit(generator):
    Memo(generator).generate()
