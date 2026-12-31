"""Checks of serialized finite records only: no native, root search or candidate import."""
from fractions import Fraction as Q

MASK = (1 << 52) - 1
SIGN = 1 << 63
BETA = Q(1, 8)
PAYOFF = [Q(0), Q(-1, 2), Q(-1, 2), Q(-1)]


def lift(word):
    if type(word) is not str or len(word) != 16 or any(c not in "0123456789abcdef" for c in word):
        raise ValueError("canonical finite binary64 word required")
    u = int(word, 16)
    exponent = (u >> 52) & 2047
    if exponent == 2047:
        raise ValueError("finite binary64 word required")
    significand = (u & MASK) + ((1 << 52) if exponent else 0)
    power = exponent - 1075 if exponent else -1074
    answer = Q(significand << power) if power >= 0 else Q(significand, 1 << -power)
    return -answer if u & SIGN else answer


def f32_lift(raw):
    if len(raw) != 4:
        raise ValueError("four-byte input word")
    u = int.from_bytes(raw, "little")
    exponent = (u >> 23) & 255
    if exponent == 255:
        raise ValueError("finite binary32")
    m = u & ((1 << 23) - 1)
    if exponent:
        m += 1 << 23
    power = exponent - 150 if exponent else -149
    answer = Q(m << power) if power >= 0 else Q(m, 1 << -power)
    return -answer if u >> 31 else answer


def exact_json(value, tally):
    if isinstance(value, dict):
        if set(value) == {"n_hex", "d_hex"}:
            n, d = int(value["n_hex"], 16), int(value["d_hex"], 16)
            if d <= 0 or hex(n) != value["n_hex"] or hex(d) != value["d_hex"]:
                raise ValueError("canonical rational encoding")
            bits = max(abs(n).bit_length(), d.bit_length())
            if bits > 262144:
                raise ValueError("frozen rational bit bound")
            result = Q(n, d)
            if result.numerator != n or result.denominator != d:
                raise ValueError("reduced rational encoding")
            tally["rational_records"] += 1
            tally["max_rational_bits"] = max(tally["max_rational_bits"], bits)
            return result
        return {k: exact_json(v, tally) for k, v in value.items()}
    if isinstance(value, list):
        return [exact_json(v, tally) for v in value]
    return value


def neighbor_value(u):
    if (u & ~SIGN) == 0x7ff0000000000000:
        return Q(-(1 << 1024) if u & SIGN else 1 << 1024)
    return lift(format(u, "016x"))


def check_rne(x, observed, log, label, zero_sign=0):
    """Verify an observed word's Voronoi cell; never compute a rounded candidate."""
    x = Q(x)
    y = lift(observed)
    u = int(observed, 16)
    if (u & ~SIGN) == 0:
        previous, following = -Q(1, 1 << 1074), Q(1, 1 << 1074)
    elif u & SIGN:
        previous, following = neighbor_value(u + 1), neighbor_value(u - 1)
    else:
        previous, following = neighbor_value(u - 1), neighbor_value(u + 1)
    lo, hi = (previous + y) / 2, (y + following) / 2
    even = (u & 1) == 0
    in_cell = (lo < x < hi) or (even and (x == lo or x == hi))
    required_sign = (1 if x < 0 else 0) if x else zero_sign
    log.eq(label + "/midpoint-cell", in_cell, True)
    log.eq(label + "/sign", int(bool(u & SIGN)), required_sign)
    log.counts["midpoint_checks"] += 1
    log.counts["observed_ties"] += int(x == lo or x == hi)
    log.counts["observed_zero_words"] += int(y == 0)


