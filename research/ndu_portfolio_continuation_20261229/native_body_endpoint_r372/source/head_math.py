"""Exact arithmetic for the frozen-head certificate. No native/provider calls."""
from fractions import Fraction as F
from math import isqrt

PRECISION = 128
BETA = F(1, 8)


def lift_bits(word):
    if not isinstance(word, str) or len(word) != 16 or any(
            c not in "0123456789abcdef" for c in word):
        raise ValueError("canonical binary64 bits required")
    u = int(word, 16)
    sign, exponent, fraction = u >> 63, (u >> 52) & 2047, u & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("nonfinite binary64")
    mantissa = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    value = F(mantissa << power) if power >= 0 else F(mantissa, 1 << -power)
    return -value if sign else value


def lift_f32(word):
    u = int.from_bytes(word, "little")
    sign, exponent, fraction = u >> 31, (u >> 23) & 255, u & ((1 << 23) - 1)
    if len(word) != 4 or exponent == 255:
        raise ValueError("finite binary32 input required")
    mantissa = fraction if exponent == 0 else (1 << 23) + fraction
    power = -149 if exponent == 0 else exponent - 150
    value = F(mantissa << power) if power >= 0 else F(mantissa, 1 << -power)
    return -value if sign else value


def round_binary64(value):
    value = F(value)
    sign = int(value < 0)
    n, d = abs(value.numerator), value.denominator
    if n == 0:
        return "0000000000000000"
    k = n.bit_length() - d.bit_length()
    if ((n < (d << k)) if k >= 0 else ((n << -k) < d)):
        k -= 1
    power = max(k - 52, -1074)
    nn, dd = (n, d << power) if power >= 0 else (n << -power, d)
    m, remainder = divmod(nn, dd)
    if 2 * remainder > dd or (2 * remainder == dd and m % 2):
        m += 1
    if k < -1022:
        if m > 1 << 52:
            raise ArithmeticError("subnormal rounding overflow")
        bits = (sign << 63) | m
    else:
        if m == 1 << 53:
            m >>= 1
            power += 1
        exponent = power + 1075
        if exponent >= 2047:
            raise OverflowError("finite head proposal required")
        if not (1 << 52) <= m < (1 << 53) or exponent <= 0:
            raise ArithmeticError("normal rounding invariant")
        bits = (sign << 63) | (exponent << 52) | (m - (1 << 52))
    return format(bits, "016x")


def multiply_bits(left, right):
    a, b = lift_bits(left), lift_bits(right)
    if a == 0 or b == 0:
        return "8000000000000000" if (int(left, 16) ^ int(right, 16)) >> 63 else "0000000000000000"
    return round_binary64(a*b)


def add_bits(left, right):
    a, b = lift_bits(left), lift_bits(right)
    if a + b == 0:
        return "8000000000000000" if a == b == 0 and int(left, 16) >> 63 and int(right, 16) >> 63 else "0000000000000000"
    return round_binary64(a+b)


def f32_to_f64_bits(word):
    if int.from_bytes(word, "little") == 1 << 31:
        return "8000000000000000"
    return round_binary64(lift_f32(word))


def reciprocal_root_interval(D, work):
    D = F(D)
    if D <= 0:
        raise ValueError("positive radical")
    A, B = (1 << (2 * PRECISION)) * D.denominator, D.numerator
    k = isqrt(A // B)
    if not k*k*B <= A < (k+1)*(k+1)*B:
        raise ArithmeticError("integer root bracket")
    work["integer_root_brackets"] = work.get("integer_root_brackets", 0) + 1
    lo = F(k, 1 << PRECISION)
    hi = lo if k*k*B == A else F(k+1, 1 << PRECISION)
    return lo, hi


def affine(head, features):
    if len(head) != 90 or len(features) != 8:
        raise ValueError("head/feature shape")
    return [head[80+o] + sum((features[j]*head[10*j+o]
            for j in range(8)), F(0)) for o in range(10)]


def moments(logits, payoff, gradients, work):
    if len(logits) != 10 or len(payoff) != 4 or any(not -1 <= u <= 0 for u in payoff):
        raise ValueError("fixed ten-logit/four-payoff contract")
    pairs = []
    for k in range(5):
        a, b = logits[2*k:2*k+2]
        A, B = 1+a*a, 1+b*b
        Z = A+B
        probability = [A/Z, B/Z]
        derivative = [[F(0)]*10 for _ in range(2)]
        if gradients:
            derivative[0][2*k] = 2*a*B/Z**2
            derivative[0][2*k+1] = -2*b*A/Z**2
            derivative[1] = [-x for x in derivative[0]]
        pairs.append((probability, derivative))
    atoms = []
    for y0 in range(2):
        for y1 in range(2):
            q, dq = F(0), [F(0)]*10
            for h in range(2):
                chosen = [(pairs[0], h), (pairs[1+2*h], y0), (pairs[2+2*h], y1)]
                value = F(1)
                for pair, index in chosen:
                    value *= pair[0][index]
                q += value
                if gradients:
                    for j in range(10):
                        dq[j] += value*sum((pair[1][index][j]/pair[0][index]
                                            for pair, index in chosen), F(0))
            atoms.append({"outcome": [y0, y1], "q": q, "dq": dq if gradients else None})
    if sum(a["q"] for a in atoms) != 1 or any(a["q"] <= 0 for a in atoms):
        raise ArithmeticError("strict normalized joint law")
    if gradients and any(sum(a["dq"][j] for a in atoms) != 0 for j in range(10)):
        raise ArithmeticError("normalization derivative")
    mu = sum(a["q"]*u for a, u in zip(atoms, payoff))
    second = sum(a["q"]*u*u for a, u in zip(atoms, payoff))
    variance = second-mu*mu
    if not 0 <= variance <= F(1, 4):
        raise ArithmeticError("true variance range")
    result = {"atoms": atoms, "mu": mu, "second_moment": second, "variance": variance}
    if gradients:
        mu1 = [sum(a["dq"][j]*u for a, u in zip(atoms, payoff)) for j in range(10)]
        v1 = [sum(a["dq"][j]*u*u for a, u in zip(atoms, payoff))-2*mu*mu1[j]
              for j in range(10)]
        result.update(mu_logit_gradient=mu1, variance_logit_gradient=v1)
    work["joint_law_evaluations"] = work.get("joint_law_evaluations", 0)+1
    if gradients:
        work["analytic_gradient_laws"] = work.get("analytic_gradient_laws", 0)+1
    D = 1+variance
    lo, hi = reciprocal_root_interval(D, work)
    result.update(radical_squared=D, inverse_root_interval=[lo, hi],
                  risk_interval=[mu+BETA-BETA*D*hi, mu+BETA-BETA*D*lo])
    return result
