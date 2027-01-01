"""Binary64 residual neuron; source import performs no numerical work.

Model inputs are x85, parent q6 and stored parameters, never state identifiers.
No Actor, dynamics, solver or gradient dependency is imported.
"""
from fractions import Fraction
import struct

def require(ok, why):
    if not ok:
        raise ValueError(why)

def tick(counts, name, amount=1):
    counts[name] = counts.get(name, 0) + amount

def bits_of(value):
    require(type(value) is float, "one Python binary64 value")
    return struct.unpack("<Q", struct.pack("<d", value))[0]

def finite(value, counts):
    tick(counts, "finite_word_checks")
    require(((bits_of(value) >> 52) & 2047) != 2047, "finite binary64 intermediate")
    return value

def fraction_word(bits, counts):
    require(type(bits) is int and 0 <= bits < (1 << 64), "original u64 word")
    exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    require(exponent != 2047, "finite original word")
    tick(counts, "exact_F64_word_decodes")
    if exponent == 0:
        power = -1074
    else:
        mantissa |= 1 << 52
        power = exponent - 1075
    if bits >> 63:
        mantissa = -mantissa
    return (Fraction(mantissa << power) if power >= 0
            else Fraction(mantissa, 1 << (-power)))

def decode_words(raw, width, counts, name):
    require(type(raw) is bytes and len(raw) == width * 8, "exact F64 width")
    values = struct.unpack("<" + str(width) + "d", raw)
    tick(counts, name, width)
    for value in values:
        finite(value, counts)
    return values

def load_parameters(raw, counts):
    require(type(raw) is bytes and len(raw) == 696, "86 direction words and one scale")
    direction = decode_words(raw[:688], 86, counts, "loaded_direction_F64_words")
    alpha = decode_words(raw[688:], 1, counts, "loaded_alpha_F64_words")[0]
    abits = bits_of(alpha)
    require(abits == 0 or (abits >> 63 == 0 and (abits & ((1 << 52) - 1)) == 0
            and 1023 <= ((abits >> 52) & 2047) <= 2046),
            "canonical +zero or 2**k, k in 0..1023")
    tick(counts, "actual_parameter_loads")
    return direction, alpha

def dot85(direction, x85, counts):
    """85 separate multiplies, 85 adds from +zero, then one bias add.

    Caller must verify RNE, gradual underflow and masked exceptions. All 171
    actual products/partial sums/final sum are retained in their original order.
    """
    require(type(direction) is tuple and len(direction) == 86, "fixed direction")
    x = decode_words(x85, 85, counts, "input_F64_words")
    z, trace = 0.0, bytearray()
    tick(counts, "gate_calls")
    for index in range(85):
        product = direction[index] * x[index]
        tick(counts, "gate_F64_multiplications")
        finite(product, counts)
        trace.extend(struct.pack("<d", product))
        z = z + product
        tick(counts, "gate_F64_additions")
        finite(z, counts)
        trace.extend(struct.pack("<d", z))
    z = z + direction[85]
    tick(counts, "gate_F64_additions")
    finite(z, counts)
    trace.extend(struct.pack("<d", z))
    require(len(trace) == 1368, "complete 171-word gate trace")
    return z, bytes(trace)

def forward(direction, alpha, x85, parent_q6, counts):
    """The actual residual model forward, with no state label or identifier."""
    q = decode_words(parent_q6, 6, counts, "parent_Q_F64_words")
    z, trace = dot85(direction, x85, counts)
    tick(counts, "residual_forward_calls")
    # The +zero-scale control retains identical gate work and original +/-zero.
    if alpha == 0.0 or z <= 0.0:
        tick(counts, "parent_Q_raw_returns")
        return parent_q6, z, trace
    require(alpha > 0.0, "nonnegative loaded scale")
    gain = alpha * z
    tick(counts, "residual_F64_multiplications")
    finite(gain, counts)
    new_q1 = q[1] + gain
    tick(counts, "residual_F64_additions")
    finite(new_q1, counts)
    tick(counts, "active_residual_returns")
    return parent_q6[:8] + struct.pack("<d", new_q1) + parent_q6[16:], z, trace

def exact_direction(raw, counts):
    require(type(raw) is bytes and len(raw) == 688, "86 original direction words")
    return tuple(fraction_word(b, counts) for b in struct.unpack("<86Q", raw))

