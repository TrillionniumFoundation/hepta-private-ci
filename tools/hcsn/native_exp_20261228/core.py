"""Generate a bounded HIA integer exponential enclosure, without host exp."""
Q = 1 << 30
INPUT_Q = 1 << 24
MAX_WORD = 16 * INPUT_Q
SYMBOL = "hcsn_exp_neg_q24_bounds_q30"


def oracle(word):
    """Arbitrary-precision integer specification; returns two inclusive bounds."""
    if type(word) is not int or not 0 <= word <= MAX_WORD:
        raise ValueError("integer input must represent x in [0,16]")
    def polynomial(degree):
        lo = hi = Q
        for k in range(degree, 0, -1):
            denominator = k * Q
            lo, hi = (Q - (word * hi + denominator - 1) // denominator,
                      Q - (word * lo) // denominator)
        return lo, hi
    lower, upper = polynomial(7)[0], polynomial(8)[1]
    for _ in range(6):
        lower, upper = lower * lower // Q, (upper * upper + Q - 1) // Q
    return lower, upper


def document():
    """One scalar u64 ABI; high32 is lower, low32 is upper. Invalid words trap."""
    ops, constants = [], {}
    def operation(opcode, args, name, value=None):
        attrs = {} if value is None else {"value": value}
        ops.append(dict(op=opcode, args=args,
                        out=[dict(name=name, type="u64")], attrs=attrs))
        return name
    def constant(value):
        if value not in constants:
            constants[value] = operation("const", [], "constant_" + str(value), value)
        return constants[value]
    scale = constant(Q)
    operation("int.sub.checked", [constant(MAX_WORD), "word"], "domain_guard")
    def polynomial(degree):
        lo = hi = scale
        for k in range(degree, 0, -1):
            prefix = "p%d_k%d_" % (degree, k)
            denom = constant(k * Q)
            high_product = operation("int.mul.checked", ["word", hi], prefix + "high_product")
            low_product = operation("int.mul.checked", ["word", lo], prefix + "low_product")
            ceiling = operation("int.add.checked", [high_product, constant(k * Q - 1)], prefix + "ceiling")
            upper_ratio = operation("int.div.checked", [ceiling, denom], prefix + "upper_ratio")
            lower_ratio = operation("int.div.checked", [low_product, denom], prefix + "lower_ratio")
            lo = operation("int.sub.checked", [scale, upper_ratio], prefix + "lo")
            hi = operation("int.sub.checked", [scale, lower_ratio], prefix + "hi")
        return lo, hi
    lower, upper = polynomial(7)[0], polynomial(8)[1]
    for k in range(6):
        prefix = "square%d_" % k
        low_square = operation("int.mul.checked", [lower, lower], prefix + "low_square")
        high_square = operation("int.mul.checked", [upper, upper], prefix + "high_square")
        high_ceiling = operation("int.add.checked", [high_square, constant(Q - 1)], prefix + "high_ceiling")
        lower = operation("int.div.checked", [low_square, scale], prefix + "lo")
        upper = operation("int.div.checked", [high_ceiling, scale], prefix + "hi")
    packed_lower = operation("int.shl.checked", [lower, constant(32)], "packed_lower")
    packed = operation("bit.or", [packed_lower, upper], "packed")
    params = [dict(name="word", type="u64")]
    function = dict(name=SYMBOL, params=params, returns=["u64"], effects=["trap"],
                    entry="entry", blocks=[dict(id="entry", params=params, ops=ops,
                    term=dict(op="ret", values=[packed]))])
    return dict(schema="hepta.hia.program.v8", module="hcsn_bounded_exp_q30",
                functions=[function])
