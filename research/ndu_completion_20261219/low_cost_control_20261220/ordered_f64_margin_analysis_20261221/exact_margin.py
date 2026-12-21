"""Exact dyadic decoding and pointwise bounds; never rerounds or invokes an actor."""
from fractions import Fraction as Q

U = Q(1, 1 << 53)
ETA = Q(1, 1 << 1075)
GAMMA = 98 * U / (1 - 98 * U)
ABSOLUTE_TERM = 193 * ETA / (1 - 98 * U)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def words(raw):
    require(type(raw) is bytes and len(raw) % 8 == 0, "Whole little-endian words")
    return [int.from_bytes(raw[i:i + 8], "little") for i in range(0, len(raw), 8)]


def exact(word):
    require(type(word) is int and 0 <= word < 1 << 64, "Exact u64 input word")
    exponent, mantissa = (word >> 52) & 2047, word & ((1 << 52) - 1)
    require(exponent != 2047, "NaN and infinity are outside the theorem")
    if exponent:
        mantissa += 1 << 52
    shift = exponent - 1075 if exponent else -1074
    value = Q(mantissa << shift) if shift >= 0 else Q(mantissa, 1 << -shift)
    return -value if word >> 63 else value


def winners(values, legal):
    require(legal, "Nonempty common legal menu")
    maximum = max(values[j] for j in legal)
    return [j for j in legal if values[j] == maximum]


def scientific(value, digits=8):
    """Display only: integer truncation to significant decimal digits, never float."""
    value = Q(value)
    if not value:
        return "0"
    sign = "-" if value < 0 else ""
    n, d = abs(value.numerator), value.denominator
    e = len(str(n)) - len(str(d))
    if (n < d * 10 ** e) if e >= 0 else (n * 10 ** -e < d):
        e -= 1
    shift = digits - 1 - e
    integer = n * 10 ** shift // d if shift >= 0 else n // (d * 10 ** -shift)
    text = str(integer).rjust(digits, "0")
    require(len(text) == digits, "Scientific display width")
    return sign + text[0] + "." + text[1:] + "e" + ("+" if e >= 0 else "") + str(e)