def exact_bound(direction, x85, counts):
    """Ideal dot, absolute sum and the exact conservative 171-step bound.

    eta=1/2**1075 is never a float constant. The additive term is exactly
    171/((2**53-171)*2**1022), including gradual-underflow rounding error.
    Named operation counts exclude Fraction construction, gcd and bit costs.
    """
    require(type(direction) is tuple and len(direction) == 86
            and all(type(v) is Fraction for v in direction), "exact direction")
    require(type(x85) is bytes and len(x85) == 680, "complete original x85")
    total, absolute_sum = Fraction(0), Fraction(0)
    for coefficient, word in zip(direction[:85], struct.unpack("<85Q", x85)):
        value = fraction_word(word, counts)
        product = coefficient * value
        tick(counts, "exact_gate_products")
        total = total + product
        tick(counts, "exact_gate_sum_additions")
        absolute_sum = absolute_sum + abs(product)
        tick(counts, "exact_absolute_sum_additions")
    total = total + direction[85]
    absolute_sum = absolute_sum + abs(direction[85])
    tick(counts, "exact_gate_sum_additions")
    tick(counts, "exact_absolute_sum_additions")
    gamma = Fraction(171, (1 << 53) - 171)
    additive = Fraction(171, ((1 << 53) - 171) << 1022)
    bound = gamma * absolute_sum
    tick(counts, "exact_error_bound_products")
    bound = bound + additive
    tick(counts, "exact_error_bound_additions")
    tick(counts, "exact_bound_rows")
    return total, absolute_sum, bound

def next_finite_up(value, counts):
    """IEEE nextafter(value,+inf) by stored bits; refuse a nonfinite successor."""
    finite(value, counts)
    word = bits_of(value)
    require(word != 0x7fefffffffffffff, "maximum finite competitor")
    if (word & 0x7fffffffffffffff) == 0:
        word = 1
    elif word >> 63:
        word -= 1
    else:
        word += 1
    tick(counts, "integer_nextafter_successors")
    return word

def legal_scores(parent_q6, legal, counts):
    require(type(legal) in (tuple, list) and 0 < len(legal) <= 6
            and all(type(a) is int and 0 <= a < 6 for a in legal)
            and len(set(legal)) == len(legal), "original ordered legal actions")
    return decode_words(parent_q6, 6, counts, "decision_Q_F64_words")

def first_legal(parent_q6, legal, counts):
    scores = legal_scores(parent_q6, legal, counts)
    best = legal[0]
    for action in legal[1:]:
        tick(counts, "first_legal_score_comparisons")
        if scores[action] > scores[best]:
            best = action
    tick(counts, "first_legal_decisions")
    return best

def choose_scale(target_rows, counts):
    """Four bound targets; minimal k>=0 in the specified power family.

    No hidden test outcomes, adaptive direction or scale search are consumed.
    The caller establishes the four original targets and their provenance.
    """
    require(type(target_rows) is list and len(target_rows) == 4, "four fixed targets")
    rho, records = Fraction(1), []
    for row in target_rows:
        legal = row["legal"]
        q = legal_scores(row["parent_q6"], legal, counts)
        require(1 in legal, "target action 1 is legal")
        others = [a for a in legal if a != 1]
        require(bool(others), "nonempty legal competitor set")
        maximum = q[others[0]]
        for action in others[1:]:
            tick(counts, "target_competitor_comparisons")
            if q[action] > maximum:
                maximum = q[action]
        g = finite(row["gate"], counts)
        require(g > 0.0, "actual positive target gate")
        next_word = next_finite_up(maximum, counts)
        n = fraction_word(next_word, counts)
        q1 = fraction_word(bits_of(q[1]), counts)
        gf = fraction_word(bits_of(g), counts)
        ratio = (n - q1) / gf
        tick(counts, "target_rational_subtractions")
        tick(counts, "target_rational_divisions")
        tick(counts, "target_ratio_comparisons")
        if ratio > rho:
            rho = ratio
        records.append({"maximum_competitor_word": bits_of(maximum),
                        "strict_successor_word": next_word, "q1": q1,
                        "gate": gf, "ratio": ratio})
    n, d = rho.numerator, rho.denominator
    require(n >= d > 0, "rho clamped to at least one")
    k = max(0, n.bit_length() - d.bit_length())
    if n > (d << k):
        k += 1
    require(0 <= k <= 1023, "finite power-of-two scale")
    alpha_word = (1023 + k) << 52
    alpha = struct.unpack("<d", struct.pack("<Q", alpha_word))[0]
    maximum_finite = fraction_word(0x7fefffffffffffff, counts)
    power = Fraction(1 << k)
    for record in records:
        gain = power * record["gate"]
        final = record["q1"] + gain
        tick(counts, "exact_target_scaled_products")
        tick(counts, "exact_target_final_sums")
        require(0 < gain <= maximum_finite and -maximum_finite <= final <= maximum_finite,
                "finite exact scaled gate and final score")
        successor = fraction_word(record["strict_successor_word"], counts)
        require(final >= successor, "exact successor reached")
        record["exact_scaled_gate"] = gain
        record["exact_final_score"] = final
    tick(counts, "scale_selections")
    return alpha, k, rho, records
