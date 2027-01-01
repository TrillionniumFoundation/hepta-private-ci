"""HIA-owned complete canonical projection frame cache.

Original protocol version 1 and the nine standard SHA helpers are retained.
Every cached request parses every original typed field before exact lookup.
Capture overflow hashes the complete staged prefix and all remaining bytes.
"""

CONTROL_MAGIC = int.from_bytes(b"HPDMAN01", "little")
CACHED_MAGIC = int.from_bytes(b"HPDCAC01", "little")
STATE_MAGIC = int.from_bytes(b"HPDMEM01", "little")
BASE = 608
MAX_KEY = 48 * 1024 * 1024
MAX_ENTRIES = 8
MAX_RETAINED = 48 * 1024 * 1024
HEADER = 128
ENTRY = 56
DESCRIPTOR_START = HEADER + MAX_KEY
MAX_WORKSPACE = BASE + DESCRIPTOR_START + MAX_ENTRIES * ENTRY + MAX_RETAINED
BAD = (1 << 64) - 1


class Adapter:
    def __init__(self, author):
        self.a = author
        self.functions = []

    def function(self, name, fields, result="u32", effects=("read", "write", "trap")):
        f = self.a.Function(name, fields, result, list(effects))
        self.functions.append(f)
        return f

    def c(self, f, value, kind="usize"):
        return self.a.c(f, value, kind)

    def cast(self, f, value, kind="usize"):
        return self.a.cast(f, value, kind)

    def eq(self, f, value, number):
        return self.a.eq(f, value, number)

    def cmp(self, f, relation, left, right):
        return self.a.compare(f, relation, left, right)

    def add(self, f, left, right):
        return self.a.add(f, left, right)

    def plus(self, f, value, amount):
        return self.add(f, value, self.c(f, amount, value.kind))

    def mul(self, f, left, right):
        return f.op(left.kind, "int.mul.checked", [left, right])

    def load(self, f, buffer, offset, extra=0, endian="le"):
        if extra:
            offset = self.plus(f, offset, extra)
        return f.op("u64", "buffer.load.u64." + endian, [buffer, offset])

    def store(self, f, buffer, offset, value, extra=0, endian="le"):
        if extra:
            offset = self.plus(f, offset, extra)
        f.op(None, "buffer.store.u64." + endian, [buffer, offset, value])


