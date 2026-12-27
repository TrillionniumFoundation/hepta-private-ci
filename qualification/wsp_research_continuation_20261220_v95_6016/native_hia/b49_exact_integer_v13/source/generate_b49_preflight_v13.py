# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Generate closed HIA v9 integer Core; no HIA execution or model IO.

The emitted Core computes finite checks, protected word equality and the exact
original-center B49 squared norm over the196-word body. This generator uses only fixed layout and
radius constants. It imports no compiler, model, evaluator or owner.
"""
from pathlib import Path
import hashlib
import json
import os

MODULE = "wsp_b49_exact_preflight_v13"
SCHEMA = "hepta.hia.program.v9"
MAGIC = int.from_bytes(b"HPB049V1", "little")
CERT_MAGIC = int.from_bytes(b"HPB049C1", "little")
# Q_WORDS is the inherited internal editable-count name, fixed to B49 here.
NETWORK_WORDS, PROTECTED_WORDS, Q_WORDS = 196, 147, 49
INPUT_BYTES, CERT_BYTES, WORK_BYTES = 3592, 640, 8192
PARENT_BASE = 64
CANDIDATE_BASE = PARENT_BASE + NETWORK_WORDS * 8
CENTER_BASE = CANDIDATE_BASE + NETWORK_WORDS * 8
P_BASE, N_BASE, TMP_BASE, S_BASE = 0, 2112, 4224, 4288
DIGITS, BASE, MASK = 264, 65536, 65535
EXP_MASK, FRAC_MASK = 0x7FF0000000000000, (1 << 52) - 1
RADIUS_NUMERATOR = 7473634191514381335401
RADIUS_DENOMINATOR_BITS = 74
THRESHOLD = RADIUS_NUMERATOR << (2148 - RADIUS_DENOMINATOR_BITS)
THRESHOLD_DIGITS = tuple((THRESHOLD >> (16 * i)) & MASK for i in range(DIGITS))
U64_MAX = (1 << 64) - 1
COMMON = (("image", "readbuf"), ("certificate", "mutbuf"), ("work", "mutbuf"))
QSTATE = COMMON + (("q", "usize"), ("mx", "u64"), ("mc", "u64"),
                   ("kx", "u64"), ("kc", "u64"), ("same_sign", "bool"), ("phase", "usize"))
ADDSTATE = QSTATE + (("acc_base", "usize"), ("word_offset", "usize"), ("small_shift", "u64"),
                     ("j", "usize"), ("carry", "u64"))
FINISH = (("certificate", "mutbuf"), ("status", "u64"), ("network_checked", "u64"),
          ("protected_checked", "u64"), ("center_checked", "u64"), ("q_checked", "u64"),
          ("bad_kind", "u64"), ("bad_index", "u64"))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


class Core:
    """Source emitter. Its structural checks are not HIA admission."""
    def __init__(self):
        self.serial = 0
        self.blocks = {}
        self.order = []
        self.current = None

    def value(self, typ):
        self.serial += 1
        return ("v" + str(self.serial), typ)

    def declare(self, name, fields):
        if name in self.blocks or len({k for k, _ in fields}) != len(fields):
            raise ValueError("duplicate block or logical parameter")
        env = {k: self.value(t) for k, t in fields}
        self.blocks[name] = {"id": name, "params": [{"name": v[0], "type": v[1]} for v in env.values()],
                             "ops": [], "term": None, "_env": env}
        self.order.append(name)

    def at(self, name):
        block = self.blocks[name]
        if block["ops"] or block["term"] is not None:
            raise ValueError("block already emitted")
        self.current = block
        return dict(block["_env"])

    def op(self, opcode, args=(), typ=None, **attrs):
        out = [] if typ is None else [self.value(typ)]
        self.current["ops"].append({"op": opcode, "args": [v[0] for v in args],
                                    "out": [{"name": v[0], "type": v[1]} for v in out], "attrs": attrs})
        return out[0] if out else None

    def const(self, value, typ="u64"):
        return self.op("const", typ=typ, value=value)

    def cast(self, value, typ):
        return self.op("int.cast", [value], typ, mode="checked")

    def binary(self, opcode, a, b):
        if a[1] != b[1]:
            raise ValueError("source-emitter operand type mismatch")
        typ = "bool" if opcode.startswith("compare.") else a[1]
        return self.op(opcode, [a, b], typ)

    def add(self, a, b): return self.binary("int.add.checked", a, b)
    def sub(self, a, b): return self.binary("int.sub.checked", a, b)
    def mul(self, a, b): return self.binary("int.mul.checked", a, b)
    def eq(self, a, b): return self.binary("compare.eq", a, b)
    def ne(self, a, b): return self.binary("compare.ne", a, b)
    def lt(self, a, b): return self.binary("compare.lt", a, b)
    def le(self, a, b): return self.binary("compare.le", a, b)
    def ge(self, a, b): return self.binary("compare.ge", a, b)
    def gt(self, a, b): return self.binary("compare.gt", a, b)
    def band(self, a, b): return self.binary("bit.and", a, b)
    def bor(self, a, b): return self.binary("bit.or", a, b)
    def land(self, a, b): return self.binary("bool.and", a, b)
    def lor(self, a, b): return self.binary("bool.or", a, b)
    def shr(self, a, b): return self.binary("int.shr.checked", a, b)
    def shl(self, a, b): return self.binary("int.shl.checked", a, b)

    def choose(self, cond, yes, no):
        if cond[1] != "bool" or yes[1] != no[1]:
            raise ValueError("source-emitter select types")
        return self.op("select", [cond, yes, no], yes[1])

    def load(self, buf, offset):
        return self.op("buffer.load.u64.le", [buf, offset], "u64")

    def store(self, buf, offset, value):
        self.op("buffer.store.u64.le", [buf, offset, value])

    def offset(self, base, index):
        b = base if isinstance(base, tuple) else self.const(base, "usize")
        return self.add(b, self.mul(index, self.const(8, "usize")))

    def edge(self, target, env):
        wanted = self.blocks[target]["_env"]
        if any(k not in env or env[k][1] != v[1] for k, v in wanted.items()):
            raise ValueError("source-emitter edge mismatch: " + target)
        return {"target": target, "args": [env[k][0] for k in wanted]}

    def jump(self, target, env):
        self.current["term"] = {"op": "jump", **self.edge(target, env)}

    def branch(self, cond, yes, yenv, no, nenv):
        self.current["term"] = {"op": "branch", "cond": cond[0],
                                "then": self.edge(yes, yenv), "else": self.edge(no, nenv)}

    def ret(self, value):
        self.current["term"] = {"op": "ret", "values": [value[0]]}

    def finish_env(self, env, status, *, network=0, protected=0, center=0, q=0,
                   kind=0, index=U64_MAX):
        def u(value):
            if isinstance(value, tuple):
                return value if value[1] == "u64" else self.cast(value, "u64")
            return self.const(value)
        return {"certificate": env["certificate"], "status": u(status),
                "network_checked": u(network), "protected_checked": u(protected),
                "center_checked": u(center), "q_checked": u(q),
                "bad_kind": u(kind), "bad_index": u(index)}

    def document(self):
        blocks = []
        for name in self.order:
            b = self.blocks[name]
            if b["term"] is None:
                raise ValueError("unterminated source block")
            blocks.append({k: v for k, v in b.items() if not k.startswith("_")})
        return {"schema": SCHEMA, "module": MODULE, "functions": [
            {"name": MODULE, "params": blocks[0]["params"], "returns": ["u32"],
             "effects": ["read", "write", "trap"], "entry": "entry", "blocks": blocks}]}


def build_core():
    c = Core()
    c.declare("entry", COMMON)
    c.declare("header", COMMON)
    c.declare("clear_work", COMMON + (("i", "usize"),))
    c.declare("clear_work_body", COMMON + (("i", "usize"),))
    c.declare("clear_certificate", COMMON + (("i", "usize"),))
    c.declare("clear_certificate_body", COMMON + (("i", "usize"),))
    scan = COMMON + (("i", "usize"), ("protected", "usize"))
    c.declare("scan_network", scan)
    c.declare("scan_network_body", scan)
    c.declare("scan_network_finite", scan + (("parent", "u64"), ("candidate", "u64")))
    c.declare("scan_network_next", scan)
    c.declare("scan_center", COMMON + (("i", "usize"),))
    c.declare("scan_center_body", COMMON + (("i", "usize"),))
    c.declare("scan_center_next", COMMON + (("i", "usize"),))
    c.declare("q_loop", COMMON + (("q", "usize"),))
    c.declare("decode_q", COMMON + (("q", "usize"),))
    c.declare("product", QSTATE)
    c.declare("add_head", ADDSTATE)
    c.declare("add_body", ADDSTATE)
    c.declare("add_tail", ADDSTATE)
    c.declare("add_tail_body", ADDSTATE)
    c.declare("product_done", ADDSTATE)
    c.declare("product_next", QSTATE)
    c.declare("q_next", QSTATE)
    sub = COMMON + (("i", "usize"), ("borrow", "u64"))
    c.declare("subtract", sub)
    c.declare("subtract_body", sub)
    c.declare("subtract_done", sub)
    c.declare("pack", COMMON + (("i", "usize"),))
    c.declare("pack_body", COMMON + (("i", "usize"),))
    c.declare("compare_radius", COMMON + (("remaining", "usize"),))
    c.declare("compare_radius_body", COMMON + (("remaining", "usize"),))
    c.declare("compare_radius_equal", COMMON + (("remaining", "usize"), ("sd", "u64"), ("td", "u64")))
    c.declare("finish", FINISH)
    c.declare("bad_extent", ())
    c.declare("bad_header", ())

    e = c.at("entry")
    matches = []
    for name, extent in (("image", INPUT_BYTES), ("certificate", CERT_BYTES), ("work", WORK_BYTES)):
        length = c.op("buffer.len", [e[name]], "usize")
        matches.append(c.eq(length, c.const(extent, "usize")))
    c.branch(c.land(c.land(matches[0], matches[1]), matches[2]), "header", e, "bad_extent", {})

    e = c.at("header")
    values = (MAGIC, 1, NETWORK_WORDS, Q_WORDS, 64, 2148, DIGITS, 0)
    good = c.const(True, "bool")
    for offset, value in enumerate(values):
        actual = c.load(e["image"], c.const(offset * 8, "usize"))
        good = c.land(good, c.eq(actual, c.const(value)))
    e["i"] = c.const(0, "usize")
    c.branch(good, "clear_work", e, "bad_header", {})

    e = c.at("clear_work")
    e0 = dict(e, i=c.const(0, "usize"))
    c.branch(c.lt(e["i"], c.const(WORK_BYTES // 8, "usize")),
             "clear_work_body", e, "clear_certificate", e0)
    e = c.at("clear_work_body")
    c.store(e["work"], c.offset(0, e["i"]), c.const(0))
    e["i"] = c.add(e["i"], c.const(1, "usize"))
    c.jump("clear_work", e)

    e = c.at("clear_certificate")
    n = dict(e, i=c.const(0, "usize"), protected=c.const(0, "usize"))
    c.branch(c.lt(e["i"], c.const(CERT_BYTES // 8, "usize")),
             "clear_certificate_body", e, "scan_network", n)
    e = c.at("clear_certificate_body")
    c.store(e["certificate"], c.offset(0, e["i"]), c.const(0))
    e["i"] = c.add(e["i"], c.const(1, "usize"))
    c.jump("clear_certificate", e)

    e = c.at("scan_network")
    n = dict(e, i=c.const(0, "usize"))
    c.branch(c.lt(e["i"], c.const(NETWORK_WORDS, "usize")),
             "scan_network_body", e, "scan_center", n)
    e = c.at("scan_network_body")
    e["parent"] = c.load(e["image"], c.offset(PARENT_BASE, e["i"]))
    e["candidate"] = c.load(e["image"], c.offset(CANDIDATE_BASE, e["i"]))
    good = c.land(c.ne(c.band(e["parent"], c.const(EXP_MASK)), c.const(EXP_MASK)),
                  c.ne(c.band(e["candidate"], c.const(EXP_MASK)), c.const(EXP_MASK)))
    failure = c.finish_env(e, 3, network=e["i"], protected=e["protected"], kind=1, index=e["i"])
    c.branch(good, "scan_network_finite", e, "finish", failure)
    e = c.at("scan_network_finite")
    weight_q = c.land(c.ge(e["i"], c.const(144, "usize")), c.lt(e["i"], c.const(192, "usize")))
    bias_q = c.land(c.ge(e["i"], c.const(195, "usize")), c.lt(e["i"], c.const(196, "usize")))
    editable = c.lor(weight_q, bias_q)
    good = c.lor(editable, c.eq(e["parent"], e["candidate"]))
    pnext = c.add(e["protected"], c.choose(editable, c.const(0, "usize"), c.const(1, "usize")))
    nxt = dict(e, protected=pnext)
    failure = c.finish_env(e, 4, network=e["i"], protected=e["protected"], kind=2, index=e["i"])
    c.branch(good, "scan_network_next", nxt, "finish", failure)
    e = c.at("scan_network_next")
    e["i"] = c.add(e["i"], c.const(1, "usize"))
    c.jump("scan_network", e)

    e = c.at("scan_center")
    n = dict(e, q=c.const(0, "usize"))
    c.branch(c.lt(e["i"], c.const(Q_WORDS, "usize")), "scan_center_body", e, "q_loop", n)
    e = c.at("scan_center_body")
    word = c.load(e["image"], c.offset(CENTER_BASE, e["i"]))
    good = c.ne(c.band(word, c.const(EXP_MASK)), c.const(EXP_MASK))
    failure = c.finish_env(e, 3, network=NETWORK_WORDS, protected=PROTECTED_WORDS,
                           center=e["i"], kind=3, index=e["i"])
    c.branch(good, "scan_center_next", e, "finish", failure)
    e = c.at("scan_center_next")
    e["i"] = c.add(e["i"], c.const(1, "usize"))
    c.jump("scan_center", e)

    e = c.at("q_loop")
    n = dict(e, i=c.const(0, "usize"), borrow=c.const(0))
    c.branch(c.lt(e["q"], c.const(Q_WORDS, "usize")), "decode_q", e, "subtract", n)
    e = c.at("decode_q")
    row = c.binary("int.div.checked", e["q"], c.const(49, "usize"))
    within = c.binary("int.rem.checked", e["q"], c.const(49, "usize"))
    weight_index = c.add(c.const(144, "usize"), c.add(c.mul(row, c.const(48, "usize")), within))
    bias_index = c.add(c.const(195, "usize"), row)
    index = c.choose(c.eq(within, c.const(48, "usize")), bias_index, weight_index)
    wx = c.load(e["image"], c.offset(CANDIDATE_BASE, index))
    wc = c.load(e["image"], c.offset(CENTER_BASE, e["q"]))
    decoded = []
    for w in (wx, wc):
        exponent = c.band(c.shr(w, c.const(52)), c.const(2047))
        fraction = c.band(w, c.const(FRAC_MASK))
        zero = c.eq(exponent, c.const(0))
        mantissa = c.choose(zero, fraction, c.bor(fraction, c.const(1 << 52)))
        safe_exponent = c.choose(zero, c.const(1), exponent)
        shift = c.sub(safe_exponent, c.const(1))
        decoded.append((mantissa, shift))
    e["mx"], e["kx"] = decoded[0]
    e["mc"], e["kc"] = decoded[1]
    e["same_sign"] = c.eq(c.shr(wx, c.const(63)), c.shr(wc, c.const(63)))
    e["phase"] = c.const(0, "usize")
    c.jump("product", e)

    e = c.at("product")
    is_x = c.eq(e["phase"], c.const(0, "usize"))
    is_c = c.eq(e["phase"], c.const(1, "usize"))
    is_cross = c.eq(e["phase"], c.const(2, "usize"))
    left = c.choose(is_c, e["mc"], e["mx"])
    right = c.choose(is_x, e["mx"], e["mc"])
    sx = c.mul(e["kx"], c.const(2))
    sc = c.mul(e["kc"], c.const(2))
    cross_shift = c.add(c.add(e["kx"], e["kc"]), c.const(1))
    shift = c.choose(is_x, sx, c.choose(is_c, sc, cross_shift))
    negative = c.land(is_cross, e["same_sign"])
    e["acc_base"] = c.choose(negative, c.const(N_BASE, "usize"), c.const(P_BASE, "usize"))
    e["word_offset"] = c.cast(c.shr(shift, c.const(4)), "usize")
    e["small_shift"] = c.band(shift, c.const(15))
    a = [c.band(c.shr(left, c.const(16 * i)), c.const(MASK)) for i in range(4)]
    b = [c.band(c.shr(right, c.const(16 * i)), c.const(MASK)) for i in range(4)]
    carry = c.const(0)
    for k in range(8):
        coefficient = c.const(0)
        for i in range(4):
            j = k - i
            if 0 <= j < 4:
                coefficient = c.add(coefficient, c.mul(a[i], b[j]))
        total = c.add(coefficient, carry)
        c.store(e["work"], c.const(TMP_BASE + 8 * k, "usize"), c.band(total, c.const(MASK)))
        carry = c.shr(total, c.const(16))
    e["j"], e["carry"] = c.const(0, "usize"), c.const(0)
    failure = c.finish_env(e, 7, network=NETWORK_WORDS, protected=PROTECTED_WORDS,
                           center=Q_WORDS, q=e["q"], kind=4, index=e["phase"])
    c.branch(c.eq(carry, c.const(0)), "add_head", e, "finish", failure)

    e = c.at("add_head")
    tail = dict(e, j=c.add(e["word_offset"], c.const(8, "usize")))
    c.branch(c.lt(e["j"], c.const(8, "usize")), "add_body", e, "add_tail", tail)
    e = c.at("add_body")
    destination = c.offset(e["acc_base"], c.add(e["word_offset"], e["j"]))
    previous = c.load(e["work"], destination)
    digit = c.load(e["work"], c.offset(TMP_BASE, e["j"]))
    # shl.checked checks only its count. digit < 2^16 and shift < 16 prove
    # no discarded high bit: digit << shift < 2^31, independently of opcode.
    shifted = c.shl(digit, e["small_shift"])
    total = c.add(c.add(previous, shifted), e["carry"])
    c.store(e["work"], destination, c.band(total, c.const(MASK)))
    e["carry"] = c.shr(total, c.const(16))
    e["j"] = c.add(e["j"], c.const(1, "usize"))
    c.jump("add_head", e)

    e = c.at("add_tail")
    more = c.land(c.lt(e["j"], c.const(DIGITS, "usize")), c.ne(e["carry"], c.const(0)))
    c.branch(more, "add_tail_body", e, "product_done", e)
    e = c.at("add_tail_body")
    destination = c.offset(e["acc_base"], e["j"])
    total = c.add(c.load(e["work"], destination), e["carry"])
    c.store(e["work"], destination, c.band(total, c.const(MASK)))
    e["carry"] = c.shr(total, c.const(16))
    e["j"] = c.add(e["j"], c.const(1, "usize"))
    c.jump("add_tail", e)

    e = c.at("product_done")
    failure = c.finish_env(e, 7, network=NETWORK_WORDS, protected=PROTECTED_WORDS,
                           center=Q_WORDS, q=e["q"], kind=5, index=e["phase"])
    c.branch(c.eq(e["carry"], c.const(0)), "product_next", e, "finish", failure)
    e = c.at("product_next")
    n = dict(e, phase=c.add(e["phase"], c.const(1, "usize")))
    c.branch(c.lt(e["phase"], c.const(2, "usize")), "product", n, "q_next", e)
    e = c.at("q_next")
    e["q"] = c.add(e["q"], c.const(1, "usize"))
    c.jump("q_loop", e)

    e = c.at("subtract")
    c.branch(c.lt(e["i"], c.const(DIGITS, "usize")), "subtract_body", e, "subtract_done", e)
    e = c.at("subtract_body")
    p = c.load(e["work"], c.offset(P_BASE, e["i"]))
    n = c.load(e["work"], c.offset(N_BASE, e["i"]))
    minus = c.add(n, e["borrow"])
    # p + BASE >= minus, since n < BASE and borrow <= 1.
    raw = c.sub(c.add(p, c.const(BASE)), minus)
    c.store(e["work"], c.offset(S_BASE, e["i"]), c.band(raw, c.const(MASK)))
    e["borrow"] = c.choose(c.lt(p, minus), c.const(1), c.const(0))
    e["i"] = c.add(e["i"], c.const(1, "usize"))
    c.jump("subtract", e)
    e = c.at("subtract_done")
    n = dict(e, i=c.const(0, "usize"))
    failure = c.finish_env(e, 7, network=NETWORK_WORDS, protected=PROTECTED_WORDS,
                           center=Q_WORDS, q=Q_WORDS, kind=6)
    c.branch(c.eq(e["borrow"], c.const(0)), "pack", n, "finish", failure)

    e = c.at("pack")
    n = dict(e, remaining=c.const(DIGITS, "usize"))
    c.branch(c.lt(e["i"], c.const(DIGITS // 4, "usize")), "pack_body", e, "compare_radius", n)
    e = c.at("pack_body")
    first = c.mul(e["i"], c.const(4, "usize"))
    word = c.const(0)
    for j in range(4):
        digit = c.load(e["work"], c.offset(S_BASE, c.add(first, c.const(j, "usize"))))
        # Normalized digit < 2^16; shifts 0/16/32/48 each fit u64 exactly.
        word = c.bor(word, c.shl(digit, c.const(16 * j)))
    c.store(e["certificate"], c.offset(112, e["i"]), word)
    e["i"] = c.add(e["i"], c.const(1, "usize"))
    c.jump("pack", e)

    e = c.at("compare_radius")
    success = c.finish_env(e, 0, network=NETWORK_WORDS, protected=PROTECTED_WORDS,
                           center=Q_WORDS, q=Q_WORDS)
    c.branch(c.gt(e["remaining"], c.const(0, "usize")), "compare_radius_body", e, "finish", success)
    e = c.at("compare_radius_body")
    i = c.sub(e["remaining"], c.const(1, "usize"))
    e["sd"] = c.load(e["work"], c.offset(S_BASE, i))
    td = c.const(0)
    for position, digit in enumerate(THRESHOLD_DIGITS):
        if digit:
            td = c.choose(c.eq(i, c.const(position, "usize")), c.const(digit), td)
    e["td"] = td
    success = c.finish_env(e, 0, network=NETWORK_WORDS, protected=PROTECTED_WORDS,
                           center=Q_WORDS, q=Q_WORDS)
    c.branch(c.lt(e["sd"], td), "finish", success, "compare_radius_equal", e)
    e = c.at("compare_radius_equal")
    failure = c.finish_env(e, 6, network=NETWORK_WORDS, protected=PROTECTED_WORDS,
                           center=Q_WORDS, q=Q_WORDS, kind=7,
                           index=c.sub(e["remaining"], c.const(1, "usize")))
    e["remaining"] = c.sub(e["remaining"], c.const(1, "usize"))
    c.branch(c.eq(e["sd"], e["td"]), "compare_radius", e, "finish", failure)

    e = c.at("finish")
    fields = (c.const(CERT_MAGIC), c.const(1), e["status"], e["network_checked"],
              e["protected_checked"], e["center_checked"], e["q_checked"],
              c.const(66), c.const(2148), c.const(4224), e["bad_kind"], e["bad_index"],
              c.const(0), c.const(0))
    for i, value in enumerate(fields):
        c.store(e["certificate"], c.const(8 * i, "usize"), value)
    c.ret(c.cast(e["status"], "u32"))
    for name, status in (("bad_extent", 1), ("bad_header", 2)):
        c.at(name)
        c.ret(c.const(status, "u32"))
    return c.document()


def assembly(document):
    """Lossless primitive assembly rendering; no selected parser is invoked."""
    lines = ["hia-asm.v1 " + document["schema"] + " " + document["module"]]
    for fn in document["functions"]:
        params = ",".join(p["name"] + ":" + p["type"] for p in fn["params"])
        lines.append("fn " + fn["name"] + "(" + params + ") -> (" + ",".join(fn["returns"])
                     + ") effects(" + ",".join(fn["effects"]) + ") entry(" + fn["entry"] + ")")
        for block in fn["blocks"]:
            params = ",".join(p["name"] + ":" + p["type"] for p in block["params"])
            lines.append("block " + block["id"] + "(" + params + ")")
            for ins in block["ops"]:
                outputs = ",".join(p["name"] + ":" + p["type"] for p in ins["out"]) or "_"
                line = "  " + outputs + " = " + ins["op"] + "(" + ",".join(ins["args"]) + ")"
                if ins["attrs"]:
                    line += " " + canonical(ins["attrs"]).decode()
                lines.append(line)
            t = block["term"]
            def edge(e): return e["target"] + "(" + ",".join(e["args"]) + ")"
            if t["op"] == "jump":
                lines.append("  jump " + edge(t))
            elif t["op"] == "branch":
                lines.append("  branch " + t["cond"] + " " + edge(t["then"]) + " " + edge(t["else"]))
            elif t["op"] == "ret":
                lines.append("  ret(" + ",".join(t["values"]) + ")")
            else:
                raise ValueError("unexpected emitter terminator")
        lines.append("end")
    return ("\n".join(lines) + "\n").encode()


def create(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    root = Path(__file__).resolve().parent / "generated_v1"
    root.mkdir(mode=0o700, exist_ok=False)
    core = build_core()
    # Bounded source-construction checks, not verifier/VM/native tests.
    fn = core["functions"][0]
    total_ops = sum(len(b["ops"]) for b in fn["blocks"])
    output_values = sum(len(op["out"]) for b in fn["blocks"] for op in b["ops"])
    parameters = sum(len(b["params"]) for b in fn["blocks"])
    words = lambda value: 2 if value["type"] in {"readbuf", "mutbuf"} else 1
    definitions = [v for b in fn["blocks"] for v in b["params"] + [o for i in b["ops"] for o in i["out"]]]
    value_words = sum(words(v) for v in definitions)
    edge_words = max(sum(words(p) for p in b["params"]) for b in fn["blocks"])
    reference_frame = (8 + 8 * (value_words + edge_words + 1 + 1 + 4) + 15) & -16
    if len(core["functions"]) != 1 or len(fn["blocks"]) > 64 or total_ops > 2000:
        raise ValueError("unexpected generated source scope")
    if reference_frame > 65536 or THRESHOLD.bit_length() > 4224:
        raise ValueError("static frame or original threshold width exceeded")
    files = [create(root / "b49_exact_preflight_v13.core.json", canonical(core)),
             create(root / "b49_exact_preflight_v13.hepta", assembly(core))]
    record = {"schema": "hepta.wsp.hia-b49-source-construction.v13",
              "source_only": True, "selected_parser_calls": 0, "vm_calls": 0,
              "native_calls": 0, "model_calls": 0, "input_data_reads": 0,
              "functions": 1, "blocks": len(fn["blocks"]), "static_ops": total_ops,
              "all_SSA_values": output_values + parameters,
              "reference_no_machine_plan_frame_bytes": reference_frame,
              "reference_lowering_frame_not_actual_native_emission": True,
              "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "threshold_bits": THRESHOLD.bit_length(), "files": files}
    create(root / "SOURCE_CONSTRUCTION.json", canonical(record) + b"\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()




