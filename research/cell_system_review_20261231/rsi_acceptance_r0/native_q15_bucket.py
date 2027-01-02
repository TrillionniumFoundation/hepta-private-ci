"""Conservative five-u64 gate using only existing scalar lowering operators."""
from .native_q15 import MAX_BITS, MAX_K, MAX_N, MAX_T, SCALE, WORD_MAX
from .native_q15 import prepare as exact_prepare

FUNCTION = "rsi_acceptance_q15_bucket"
PARAMETERS = ("t", "comparisons", "n", "sum_plus", "delta_plus")


def prepare(gate, intervals):
    return exact_prepare(gate, intervals)[:-1]


def bucket_bits(q):
    return 8 if q <= 256 else 16 if q <= 65536 else 32 if q <= 4294967296 else 43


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
    return {"status": "returned", "values": [int(2 * gap * gap >= 3 * k * n * SCALE * SCALE)]}


def core_program():
    params = [{"name": name, "type": "u64"} for name in PARAMETERS]
    ops = []

    def op(code, args, name, typ="u64", attrs=None):
        ops.append({"op": code, "args": args, "out": [{"name": name, "type": typ}],
                    "attrs": {} if attrs is None else attrs})

    constants = (("zero", 0), ("one", 1), ("two", 2), ("three", 3), ("twenty", 20),
                 ("t_max", MAX_T), ("k_max", MAX_K), ("n_max", MAX_N),
                 ("twice_scale", 2 * SCALE), ("scale_squared", SCALE * SCALE),
                 ("q8", 256), ("q16", 65536), ("q32", 4294967296),
                 ("k8", 8), ("k16", 16), ("k32", 32), ("k43", 43))
    for name, value in constants:
        op("const", [], name, attrs={"value": value})
    for name, limit in (("t", "t_max"), ("comparisons", "k_max"), ("n", "n_max")):
        op("int.sub.checked", [name, "one"], "check_" + name + "_min")
        op("int.sub.checked", [limit, name], "check_" + name + "_max")
    op("int.sub.checked", ["twice_scale", "delta_plus"], "check_delta")
    op("int.mul.wrap", ["n", "twice_scale"], "total_max")
    op("int.sub.checked", ["total_max", "sum_plus"], "check_total")
    op("int.add.wrap", ["t", "one"], "next_t")
    op("int.mul.wrap", ["t", "next_t"], "round_product")
    op("int.mul.wrap", ["round_product", "comparisons"], "allocation_product")
    op("int.mul.wrap", ["allocation_product", "twenty"], "q")
    op("compare.ge", ["q32", "q"], "in32", "bool")
    op("select", ["in32", "k32", "k43"], "bucket32")
    op("compare.ge", ["q16", "q"], "in16", "bool")
    op("select", ["in16", "k16", "bucket32"], "bucket16")
    op("compare.ge", ["q8", "q"], "in8", "bool")
    op("select", ["in8", "k8", "bucket16"], "k")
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
    assert len(ops) == 47
    return {"schema": "hepta.hia.program.v8", "module": "rsi_acceptance_q15_bucket_v1",
            "functions": [{"name": FUNCTION, "params": params, "returns": ["u64"],
                           "effects": ["trap"], "entry": "entry",
                           "blocks": [{"id": "entry", "params": params, "ops": ops,
                                       "term": {"op": "ret", "values": ["answer"]}}]}]}