class Memo:
    def __init__(self, generator):
        self.g = generator

    def __getattr__(self, name):
        return getattr(self.g, name)

    def base(self, f, _work):
        return self.c(f, BASE)

    def header(self, f, w, base, offset):
        return self.load(f, w, self.plus(f, base, offset))


    def set_header(self, f, w, base, offset, value):
        self.store(f, w, self.plus(f, base, offset), value)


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
        valid = self.a.both(
            f, self.eq(f, p["base"], BASE),
            self.cmp(f, "ge", f.op("usize", "buffer.len", [p["work"]]),
                     self.c(f, BASE + DESCRIPTOR_START)),
        )
        f.branch(valid, "header", list(p.values()), "bad", [])
        p = f.block("header", fields)
        w, b = p["work"], p["base"]
        entries, budget, count, used, retained, length, collecting = [
            self.header(f, w, b, n) for n in (8, 16, 24, 32, 40, 48, 56)
        ]
        valid = self.a.both(
            f, self.eq(f, self.header(f, w, b, 0), STATE_MAGIC),
            self.cmp(f, "le", entries, self.c(f, MAX_ENTRIES, "u64")),
            self.cmp(f, "le", budget, self.c(f, MAX_RETAINED, "u64")),
            self.cmp(f, "le", count, entries), self.cmp(f, "le", used, budget),
            self.cmp(f, "le", retained, budget),
            self.cmp(f, "le", length, self.c(f, MAX_KEY, "u64")),
            self.cmp(f, "le", collecting, self.c(f, 1, "u64")),
            *(self.eq(f, self.header(f, w, b, n), 0) for n in (64, 96, 104, 112, 120)),
        )
        f.branch(valid, "layout", list(p.values()), "bad", [])
        p = f.block("layout", fields)
        w, b = p["work"], p["base"]
        end = self.add(f, self.data(f, w, b), self.cast(f, self.header(f, w, b, 16)))
        retained = self.add(
            f, self.header(f, w, b, 32),
            self.mul(f, self.header(f, w, b, 24), self.c(f, ENTRY, "u64")),
        )
        same = self.a.both(
            f, self.cmp(f, "eq", end, f.op("usize", "buffer.len", [w])),
            self.cmp(f, "eq", retained, self.header(f, w, b, 40)),
            self.a.either(
                f, self.eq(f, self.header(f, w, b, 56), 0),
                self.cmp(f, "eq", self.header(f, w, b, 48), self.load(f, w, self.c(f, 16))),
            ),
        )
        f.branch(same, "entries", list(p.values()) + [self.c(f, 0), self.c(f, 0, "u64")], "bad", [])
        loop = fields + [("index", "usize"), ("offset", "u64")]
        p = f.block("entries", loop)
        count = self.cast(f, self.header(f, p["work"], p["base"], 24))
        f.branch(self.cmp(f, "lt", p["index"], count), "item", list(p.values()),
                 "done", [p["work"], p["base"], p["offset"]])
        p = f.block("item", loop)
        descriptor = self.descriptor(f, p["base"], p["index"])
        offset = self.load(f, p["work"], descriptor)
        length = self.load(f, p["work"], descriptor, 8)
        used = self.header(f, p["work"], p["base"], 32)
        good = self.a.both(
            f, self.cmp(f, "eq", offset, p["offset"]),
            self.cmp(f, "le", offset, used),
            self.cmp(f, "le", length, self.c(f, MAX_KEY, "u64")),
            self.eq(f, self.load(f, p["work"], descriptor, 16), 0),
        )
        f.branch(good, "extent", list(p.values()) + [length], "bad", [])
        p = f.block("extent", loop + [("length", "u64")])
        room = self.a.sub(f, self.header(f, p["work"], p["base"], 32), p["offset"])
        f.branch(self.cmp(f, "le", p["length"], room), "next", list(p.values()), "bad", [])
        p = f.block("next", loop + [("length", "u64")])
        f.jump("entries", [p["work"], p["base"], self.plus(f, p["index"], 1),
                           self.add(f, p["offset"], p["length"])])
        p = f.block("done", fields + [("offset", "u64")])
        f.ret(self.cmp(f, "eq", p["offset"], self.header(f, p["work"], p["base"], 32)))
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
                           self.eq(f, base, BASE),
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
        f.op(None, "buffer.fill_range", [p["work"], self.c(f, 0), self.c(f, BASE), self.c(f, 0, "u8")])
        for offset, value in ((0, self.c(f, STATE_MAGIC, "u64")), (8, p["entries"]), (16, p["budget"])):
            self.set_header(f, p["work"], p["base"], offset, value)
        f.jump("reply", [p[name] for name, _ in body] + [self.c(f, 1, "u64")])
        p = f.block("existing", body)
        action = self.load(f, p["source"], self.c(f, 8))
        valid = self.a.both(f, self.a.either(f, self.eq(f, action, 2), self.eq(f, action, 3), self.eq(f, action, 4)),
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
        f.branch(self.eq(f, p["action"], 2), "destroy", [p["work"], p["base"]], "release_check", list(p.values()))
        p = f.block("release_check", reply)
        f.branch(self.eq(f, p["action"], 4), "release", [p["work"], p["base"]], "done", [])
        p = f.block("release", [("work", "mutbuf"), ("base", "usize")])
        f.op(None, "buffer.fill_range", [p["work"], self.c(f, 0), self.c(f, BASE), self.c(f, 0, "u8")])
        self.set_header(f, p["work"], p["base"], 48, self.c(f, 0, "u64"))
        self.set_header(f, p["work"], p["base"], 56, self.c(f, 0, "u64"))
        f.jump("done", [])
        p = f.block("destroy", [("work", "mutbuf"), ("base", "usize")])
        size = self.a.sub(f, f.op("usize", "buffer.len", [p["work"]]), p["base"])
        f.op(None, "buffer.fill_range", [p["work"], p["base"], size, self.c(f, 0, "u8")])
        f.op(None, "buffer.fill_range", [p["work"], self.c(f, 0), self.c(f, BASE), self.c(f, 0, "u8")])
        f.jump("done", [])
        f.block("done", [])
        f.ret(self.c(f, 64, "u32"))
        f.block("bad", [])
        f.ret(self.c(f, 0xFFFFFFFF, "u32"))



    def begin(self):
        f = self.function("memo_begin", [("work", "mutbuf")], None)
        w = f.params["work"]
        base = self.base(f, w)
        self.set_header(f, w, base, 48, self.c(f, 0, "u64"))
        self.set_header(f, w, base, 56, self.c(f, 1, "u64"))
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
        collecting = self.header(f, p["work"], base, 56)
        f.branch(self.eq(f, collecting, 1), "bound", list(p.values()) + [base], "uncached", [])
        state = fields + [("base", "usize")]
        p = f.block("bound", state)
        length = self.header(f, p["work"], p["base"], 48)
        remaining = self.a.sub(f, self.c(f, MAX_KEY, "u64"), length)
        f.branch(self.cmp(f, "le", self.cast(f, p["amount"], "u64"), remaining),
                 "reserve", list(p.values()) + [length], "flush", [p["work"], p["base"], length])
        p = f.block("reserve", state + [("length", "u64")])
        offset = self.plus(f, self.add(f, p["base"], self.cast(f, p["length"])), HEADER)
        length = self.add(f, p["length"], self.cast(f, p["amount"], "u64"))
        self.set_header(f, p["work"], p["base"], 48, length)
        self.store(f, p["work"], self.c(f, 16), length)
        self.store(f, p["work"], self.c(f, 24),
                   f.op("u64", "bit.and", [length, self.c(f, 63, "u64")]))
        f.ret(self.cast(f, offset, "u64"))
        p = f.block("flush", [("work", "mutbuf"), ("base", "usize"), ("length", "u64")])
        self.set_header(f, p["work"], p["base"], 56, self.c(f, 0, "u64"))
        self.increment(f, p["work"], p["base"], 88)
        self.store(f, p["work"], self.c(f, 16), self.c(f, 0, "u64"))
        self.store(f, p["work"], self.c(f, 24), self.c(f, 0, "u64"))
        f.call(None, "memo_hash_work", [p["work"], self.plus(f, p["base"], HEADER), self.cast(f, p["length"])])
        f.jump("uncached", [])
        f.block("uncached", [])
        f.ret(self.c(f, BAD, "u64"))

    def append(self):
        for name, kind, amount, original in (
            ("memo_append_u64_be", "u64", 8, "projection_append_u64_be"),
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
        f.call(None, "projection_absorb_bytes", list(p.values()))
        f.ret()


    def key_bucket(self):
        f = self.function("memo_key_bucket", [("work", "mutbuf"), ("base", "usize")], "usize", ())
        f.ret(self.c(f, 0))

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
        f = self.function("memo_lookup", fields, "u64", ("read", "trap"))
        p = f.params
        f.jump("loop", [p["work"], p["base"], self.c(f, 0)])
        loop = [("work", "mutbuf"), ("base", "usize"), ("index", "usize")]
        p = f.block("loop", loop)
        count = self.cast(f, self.header(f, p["work"], p["base"], 24))
        f.branch(self.cmp(f, "lt", p["index"], count), "length", list(p.values()), "missing", [])
        p = f.block("length", loop)
        descriptor = self.descriptor(f, p["base"], p["index"])
        length = self.load(f, p["work"], descriptor, 8)
        same = self.cmp(f, "eq", length, self.header(f, p["work"], p["base"], 48))
        f.branch(same, "equal", list(p.values()) + [descriptor, self.cast(f, length)],
                 "next", list(p.values()))
        p = f.block("equal", loop + [("descriptor", "usize"), ("length", "usize")])
        stored = self.add(f, self.data(f, p["work"], p["base"]), self.cast(f, self.load(f, p["work"], p["descriptor"])))
        same = f.call("bool", "memo_equal", [p["work"], self.plus(f, p["base"], HEADER), stored, p["length"]])
        f.branch(same, "found", [p["descriptor"]], "next", [p[name] for name, _ in loop])
        p = f.block("next", loop)
        f.jump("loop", [p["work"], p["base"], self.plus(f, p["index"], 1)])
        p = f.block("found", [("descriptor", "usize")])
        f.ret(self.cast(f, p["descriptor"], "u64"))
        f.block("missing", [])
        f.ret(self.c(f, 0, "u64"))



    def insert(self):
        fields = [("work", "mutbuf"), ("base", "usize"), ("bucket", "usize")]
        f = self.function("memo_insert", fields, None)
        p = f.params
        needed = self.plus(f, self.header(f, p["work"], p["base"], 48), ENTRY)
        fits = self.a.both(
            f, self.cmp(f, "gt", self.header(f, p["work"], p["base"], 8), self.c(f, 0, "u64")),
            self.cmp(f, "le", needed, self.header(f, p["work"], p["base"], 16)),
        )
        f.branch(fits, "room", list(p.values()) + [needed], "done", [])
        state = fields + [("needed", "u64")]
        p = f.block("room", state)
        count = self.header(f, p["work"], p["base"], 24)
        retained = self.add(f, self.header(f, p["work"], p["base"], 40), p["needed"])
        fits = self.a.both(
            f, self.cmp(f, "lt", count, self.header(f, p["work"], p["base"], 8)),
            self.cmp(f, "le", retained, self.header(f, p["work"], p["base"], 16)),
        )
        f.branch(fits, "save", list(p.values()) + [count, retained], "evict", list(p.values()))
        p = f.block("evict", state)
        first = self.descriptor(f, p["base"], self.c(f, 0))
        drop = self.load(f, p["work"], first, 8)
        used = self.a.sub(f, self.header(f, p["work"], p["base"], 32), drop)
        data = self.data(f, p["work"], p["base"])
        f.op(None, "buffer.move_within", [p["work"], data, self.add(f, data, self.cast(f, drop)), self.cast(f, used)])
        count = self.a.sub(f, self.header(f, p["work"], p["base"], 24), self.c(f, 1, "u64"))
        retained = self.a.sub(f, self.header(f, p["work"], p["base"], 40), self.plus(f, drop, ENTRY))
        self.set_header(f, p["work"], p["base"], 24, count)
        self.set_header(f, p["work"], p["base"], 32, used)
        self.set_header(f, p["work"], p["base"], 40, retained)
        f.jump("move", list(p.values()) + [drop, self.cast(f, count), self.c(f, 0)])
        moving = state + [("drop", "u64"), ("count", "usize"), ("index", "usize")]
        p = f.block("move", moving)
        f.branch(self.cmp(f, "lt", p["index"], p["count"]), "move_one", list(p.values()),
                 "clear", list(p.values()))
        p = f.block("move_one", moving)
        destination = self.descriptor(f, p["base"], p["index"])
        source = self.descriptor(f, p["base"], self.plus(f, p["index"], 1))
        f.op(None, "buffer.move_within", [p["work"], destination, source, self.c(f, ENTRY)])
        offset = self.load(f, p["work"], destination)
        self.store(f, p["work"], destination, self.a.sub(f, offset, p["drop"]))
        f.jump("move", [p[name] for name, _ in moving[:-1]] + [self.plus(f, p["index"], 1)])
        p = f.block("clear", moving)
        f.op(None, "buffer.fill_range", [p["work"], self.descriptor(f, p["base"], p["count"]),
                                         self.c(f, ENTRY), self.c(f, 0, "u8")])
        f.jump("room", [p[name] for name, _ in state])
        p = f.block("save", state + [("count", "u64"), ("retained", "u64")])
        w, b = p["work"], p["base"]
        key_length, used = self.header(f, w, b, 48), self.header(f, w, b, 32)
        descriptor = self.descriptor(f, b, self.cast(f, p["count"]))
        self.store(f, w, descriptor, used)
        self.store(f, w, descriptor, key_length, 8)
        self.store(f, w, descriptor, self.c(f, 0, "u64"), 16)
        for off in range(0, 32, 8):
            self.store(f, w, descriptor, self.load(f, w, self.c(f, 320 + off)), 24 + off)
        destination = self.add(f, self.data(f, w, b), self.cast(f, used))
        f.op(None, "buffer.move_within", [w, destination, self.plus(f, b, HEADER), self.cast(f, key_length)])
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
        self.store(f, p["work"], self.c(f, 16), self.c(f, 0, "u64"))
        self.store(f, p["work"], self.c(f, 24), self.c(f, 0, "u64"))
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


    def entry(self):
        fields = [("source", "readbuf"), ("output", "mutbuf"), ("work", "mutbuf")]
        f = self.function("f0", fields, "u32")
        p = f.params
        f.branch(self.cmp(f, "ge", f.op("usize", "buffer.len", [p["source"]]), self.c(f, 64)),
                 "version", list(p.values()), "stateless", list(p.values()))
        p = f.block("version", fields)
        version = self.load(f, p["source"], self.c(f, 0))
        f.branch(self.eq(f, version, CONTROL_MAGIC), "control", list(p.values()),
                 "cached_version", list(p.values()) + [version])
        p = f.block("control", fields)
        f.ret(f.call("u32", "memo_control", list(p.values())))
        p = f.block("cached_version", fields + [("version", "u64")])
        f.branch(self.eq(f, p["version"], CACHED_MAGIC), "cached", [p[name] for name, _ in fields],
                 "stateless", [p[name] for name, _ in fields])
        p = f.block("cached", fields)
        f.ret(f.call("u32", "projection_cached", list(p.values())))
        p = f.block("stateless", fields)
        f.ret(f.call("u32", "projection_stateless", list(p.values())))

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


def emit(author):
    generator = Adapter(author)
    Memo(generator).generate()
    return generator.functions
