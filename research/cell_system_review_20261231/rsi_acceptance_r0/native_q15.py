"""Finite Q15 numerical gate; no observation authentication or adoption authority."""
from fractions import Fraction

SCALE = 1 << 15
WORD_MAX = (1 << 64) - 1
MAX_T, MAX_K, MAX_N, MAX_BITS = 65535, 64, 32767, 43
FUNCTION = "rsi_acceptance_q15"
PARAMETERS = ("t", "comparisons", "n", "sum_plus", "delta_plus", "k")


def prepare(gate, intervals):
    """Validate the complete frozen sample, then round only against acceptance."""
    gate.validate()
    if gate.alpha != Fraction(1, 20) or gate.sample_size > MAX_N:
        raise ValueError("Q15 requires alpha=1/20 and n<=32767")
    if len(intervals) != gate.sample_size:
        raise ValueError("the frozen evaluation sample is incomplete")
    seen, total = set(), gate.sample_size * SCALE
    for row in intervals:
        row.validate()
        if row.unit_id in seen:
            raise ValueError("duplicate evaluation unit")
        seen.add(row.unit_id)
        scaled = SCALE * row.lower
        total += scaled.numerator // scaled.denominator
    scaled = SCALE * gate.minimum_gain
    delta_plus = -((-scaled.numerator) // scaled.denominator) + SCALE
    q = 20 * gate.round_index * (gate.round_index + 1) * gate.comparisons
    return (gate.round_index, gate.comparisons, gate.sample_size,
            total, delta_plus, (q - 1).bit_length())


def reference(words):
    """Pure integer oracle. Bounded-domain violations trap; non-u64 inputs reject."""
    if (len(words) != 6 or any(type(x) is not int for x in words)
            or any(not 0 <= x <= WORD_MAX for x in words)):
        raise ValueError("six canonical u64 ABI words required")
    t, comparisons, n, total, delta, k = words
    if (not 1 <= t <= MAX_T or not 1 <= comparisons <= MAX_K
            or not 1 <= n <= MAX_N or not 1 <= k <= MAX_BITS
            or total > 2 * n * SCALE or delta > 2 * SCALE):
        return {"status": "trapped"}
    q, power = 20 * t * (t + 1) * comparisons, 1 << k
    if not power // 2 + 1 <= q <= power:
        return {"status": "trapped"}
    gap = max(0, total - n * delta)
    accepts = 2 * gap * gap >= 3 * k * n * SCALE * SCALE
    return {"status": "returned", "values": [int(accepts)]}


def core_program():
    """Single block; all wrapping arithmetic is bounded by preceding trap guards."""
    params = [{"name": name, "type": "u64"} for name in PARAMETERS]
    ops = []

    def op(code, args, name, typ="u64", attrs=None):
        ops.append({"op": code, "args": args, "out": [{"name": name, "type": typ}],
                    "attrs": {} if attrs is None else attrs})

    constants = (("zero", 0), ("one", 1), ("two", 2), ("three", 3), ("twenty", 20),
                 ("t_max", MAX_T), ("k_max", MAX_K), ("n_max", MAX_N),
                 ("bits_max", MAX_BITS), ("twice_scale", 2 * SCALE),
                 ("scale_squared", SCALE * SCALE))
    for name, value in constants:
        op("const", [], name, attrs={"value": value})
    for name, limit in (("t", "t_max"), ("comparisons", "k_max"),
                        ("n", "n_max"), ("k", "bits_max")):
        op("int.sub.checked", [name, "one"], "check_" + name + "_min")
        op("int.sub.checked", [limit, name], "check_" + name + "_max")
    op("int.sub.checked", ["twice_scale", "delta_plus"], "check_delta")
    op("int.mul.wrap", ["n", "twice_scale"], "total_max")
    op("int.sub.checked", ["total_max", "sum_plus"], "check_total")
    op("int.add.wrap", ["t", "one"], "next_t")
    op("int.mul.wrap", ["t", "next_t"], "round_product")
    op("int.mul.wrap", ["round_product", "comparisons"], "allocation_product")
    op("int.mul.wrap", ["allocation_product", "twenty"], "q")
    # k is untrusted, range-guarded before shifting, then checked to be exact.
    op("int.shl.checked", ["one", "k"], "power")
    op("int.shr.checked", ["power", "one"], "half")
    op("int.add.wrap", ["half", "one"], "q_min")
    op("int.sub.checked", ["q", "q_min"], "check_k_lower")
    op("int.sub.checked", ["power", "q"], "check_k_upper")
    op("int.mul.wrap", ["n", "delta_plus"], "threshold_total")
    op("compare.gt", ["sum_plus", "threshold_total"], "positive", "bool")
    op("select", ["positive", "sum_plus", "threshold_total"], "larger")
    op("int.sub.checked", ["larger", "threshold_total"], "gap")
    op("int.mul.wrap", ["gap", "gap"], "gap_squared")
    op("int.mul.wrap", ["two", "gap_squared"], "lhs")
    op("int.mul.wrap", ["k", "n"], "kn")
    op("int.mul.wrap", ["kn", "scale_squared"], "scaled_kn")
    op("int.mul.wrap", ["three", "scaled_kn"], "rhs")
    op("compare.ge", ["lhs", "rhs"], "accepts", "bool")
    op("select", ["accepts", "one", "zero"], "answer")
    assert len(ops) == 42
    return {"schema": "hepta.hia.program.v8", "module": "rsi_acceptance_q15_v1",
            "functions": [{"name": FUNCTION, "params": params, "returns": ["u64"],
                           "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params, "ops": ops,
                                       "term": {"op": "ret", "values": ["answer"]}}]}]}
