"""Masked exact integer moments and degree-50 rational sample values."""
from fractions import Fraction

from scalar_arithmetic import quantize_binary64, rational, require


def integer_moments(z_words, targets, valid_length, bounds, guard=None):
    require(type(valid_length) is int and 0 < valid_length <= len(z_words) <= 4096
            and len(z_words) == len(targets), "nonempty bounded valid prefix")
    for index, (word, target) in enumerate(zip(z_words, targets)):
        require(type(word) is int and 0 <= word < 1 << 64, "raw uint64 word")
        require(type(target) is int and -32768 <= target <= 32767, "original signed int16 target")
        if index >= valid_length:
            require(target == 0, "original padding targets must be zero")
    sums = [0] * 51
    cross = {p: 0 for p in range(1, 26, 2)}
    target_square, maximum_q = 0, 0
    for index in range(valid_length):
        if guard is not None and index % 256 == 0:
            guard()
        q = quantize_binary64(z_words[index], bounds["A64"])
        target = targets[index]
        maximum_q = max(maximum_q, abs(q))
        power = 1
        for p in range(51):
            sums[p] += power
            if p in cross:
                cross[p] += target * power
            if p < 50:
                power *= q
        target_square += target * target
    require(sums[0] == valid_length, "all and only valid coordinates contribute")
    return {"valid_length": valid_length, "stored_coordinates": len(z_words),
            "padding_excluded": len(z_words) - valid_length,
            "q_bits": 48, "target_bits": 15, "Q_power_sums": tuple(sums),
            "target_Q_odd_sums": cross, "target_square_sum": target_square,
            "maximum_abs_Q": maximum_q, "exact_A64_pass": True}


def sample_polynomial(moments, bounds):
    length = moments["valid_length"]
    require(type(length) is int and 0 < length <= 4096 and moments["q_bits"] == 48
            and moments["target_bits"] == 15 and moments["exact_A64_pass"] is True,
            "fixed admitted integer moments")
    sums = moments["Q_power_sums"]
    cross = moments["target_Q_odd_sums"]
    require(len(sums) == 51 and sums[0] == length
            and all(type(v) is int for v in sums)
            and set(cross) == set(range(1, 26, 2))
            and all(type(v) is int for v in cross.values()), "complete exact moment table")
    target_square = moments["target_square_sum"]
    require(type(target_square) is int and 0 <= target_square <= length * 32768 ** 2,
            "target second moment")
    y = [Fraction(0) for _ in range(51)]
    y[0] = -Fraction(1, 4) - Fraction(target_square, 2 * length * (1 << 30))
    for p, coefficient in enumerate(bounds["polynomial_square"]):
        if coefficient:
            y[p] -= coefficient * Fraction(sums[p], 2 * length * (1 << (48 * p)))
    for p in range(1, 26, 2):
        y[p] += bounds["polynomial"][p] * Fraction(cross[p], length * (1 << (15 + 48 * p)))
    derivative = tuple(p * y[p] for p in range(1, 51))
    return {"y_coefficients": tuple(y), "derivative_coefficients": derivative,
            "valid_length": length, "degree_upper_bound": 50,
            "padding_excluded": moments["padding_excluded"]}


def validate_polynomial(row):
    y, dy = row["y_coefficients"], row["derivative_coefficients"]
    require(len(y) == 51 and len(dy) == 50 and row["degree_upper_bound"] == 50,
            "fixed degree-50 sample format")
    require(all(type(x) is Fraction for x in y + dy), "exact rational coefficients")
    require(tuple(p * y[p] for p in range(1, 51)) == tuple(dy),
            "sample derivative is exact coefficient derivative")
    require(type(row["valid_length"]) is int and 0 < row["valid_length"] <= 4096,
            "positive valid sample length")


def polynomial_at(coefficients, k):
    x = rational(k)
    result = Fraction(0)
    for coefficient in reversed(coefficients):
        require(type(coefficient) is Fraction, "exact polynomial coefficient")
        result = result * x + coefficient
    return result


def direct_polynomial_sample(q_values, targets, k, bounds):
    """Small public controls only: direct exact P values, never tanh or a model."""
    require(len(q_values) == len(targets) and 0 < len(q_values) <= 16,
            "bounded public direct-polynomial control")
    x = rational(k)
    require(0 <= x <= 1, "control k domain")
    loss, derivative = Fraction(0), Fraction(0)
    derivative_p = tuple(j * bounds["polynomial"][j] for j in range(1, 26))
    for q, t in zip(q_values, targets):
        require(type(q) is int and type(t) is int and -32768 <= t <= 32767,
                "public integer control data")
        qr, tr = Fraction(q, 1 << 48), Fraction(t, 1 << 15)
        p = polynomial_at(bounds["polynomial"], x * qr)
        dp = polynomial_at(derivative_p, x * qr) * qr
        loss += (p - tr) ** 2
        derivative -= (p - tr) * dp
    length = len(q_values)
    return -Fraction(1, 4) - loss / (2 * length), derivative / length
