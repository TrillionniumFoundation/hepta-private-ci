"""SOURCE ONLY: explicit ordered binary64 actor text; no compiler/native import."""
from hia_builder import Builder

SCHEMA = "hepta.hia.program.fp64_words_research.v1"
EXPORT = "hia_ordered_f64_actor96_v1"
INPUT_BYTES, PARAMETER_BYTES, OUTPUT_BYTES = 768, 2328, 32
FOREIGN_EXTENT = 4096
SIGN, EXPONENT, ABSOLUTE = 1 << 63, 0x7ff0000000000000, (1 << 63) - 1


def generate():
    """Return assembly only when explicitly called; this candidate was not called."""
    b = Builder()
    b.lines[0] = "hia-asm.v1 " + SCHEMA + " ordered_f64_actor96_v1"
    common = [("x", "readbuf"), ("parameters", "readbuf"),
              ("out", "mutbuf"), ("mask", "u64")]

    def values(c, spec):
        return [c[name] for name, _ in spec]

    def finite(word):
        return b.cmp("ne", b.binary("bit.and", word, b.const(EXPONENT, "u64")),
                     b.const(EXPONENT, "u64"))

    def load_x(c):
        return b.load(c["x"], b.mul(c["i"], b.const(8)))

    def load_weight(c, column):
        offset = b.add(b.mul(c["i"], b.const(24)), b.const(8 * column))
        return b.load(c["parameters"], offset)

    def load_bias(c, column):
        return b.load(c["parameters"], b.const(2304 + 8 * column))

    c = b.fn(EXPORT, common, ["read", "write", "trap"])
    shape = b.all(*[b.cmp("eq", b.op("buffer.len", [c[name]], "usize"),
                                b.const(size))
                    for name, size in (("x", INPUT_BYTES),
                                       ("parameters", PARAMETER_BYTES),
                                       ("out", OUTPUT_BYTES))])
    c = b.guard(shape, 1, c)
    c = b.guard(b.all(b.cmp("gt", c["mask"], b.const(0, "u64")),
                      b.cmp("le", c["mask"], b.const(7, "u64"))), 2, c)

    # First pass uses only integer operations on raw words. No sNaN is evaluated.
    scan = common + [("i", "usize")]
    b.jump("scan", values(c, common) + [b.const(0)])
    c = b.block("scan", scan)
    b.branch(b.cmp("lt", c["i"], b.const(96)), "scan_one", values(c, scan),
             "scan_bias", values(c, common))
    c = b.block("scan_one", scan)
    c = b.guard(b.all(finite(load_x(c)),
                      *[finite(load_weight(c, j)) for j in range(3)]), 3, c)
    b.jump("scan", values(c, common) + [b.add(c["i"], b.const(1))])
    c = b.block("scan_bias", common)
    c = b.guard(b.all(*[finite(load_bias(c, j)) for j in range(3)]), 3, c)

    # All three reductions start at positive zero. Multiplication and addition
    # round separately, in feature order 0..95; biases are added only afterward.
    accumulators = [("s" + str(j), "u64") for j in range(3)]
    dot = common + [("i", "usize")] + accumulators
    done = common + accumulators
    b.jump("dot", values(c, common) + [b.const(0)] +
           [b.const(0, "u64") for _ in range(3)])
    c = b.block("dot", dot)
    b.branch(b.cmp("lt", c["i"], b.const(96)), "dot_one", values(c, dot),
             "add_bias", values(c, done))
    c = b.block("dot_one", dot)
    c["feature"] = load_x(c)
    for j in range(3):
        c["product"] = b.op("f64.bits.mul.rne",
                            [c["feature"], load_weight(c, j)], "u64")
        c = b.guard(finite(c["product"]), 4, c)
        name = "s" + str(j)
        c[name] = b.op("f64.bits.add.rne", [c[name], c["product"]], "u64")
        c = b.guard(finite(c[name]), 4, c)
        del c["product"]
    b.jump("dot", values(c, common) + [b.add(c["i"], b.const(1))] +
           values(c, accumulators))
    c = b.block("add_bias", done)
    for j in range(3):
        name = "s" + str(j)
        c[name] = b.op("f64.bits.add.rne", [c[name], load_bias(c, j)], "u64")
        c = b.guard(finite(c[name]), 4, c)

    # Diagnostic raw-logit argmax only. It does not reproduce old F64 softmax.
    have, best, action = b.const(False, "bool"), b.const(0, "u64"), b.const(0, "u64")
    for j in range(3):
        word = c["s" + str(j)]
        zero = b.cmp("eq", b.binary("bit.and", word, b.const(ABSOLUTE, "u64")),
                     b.const(0, "u64"))
        normalized = b.op("select", [zero, b.const(0, "u64"), word], "u64")
        positive = b.cmp("eq", b.binary("bit.and", normalized, b.const(SIGN, "u64")),
                         b.const(0, "u64"))
        key = b.op("select", [positive,
                    b.binary("bit.xor", normalized, b.const(SIGN, "u64")),
                    b.op("bit.not", [normalized], "u64")], "u64")
        legal = b.cmp("ne", b.binary("bit.and", c["mask"], b.const(1 << j, "u64")),
                      b.const(0, "u64"))
        replace = b.all(legal, b.any(b.op("bool.not", [have], "bool"),
                                     b.cmp("gt", key, best)))
        best = b.op("select", [replace, key, best], "u64")
        action = b.op("select", [replace, b.const(j, "u64"), action], "u64")
        have = b.any(have, legal)

    # Every ordinary Core rejection precedes every store. The caller still owns
    # valid, live allocations; hardware faults and external termination are not
    # converted into successful or transactional returns.
    for j in range(3):
        b.op("buffer.store.u64.le", [c["out"], b.const(8 * j), c["s" + str(j)]])
    b.op("buffer.store.u64.le", [c["out"], b.const(24), action])
    b.ret(b.const(0, "u32"))
    b.end()
    return "\n".join(b.lines) + "\n"
