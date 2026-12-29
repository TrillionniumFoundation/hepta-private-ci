"""Exact saved-word bridge; invoked only by the separately authorized runner.

No NumPy, model, codec, HIA client, float arithmetic, or target-source access.
The small Core interpreter is a local reference, not an HIA proof receipt.
"""
from fractions import Fraction as F

SCALE = 1 << 13
MOD = 1 << 64
MASK = MOD - 1
DELTA = F(1, 1 << 14)
UNIFORM_BOUND = 68 * DELTA + 16 * DELTA * DELTA
EXPORT = "text_q13"


def exact_word(h):
    if type(h) is not str or len(h) != 16 or h != h.lower():
        raise ValueError("one canonical little-endian binary64 word required")
    raw = bytes.fromhex(h)
    if raw.hex() != h:
        raise ValueError("binary64 hex is not canonical")
    u = int.from_bytes(raw, "little")
    e, m = (u >> 52) & 2047, u & ((1 << 52) - 1)
    if e == 2047:
        raise ValueError("nonfinite saved binary64 word")
    if e:
        m += 1 << 52
        p = e - 1023 - 52
    else:
        p = -1074
    n = -m if u >> 63 else m
    return F(n << p, 1) if p >= 0 else F(n, 1 << -p)


def rne_q13(x):
    """Nearest/ties-even, also for negative rationals; no float conversion."""
    if type(x) is not F:
        raise TypeError("exact Fraction required")
    t = x * SCALE
    lo, rem = divmod(t.numerator, t.denominator)
    up = 2 * rem > t.denominator or (2 * rem == t.denominator and lo % 2 == 1)
    integer = lo + int(up)
    return {"input": x, "scaled": t, "floor": lo,
            "remainder_numerator": rem, "remainder_denominator": t.denominator,
            "halfway": 2 * rem == t.denominator,
            "integer": integer, "value": F(integer, SCALE),
            "error": F(integer, SCALE) - x}


def signed64(u):
    if type(u) is not int or not 0 <= u < MOD:
        raise ValueError("canonical unsigned u64 required")
    return u if u < 1 << 63 else u - MOD