def stored_law(record, logits, gradients, log, label):
    """Reconcile existing 4-atom records via direct product rule, then square brackets."""
    log.eq(label + "/shape", len(logits), 10)
    pairs = []
    for pair in range(5):
        a, b = logits[2 * pair:2 * pair + 2]
        aa, bb = 1 + a * a, 1 + b * b
        z = aa + bb
        probs = [aa / z, bb / z]
        derivative = [[Q(0)] * 10 for _ in range(2)]
        derivative[0][2 * pair] = (2 * a * z - aa * 2 * a) / (z * z)
        derivative[0][2 * pair + 1] = -aa * 2 * b / (z * z)
        derivative[1][2 * pair] = -bb * 2 * a / (z * z)
        derivative[1][2 * pair + 1] = (2 * b * z - bb * 2 * b) / (z * z)
        pairs.append((probs, derivative))
    atoms, derivatives = [], []
    log.eq(label + "/atom-count", len(record["atoms"]), 4)
    for index, (y0, y1) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        mass, derivative = Q(0), [Q(0)] * 10
        for h in range(2):
            selection = [(0, h), (1 + 2 * h, y0), (2 + 2 * h, y1)]
            v = [pairs[k][0][y] for k, y in selection]
            mass += v[0] * v[1] * v[2]
            if gradients:
                for j in range(10):
                    derivative[j] += sum(pairs[k][1][y][j] * v[(s + 1) % 3]
                                         * v[(s + 2) % 3]
                                         for s, (k, y) in enumerate(selection))
        stored = record["atoms"][index]
        log.eq(label + f"/atom{index}/outcome", stored["outcome"], [y0, y1])
        log.eq(label + f"/atom{index}/q", stored["q"], mass)
        log.eq(label + f"/atom{index}/positive", mass > 0, True)
        log.eq(label + f"/atom{index}/dq", stored["dq"], derivative if gradients else None)
        atoms.append(mass)
        derivatives.append(derivative)
    log.eq(label + "/sum-q", sum(atoms), Q(1))
    mu = sum(q * u for q, u in zip(atoms, PAYOFF))
    m2 = sum(q * u * u for q, u in zip(atoms, PAYOFF))
    variance = m2 - mu * mu
    for name, value in (("mu", mu), ("second_moment", m2), ("variance", variance),
                        ("radical_squared", 1 + variance)):
        log.eq(label + "/" + name, record[name], value)
    log.eq(label + "/variance-range", Q(0) <= variance <= Q(1, 4), True)
    if gradients:
        mu1 = [sum(d[j] * u for d, u in zip(derivatives, PAYOFF)) for j in range(10)]
        v1 = [sum(d[j] * u * u for d, u in zip(derivatives, PAYOFF)) - 2 * mu * mu1[j]
              for j in range(10)]
        log.eq(label + "/dq-normalization", [sum(d[j] for d in derivatives) for j in range(10)], [Q(0)] * 10)
        log.eq(label + "/mu-gradient", record["mu_logit_gradient"], mu1)
        log.eq(label + "/variance-gradient", record["variance_logit_gradient"], v1)
    low, high = record["inverse_root_interval"]
    d = 1 + variance
    scale = 1 << 128
    kq = low * scale
    log.eq(label + "/integer-grid", kq.denominator, 1)
    k = kq.numerator
    log.eq(label + "/nonnegative-bracket", 0 <= low <= high, True)
    log.eq(label + "/square-low", low * low * d <= 1, True)
    log.eq(label + "/square-next", Q(k + 1, scale) ** 2 * d > 1, True)
    expected_high = low if low * low * d == 1 else Q(k + 1, scale)
    log.eq(label + "/fixed-adjacent-high", high, expected_high)
    log.eq(label + "/square-high", high * high * d >= 1, True)
    risk = [mu + BETA - BETA * d * high, mu + BETA - BETA * d * low]
    log.eq(label + "/risk-endpoints", record["risk_interval"], risk)
    log.counts["saved_laws"] += 1
    log.counts["saved_root_brackets"] += 1
    log.counts["saved_gradient_laws"] += int(gradients)
    return record


def affine(head, features):
    return [head[80 + o] + sum(features[j] * head[10 * j + o] for j in range(8))
            for o in range(10)]