def wire(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    return value


def analyze_case(item):
    x = [exact(w) for w in words(item["features"])]
    parameters = [exact(w) for w in words(item["parameters"])]
    native = words(item["output"])
    q = [exact(w) for w in native[:3]]
    legacy = item["comparison"]["legacy"]
    decision = legacy["saved_decision"]
    old_logits = [exact(w) for w in words(bytes.fromhex(decision["f64_logits_f64_le_hex"]))]
    old_probabilities = [exact(w) for w in words(bytes.fromhex(decision["f64_probabilities_f64_le_hex"]))]
    require(len(x) == 96 and len(parameters) == 291 and len(native) == 4
            and len(old_logits) == len(old_probabilities) == 3, "All exact input extents")
    legal = [j for j in range(3) if item["mask"] & (1 << j)]
    action = native[3]
    require(winners(q, legal)[0] == action, "Native action is actual-logit first argmax")
    require(winners(old_logits, legal)[0] == legacy["original_logit_argmax"]
            and winners(old_probabilities, [0, 1, 2])[0] == legacy["original_softmax_action"]
            and all(Q(0) <= p <= Q(1) for p in old_probabilities), "Saved original winners; no softmax recomputation")
    columns = []
    for j in legal:
        products = [x[i] * parameters[3 * i + j] for i in range(96)]
        bias = parameters[288 + j]
        z = sum(products, Q(0)) + bias
        magnitude = sum((abs(a) for a in products), Q(0)) + abs(bias)
        bound = GAMMA * magnitude + ABSOLUTE_TERM
        error = q[j] - z
        columns.append(dict(action=j, exact_logit=z, native_logit=q[j], magnitude_sum=magnitude,
                            error=error, absolute_error=abs(error), bound=bound, error_within_bound=abs(error) <= bound))
    z = {r["action"]: r["exact_logit"] for r in columns}
    bounds = {r["action"]: r["bound"] for r in columns}
    errors = {r["action"]: r["error"] for r in columns}
    exact_winners = winners(z, legal)
    margins = [dict(other=j, native_gap=q[action] - q[j], required_gap=bounds[action] + bounds[j],
                    strict=(q[action] - q[j] > bounds[action] + bounds[j]),
                    equality=(q[action] - q[j] == bounds[action] + bounds[j])) for j in legal if j != action]
    strict = all(r["strict"] for r in margins)
    unique_match = exact_winners == [action]
    span = max(errors.values()) - min(errors.values())
    envelope = max((bounds[i] + bounds[j] for i in legal for j in legal if i != j), default=Q(0))
    emax = max(bounds.values())
    actual_cap, envelope_cap, norm_cap = (min(Q(1), v) for v in (span / 4, envelope / 4, emax / 2))
    mathematical_checks = dict(all_error_bounds_hold=all(r["error_within_bound"] for r in columns),
        strict_margin_implication=(not strict or unique_match), error_span_envelope=(Q(0) <= span <= envelope <= 2 * emax),
        ideal_softmax_caps_ordered=(actual_cap <= envelope_cap <= norm_cap))
    comp = item["comparison"]
    require(comp["ordered_action"] == action and comp["original_logit_argmax"] == legacy["original_logit_argmax"]
            and comp["original_softmax_action"] == legacy["original_softmax_action"], "Comparison action bindings")
    differences = dict(native_vs_saved_logit=action != legacy["original_logit_argmax"],
                       native_vs_saved_softmax=action != legacy["original_softmax_action"],
                       saved_softmax_vs_saved_logit=legacy["original_softmax_action"] != legacy["original_logit_argmax"])
    for key, recorded in (("native_vs_saved_logit", "action_diff_vs_saved_logit_argmax"),
                          ("native_vs_saved_softmax", "action_diff_vs_original_softmax"),
                          ("saved_softmax_vs_saved_logit", "saved_softmax_vs_logit_argmax")):
        require(differences[key] == comp[recorded], "Retain every saved action difference")
    saved_differences = [dict(numerator=(q[j] - old_logits[j]).numerator,
                             denominator=(q[j] - old_logits[j]).denominator) for j in range(3)]
    require(comp["exact_logit_differences"] == saved_differences
            and comp["logits_bitwise_equal"] == (item["output"][:24].hex() == decision["f64_logits_f64_le_hex"]),
            "Saved exact logit differences and bitwise comparison")
    return dict(name=item["name"], ordinal=item["ordinal"], comparison_row=item["comparison_row"],
        seed=item["seed"], group=item["group"], source_rows=comp["source_rows"], legal=legal, mask=item["mask"],
        native_action=action, exact_winners=exact_winners, exact_tie=len(exact_winners) > 1,
        native_matches_exact_unique=unique_match, strict_margin_holds=strict,
        singleton_menu=len(legal) == 1,
        margin_status="singleton_menu" if len(legal) == 1 else ("strict_margin" if strict else "inconclusive"),
        margin_checks=margins, columns=columns, mathematical_checks=mathematical_checks,
        mathematical_checks_passed=all(mathematical_checks.values()),
        legacy_logit_winners=winners(old_logits, legal), legacy_softmax_action=legacy["original_softmax_action"],
        native_logits_bitwise_equal_legacy=comp["logits_bitwise_equal"],
        exact_native_minus_legacy_logits=[q[j] - old_logits[j] for j in range(3)],
        action_differences=differences, exact_error_span=span, error_envelope_span=envelope, max_column_bound=emax,
        ideal_softmax_tv_linear_upper=actual_cap, ideal_softmax_tv_envelope_upper=envelope_cap,
        ideal_softmax_tv_maxnorm_upper=norm_cap, features_f64_le_hex=item["features"].hex(),
        parameter_file=item["parameter_file"], parameter_identity=item["parameter_identity"],
        native_output_hex=item["output"].hex(), saved_logits_hex=decision["f64_logits_f64_le_hex"],
        saved_probabilities_hex=decision["f64_probabilities_f64_le_hex"],
        scope="Pointwise exact-real affine and ideal softmax only; no floating softmax or all-history theorem")
