"""Same bucket gate with one domain trap and explicit post-guard bit bounds."""
from .native_q15 import MAX_K, MAX_N, MAX_T, SCALE, WORD_MAX
from .native_q15_bucket import FUNCTION, PARAMETERS, bucket_bits, prepare

FACTOR = 3 * SCALE * SCALE // 2


def reference(words):
    if (len(words) != 5 or any(type(x) is not int for x in words)
            or any(not 0 <= x <= WORD_MAX for x in words)):
        raise ValueError("five canonical u64 ABI words required")
    t, comparisons, n, total, delta = words
    if (not 1 <= t <= MAX_T or not 1 <= comparisons <= MAX_K
            or not 1 <= n <= MAX_N or total > 2 * n * SCALE or delta > 2 * SCALE):
        return {"status": "trapped"}
    k = bucket_bits(20 * t * (t + 1) * comparisons)
    gap = max(0, total - n * delta)
    return {"status": "returned", "values": [int(gap * gap >= k * n * FACTOR)]}


def core_program():
    params = [{"name": name, "type": "u64"} for name in PARAMETERS]
    ops = []

    def op(code, args, name, typ="u64", attrs=None):
        ops.append({"op": code, "args": args, "out": [{"name": name, "type": typ}],
                    "attrs": {} if attrs is None else attrs})

    constants = (("zero", 0), ("one", 1), ("twenty", 20), ("t_max", MAX_T),
                 ("k_max", MAX_K), ("n_max", MAX_N), ("twice_scale", 2 * SCALE),
                 ("factor", FACTOR), ("q8", 256), ("q16", 65536), ("q32", 4294967296),
                 ("k8", 8), ("k16", 16), ("k32", 32), ("k43", 43),
                 ("mask_K", 127), ("mask_A", 2147483647), ("mask_d", 131071))
    for name, value in constants:
        op("const", [], name, attrs={"value": value})
    # This pre-guard multiply is total modulo 2^64. Invalid n still fails n_max.
    op("int.mul.wrap", ["n", "twice_scale"], "total_max")
    checks = (("t", "one"), ("t_max", "t"), ("comparisons", "one"),
              ("k_max", "comparisons"), ("n", "one"), ("n_max", "n"),
              ("twice_scale", "delta_plus"), ("total_max", "sum_plus"))
    for index, operands in enumerate(checks):
        op("compare.ge", list(operands), "valid_" + str(index), "bool")
    combined = "valid_0"
    for index in range(1, len(checks)):
        name = "all_" + str(index)
        op("bool.and", [combined, "valid_" + str(index)], name, "bool")
        combined = name
    op("select", [combined, "one", "zero"], "valid_word")
    op("int.sub.checked", ["valid_word", "one"], "domain_guard")
    # Every mask is identity in the original domain. Guards inspect raw ABI words.
    for name, mask in (("t", "t_max"), ("comparisons", "mask_K"), ("n", "n_max"),
                       ("sum_plus", "mask_A"), ("delta_plus", "mask_d")):
        op("bit.and", [name, mask], name + "_bounded")
    op("int.add.wrap", ["t_bounded", "one"], "next_t")
    op("int.mul.wrap", ["t_bounded", "next_t"], "round_product")
    op("int.mul.wrap", ["round_product", "comparisons_bounded"], "allocation_product")
    op("int.mul.wrap", ["allocation_product", "twenty"], "q")
    op("compare.ge", ["q32", "q"], "in32", "bool")
    op("select", ["in32", "k32", "k43"], "bucket32")
    op("compare.ge", ["q16", "q"], "in16", "bool")
    op("select", ["in16", "k16", "bucket32"], "bucket16")
    op("compare.ge", ["q8", "q"], "in8", "bool")
    op("select", ["in8", "k8", "bucket16"], "k")
    op("int.mul.wrap", ["n_bounded", "delta_plus_bounded"], "threshold_total")
    op("compare.gt", ["sum_plus_bounded", "threshold_total"], "positive", "bool")
    op("select", ["positive", "sum_plus_bounded", "threshold_total"], "larger")
    op("int.sub.wrap", ["larger", "threshold_total"], "gap")
    op("int.mul.wrap", ["gap", "gap"], "gap_squared")
    op("int.mul.wrap", ["k", "n_bounded"], "kn")
    op("int.mul.wrap", ["kn", "factor"], "rhs")
    op("compare.ge", ["gap_squared", "rhs"], "accepts", "bool")
    op("select", ["accepts", "one", "zero"], "answer")
    assert len(ops) == 60
    return {"schema": "hepta.hia.program.v8", "module": "rsi_acceptance_q15_bucket_guard_v1",
            "functions": [{"name": FUNCTION, "params": params, "returns": ["u64"],
                           "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params, "ops": ops,
                                       "term": {"op": "ret", "values": ["answer"]}}]}]}