def packed_reference(arguments):
    """Independent direct integer formula after decoding six ABI words."""
    if len(arguments) != 6 or any(type(x) is not int or not 0 <= x < MOD for x in arguments):
        raise ValueError("six canonical u64 words required")
    words, signs, meta = arguments[:4], arguments[4], arguments[5]
    lanes = [((words[j // 4] >> (16 * (j % 4))) & 65535) - 32768 for j in range(16)]
    sign_vector = [-1 if (signs >> j) & 1 else 1 for j in range(16)]
    a = meta & 65535
    raw_base = (meta >> 16) & 1048575
    base = raw_base if raw_base < 524288 else raw_base - 1048576
    terms = [sign_vector[j] * lanes[j] for j in range(16)]
    total = sum(terms)
    integer = a * total + base * SCALE
    return {"feature_integers": lanes, "sign_vector": sign_vector,
            "alpha_integer": a, "base_raw20": raw_base, "base_signed": base,
            "signed_feature_terms": terms, "signed_feature_sum": total,
            "exact_q26_integer": integer, "returned_u64": integer % MOD,
            "returned_signed_i64": signed64(integer % MOD)}


def core_reference(core, arguments, progress):
    """Execute exactly the frozen two-function scalar JSON in Python integers.

    Every executed opcode output, every call's input and return are retained.
    This reference does not load native code and is not the official Core VM.
    """
    fs = {f["name"]: f for f in core["functions"]}
    trace, calls = [], []
    progress["core_opcode_returns"] = trace
    progress["core_calls"] = calls

    def run(name, argv, depth):
        if depth > 1 or name not in fs:
            raise ValueError("fixed acyclic two-function scope")
        f = fs[name]
        if len(argv) != len(f["params"]):
            raise ValueError("Core argument count")
        env = dict(zip((p["name"] for p in f["params"]), argv))
        call = {"function": name, "arguments": list(argv), "return": None}
        calls.append(call)
        block = f["blocks"][0]
        for i, op in enumerate(block["ops"]):
            a = [env[n] for n in op["args"]]
            k = op["op"]
            if k == "const":
                y = op["attrs"]["value"]
            elif k == "bit.and":
                y = a[0] & a[1]
            elif k == "bit.xor":
                y = a[0] ^ a[1]
            elif k == "int.add.wrap":
                y = (a[0] + a[1]) & MASK
            elif k == "int.sub.wrap":
                y = (a[0] - a[1]) & MASK
            elif k == "int.mul.wrap":
                y = (a[0] * a[1]) & MASK
            elif k == "int.shr.checked":
                if not 0 <= a[1] < 64:
                    raise ValueError("checked shift trap")
                y = a[0] >> a[1]
            elif k == "compare.ne":
                y = a[0] != a[1]
            elif k == "select":
                if type(a[0]) is not bool:
                    raise TypeError("Core select condition")
                y = a[1] if a[0] else a[2]
            elif k == "call":
                y = run(op["attrs"]["function"], a, depth + 1)
            else:
                raise ValueError("opcode outside frozen Q13 subset")
            out = op["out"][0]
            if out["type"] == "bool":
                if type(y) is not bool:
                    raise TypeError("Core bool result")
            elif out["type"] != "u64" or type(y) is not int or not 0 <= y < MOD:
                raise ValueError("Core u64 result")
            env[out["name"]] = y
            trace.append([name, i, y])
            if len(trace) > 174:
                raise ValueError("fixed expanded reference operation cap")
        if block["term"]["op"] != "ret" or len(block["term"]["values"]) != 1:
            raise ValueError("fixed one-result return")
        result = env[block["term"]["values"][0]]
        call["return"] = result
        return result

    result = run(EXPORT, arguments, 0)
    return {"returned_u64": result, "returned_signed_i64": signed64(result),
            "opcode_returns": trace, "calls": calls,
            "opcode_count_including_call_sites": len(trace), "call_count_including_entry": len(calls)}


def qualify_class(request, core, progress):
    """One class; preserves all exact rounding returns in the returned value."""
    progress["stage"] = "decode_original_words"
    w = [exact_word(x) for x in request["weight_words"]]
    f = [exact_word(x) for x in request["feature_words"]]
    head = exact_word(request["head_word"])
    bias = exact_word(request["bias_word"])
    beta = exact_word(request["beta_word"])
    saved = exact_word(request["saved_output_word"])
    if len(w) != 16 or len(f) != 16:
        raise ValueError("fixed 16-dimensional bridge")
    alpha = max(abs(x) for x in w)
    signs = [1 if x > 0 else -1 if x < 0 else 0 for x in w]
    masked = [f[j] if signs[j] else F(0) for j in range(16)]
    norm_f, norm_g, norm_w = sum(map(abs, f)), sum(map(abs, masked)), sum(map(abs, w))
    gates = {"beta_is_exact_one": beta == 1, "common_magnitude": all(abs(x) in (0, alpha) for x in w),
             "alpha_in_0_4": 0 <= alpha <= 4, "feature_l1_strictly_below_2": norm_f < 2,
             "head_box32": abs(head) <= 32, "bias_box4": abs(bias) <= 4,
             "zero_weight_mask_preserves_dot": sum(w[j] * f[j] for j in range(16)) == sum(w[j] * masked[j] for j in range(16))}
    out = {"row": request["row"], "slot": request["slot"], "ascii": request["ascii"],
           "preconditions": gates, "alpha": alpha, "signs": signs,
           "feature_l1": norm_f, "masked_feature_l1": norm_g, "weight_l1": norm_w,
           "masked_features": masked, "checks": {}, "rounding": None}
    progress["partial_return"] = out
    if not all(gates.values()):
        out["checks"] = {"all_bridge_preconditions": False}
        return out
    progress["stage"] = "exact_nearest_ties_even"
    rounded = {"alpha": rne_q13(alpha), "features": [rne_q13(x) for x in masked],
               "weights": [rne_q13(x) for x in w], "head": rne_q13(head), "bias": rne_q13(bias)}
    out["rounding"] = rounded
    ai = rounded["alpha"]["integer"]
    fi = [x["integer"] for x in rounded["features"]]
    wi = [x["integer"] for x in rounded["weights"]]
    hi, bi = rounded["head"]["integer"], rounded["bias"]["integer"]
    base = hi + bi
    lanes = [x + 32768 for x in fi]
    signmask = sum(1 << j for j in range(16) if signs[j] < 0)
    words = [sum(lanes[4*k+j] << (16*j) for j in range(4)) for k in range(4)]
    meta = ai | ((base % (1 << 20)) << 16)
    arguments = words + [signmask, meta]
    exact_affine = head + sum(w[j] * f[j] for j in range(16)) + bias
    residual = saved - exact_affine
    epsilon = abs(residual)
    quantized_affine = F(hi + bi, SCALE) + sum(F(wi[j] * fi[j], SCALE * SCALE) for j in range(16))
    bound = DELTA * (norm_w + norm_f + 2) + 16 * DELTA * DELTA
    progress["stage"] = "independent_packed_integer_reference"
    packed = packed_reference(arguments)
    progress["packed_return"] = packed
    progress["stage"] = "frozen_core_integer_reference"
    core_ret = core_reference(core, arguments, progress)
    all_rounds = [rounded["alpha"], rounded["head"], rounded["bias"]] + rounded["features"] + rounded["weights"]
    direct_integer = (hi + bi) * SCALE + sum(wi[j] * fi[j] for j in range(16))
    checks = {
        "all_bridge_preconditions": True,
        "each_rounding_error_at_most_delta": all(abs(x["error"]) <= DELTA for x in all_rounds),
        "quantized_weight_equals_sign_times_common_alpha": wi == [s * ai for s in signs],
        "zero_weight_features_canonical_zero": all(fi[j] == 0 for j in range(16) if signs[j] == 0),
        "feature_q13_signed16_safe": all(abs(x) <= 16384 for x in fi),
        "offset_binary16_safe": all(0 <= x < 65536 for x in lanes),
        "alpha_q13_unsigned16_safe": 0 <= ai <= 32768,
        "base_signed20_safe": abs(base) <= 294912 and -(1 << 19) <= base < 1 << 19,
        "canonical_unused_sign_and_meta_bits": signmask >> 16 == 0 and meta >> 36 == 0,
        "six_canonical_u64_arguments": len(arguments) == 6 and all(0 <= x < MOD for x in arguments),
        "same_input_exact_affine_matches_saved_check": exact_affine == request["saved_exact_affine"],
        "same_input_signed_residual_matches_saved_check": residual == request["saved_signed_residual"],
        "exact_quantization_error_within_proved_bound": abs(quantized_affine - exact_affine) <= bound,
        "class_bound_within_uniform_bound": bound <= UNIFORM_BOUND,
        "independent_integer_equals_direct_q26": packed["exact_q26_integer"] == direct_integer,
        "signed_i64_interpretation_exact": packed["returned_signed_i64"] == direct_integer,
        "conservative_q26_range": abs(direct_integer) <= 44 * SCALE * SCALE + (1 << 18) and abs(direct_integer) < (1 << 32),
        "core_return_equals_independent_u64": core_ret["returned_u64"] == packed["returned_u64"],
        "core_signed_return_equals_direct_integer": core_ret["returned_signed_i64"] == direct_integer,
        "fixed_core_invocation_counts": core_ret["opcode_count_including_call_sites"] == 174 and core_ret["call_count_including_entry"] == 5,
        "q26_real_interpretation": F(direct_integer, SCALE * SCALE) == quantized_affine,
    }
    out.update({"exact_affine": exact_affine, "saved_F64_output_as_exact": saved,
                "saved_F64_minus_exact_affine": residual, "epsilon": epsilon,
                "quantized_affine": quantized_affine, "quantization_error": quantized_affine - exact_affine,
                "class_bound": bound, "uniform_bound": UNIFORM_BOUND,
                "feature_q13": fi, "weight_q13": wi, "head_q13": hi, "bias_q13": bi,
                "base_q13": base, "arguments_u64": arguments,
                "arguments_decimal_strings": [str(x) for x in arguments],
                "integer_reference": packed, "core_reference": core_ret, "checks": checks,
                "rounding_return_count": len(all_rounds)})
    progress["stage"] = "complete"
    return out


def group_margins(row, slot, label, position, classes, saved_prediction, progress):
    """All 93 competitors; first-maximum tie rule is retained explicitly."""
    if len(classes) != 94 or [x["ascii"] for x in classes] != list(range(33, 127)):
        raise ValueError("complete fixed class order required")
    target = label - 33
    if not 0 <= target < 94:
        raise ValueError("saved target outside fixed alphabet")
    original = [x["saved_F64_output_as_exact"] for x in classes]
    quantized = [x["integer_reference"]["exact_q26_integer"] for x in classes]
    winner_original = 33 + max(range(94), key=lambda i: original[i])
    winner_quantized = 33 + max(range(94), key=lambda i: quantized[i])
    t = classes[target]
    comparisons = []
    progress["comparisons"] = comparisons
    for j, c in enumerate(classes):
        if j == target:
            continue
        margin = t["saved_F64_output_as_exact"] - c["saved_F64_output_as_exact"]
        allowance = t["class_bound"] + c["class_bound"] + t["epsilon"] + c["epsilon"]
        comparisons.append({"target": label, "competitor": c["ascii"],
                            "saved_F64_margin_exact": margin,
                            "same_input_real_margin": t["exact_affine"] - c["exact_affine"],
                            "quantized_q26_integer_margin": quantized[target] - quantized[j],
                            "quantized_real_margin": t["quantized_affine"] - c["quantized_affine"],
                            "sum_class_bounds": t["class_bound"] + c["class_bound"],
                            "sum_saved_F64_residual_bounds": t["epsilon"] + c["epsilon"],
                            "total_allowance": allowance, "strict_margin_slack": margin - allowance,
                            "strict_margin_passed": margin > allowance})
    return {"row": row, "slot": slot, "position": position, "target": label,
            "saved_reference_prediction": saved_prediction,
            "winner_saved_first_tie": winner_original, "winner_q13_signed_first_tie": winner_quantized,
            "comparisons": comparisons,
            "checks": {"all_93_competitors_retained": len(comparisons) == 93,
                       "saved_prediction_reconstructed_exactly": winner_original == saved_prediction,
                       "saved_target_is_unique_winner": all(x["saved_F64_margin_exact"] > 0 for x in comparisons),
                       "all_93_strict_bridge_margins": all(x["strict_margin_passed"] for x in comparisons),
                       "quantized_signed_argmax_preserves_saved_target": winner_quantized == label == winner_original}}