def audit_math(science, log):
    before, after, base, cert, operations = [science[k] for k in
        ("BEFORE_CAPTURE.json", "AFTER_CAPTURE.json", "BASE_GRADIENT.json", "CERTIFICATE.json", "UPDATE_OPERATIONS.json")]
    theta0 = [lift(w) for w in before["parameters_bits"][76:]]
    theta1 = [lift(w) for w in after["parameters_bits"][76:]]
    log.eq("head/dimension", [len(theta0), len(theta1), len(operations)], [90, 90, 90])
    gradient_low, gradient_high, cfeatures = [Q(0)] * 90, [Q(0)] * 90, []
    rounding_total, ideal_low, ideal_high, native_low, native_high = [Q(0)] * 5
    for index in range(6):
        old, new, b, c = before["cases"][index], after["cases"][index], base["cases"][index], cert["cases"][index]
        label = f"case{index}"
        f = [lift(w) for w in old["features_bits"]]
        log.eq(label + "/feature-words", new["features_bits"], old["features_bits"])
        log.eq(label + "/lifted-features", b["features"], f)
        log.eq(label + "/case-id", [b["case_id"], c["case_id"], new["case_id"]], [old["case_id"]] * 3)
        cfeat = 1 + sum(x * x for x in f)
        log.eq(label + "/cfeat", b["cfeat"], cfeat)
        cfeatures.append(cfeat)
        l0, l1 = affine(theta0, f), affine(theta1, f)
        log.eq(label + "/ideal0", b["affine_logits"], l0)
        log.eq(label + "/ideal1", c["affine_logits_after"], l1)
        native0, native1 = [lift(w) for w in old["logits_bits"]], [lift(w) for w in new["logits_bits"]]
        log.eq(label + "/native0", c["native_logits_before"], native0)
        log.eq(label + "/native1", c["native_logits_after"], native1)
        m0 = stored_law(b["moments"], l0, True, log, label + "/ideal-before")
        m1 = stored_law(c["ideal_after"], l1, False, log, label + "/ideal-after")
        n0 = stored_law(c["native_before"], native0, False, log, label + "/native-before")
        n1 = stored_law(c["native_after"], native1, False, log, label + "/native-after")
        for k in range(90):
            output, factor = (k % 10, f[k // 10]) if k < 80 else (k - 80, Q(1))
            partial_mu = factor * m0["mu_logit_gradient"][output]
            partial_var = factor * m0["variance_logit_gradient"][output]
            ends = [partial_mu - BETA * partial_var * r / 2 for r in m0["inverse_root_interval"]]
            gradient_low[k] += min(ends) / 6
            gradient_high[k] += max(ends) / 6
        e0, e1 = [a - b for a, b in zip(native0, l0)], [a - b for a, b in zip(native1, l1)]
        total = sum(abs(x) for x in e0 + e1)
        log.eq(label + "/epsilon0", c["epsilon_before"], e0)
        log.eq(label + "/epsilon1", c["epsilon_after"], e1)
        log.eq(label + "/l1-endpoints", c["endpoint_l1_sum"], total)
        for t, ideal, observed, errors in ((0, m0, n0, e0), (1, m1, n1, e1)):
            allowance = Q(17, 64) * sum(abs(x) for x in errors)
            log.eq(label + f"/bridge{t}-consistent", max(observed["risk_interval"][0] - ideal["risk_interval"][1],
                   ideal["risk_interval"][0] - observed["risk_interval"][1]) <= allowance, True)
        rounding_total += total / 6
        ideal_low += (m1["risk_interval"][0] - m0["risk_interval"][1]) / 6
        ideal_high += (m1["risk_interval"][1] - m0["risk_interval"][0]) / 6
        native_low += (n1["risk_interval"][0] - n0["risk_interval"][1]) / 6
        native_high += (n1["risk_interval"][1] - n0["risk_interval"][0]) / 6
    g = [(a + b) / 2 for a, b in zip(gradient_low, gradient_high)]
    error = [(b - a) / 2 for a, b in zip(gradient_low, gradient_high)]
    for key, expected in (("gradient_lower", gradient_low), ("gradient_upper", gradient_high), ("ghat", g), ("e", error)):
        log.eq("gradient/" + key, base[key], expected)
    delta = [new - old for old, new in zip(theta0, theta1)]
    for k, operation in enumerate(operations):
        label = f"update{k}"
        log.eq(label + "/coordinate", [operation["coordinate"], operation["native_index"]], [k, k + 76])
        log.eq(label + "/old-word", operation["old_bits"], before["parameters_bits"][76 + k])
        log.eq(label + "/new-word", operation["new_bits"], after["parameters_bits"][76 + k])
        log.eq(label + "/alpha-word", operation["alpha_bits"], "3f80000000000000")
        check_rne(g[k], operation["g64_bits"], log, label + "/gradient")
        g64, step = lift(operation["g64_bits"]), lift(operation["step_bits"])
        product_sign = ((int(operation["g64_bits"], 16) ^ int(operation["alpha_bits"], 16)) >> 63) & 1
        check_rne(g64 * Q(1, 128), operation["step_bits"], log, label + "/multiply", product_sign)
        add_zero_sign = int(theta0[k] == step == 0 and int(operation["old_bits"], 16) >> 63 and int(operation["step_bits"], 16) >> 63)
        check_rne(theta0[k] + step, operation["new_bits"], log, label + "/add", add_zero_sign)
    constant = Q(1173, 256) * max(cfeatures)
    weighted = Q(1173, 256) * sum(cfeatures) / 6
    dot = sum(a * b for a, b in zip(g, delta))
    error_penalty = sum(a * abs(b) for a, b in zip(error, delta))
    norm2 = sum(d * d for d in delta)
    quadratic = constant * norm2 / 2
    rounding = Q(17, 64) * rounding_total
    values = {"L": constant, "actual_delta": delta, "delta_squared_norm": norm2,
              "gradient_dot_actual_delta": dot, "gradient_error_penalty": error_penalty,
              "quadratic_penalty": quadratic, "B_head": dot - error_penalty - quadratic,
              "mean_endpoint_l1_sum": rounding_total, "logit_lipschitz": Q(17, 64),
              "rounding_penalty": rounding, "B_native": dot - error_penalty - quadratic - rounding,
              "native_direct_gain_interval": [native_low, native_high],
              "ideal_direct_gain_interval": [ideal_low, ideal_high]}
    log.eq("gradient/L", base["L"], constant)
    log.eq("gradient/L-weighted-alternative", base["L_weighted_alternative"], weighted)
    for key, value in values.items():
        log.eq("certificate/" + key, cert[key], value)
    log.eq("certificate/strict-positive-lower", values["B_native"] > 0, True)
    log.eq("certificate/direct-positive", cert["direct_interval_certifies_positive"], native_low > 0)
    log.eq("certificate/direct-compatible", native_high >= values["B_native"] and ideal_high >= values["B_head"], True)
    log.eq("certificate/fixed-payoff", cert["payoff"], PAYOFF)
    log.eq("certificate/fixed-profile", [cert["beta"], cert["delta"], cert["extra_postprocess_error_assumed"]], [BETA, Q(1), Q(0)])
    log.eq("certificate/scope-guards", [cert["full_body_or_encoder_training_claim"], cert["semantic_holdout_claim"]], [False, False])
    return {**values, "L_weighted_alternative": weighted, "cfeatures": cfeatures}
