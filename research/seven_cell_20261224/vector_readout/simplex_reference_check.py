"""Exact synthetic reference for an affine simplex profile; no native execution."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

Q = 1 << 24


def allocate(raw, q=Q):
    if type(q) is not int or q < 1 or not 1 <= len(raw) <= 16:
        raise ValueError("shape or scale")
    if any(type(a) is not int or a < 0 for a in raw) or sum(raw) != q * q:
        raise ValueError("nonnegative integer accumulators with exact total Q squared required")
    out = [a // q for a in raw]
    order = sorted(range(len(raw)), key=lambda j: (-(raw[j] % q), j))
    for j in order[:q - sum(out)]:
        out[j] += 1
    return out


def validate_model(weights, q=Q):
    if not 1 <= len(weights) <= 16:
        raise ValueError("heads")
    d = len(weights[0]) - 1
    if not 1 <= d <= 64 or any(len(w) != d + 1 for w in weights):
        raise ValueError("features")
    if any(type(v) is not int for w in weights for v in w):
        raise ValueError("integer coefficients")
    if any(w[-1] < sum(abs(v) for v in w[:-1]) for w in weights):
        raise ValueError("row nonnegativity")
    if sum(w[-1] for w in weights) != q:
        raise ValueError("bias mass")
    if any(sum(w[k] for w in weights) != 0 for k in range(d)):
        raise ValueError("column balance")
    return d


def accumulators(weights, row, q=Q):
    out = []
    for w in weights:
        current = q * w[-1]
        for coefficient, value in zip(w[:-1], row, strict=True):
            current += coefficient * value
            assert 0 <= current <= q * q
        out.append(current)
    assert sum(out) == q * q
    return out


def scores_into(weights, rows, output, q=Q):
    """Reference preflight, not proof of any native implementation."""
    d, h = validate_model(weights, q), len(weights)
    if len(rows) > 1024 or any(len(row) != d for row in rows):
        raise ValueError("rows")
    if any(type(x) is not int or abs(x) > q for row in rows for x in row):
        raise ValueError("input domain")
    if type(output) is not list or len(output) < len(rows) * h:
        raise ValueError("output capacity")
    for i, row in enumerate(rows):
        output[i * h:(i + 1) * h] = allocate(accumulators(weights, row, q), q)


def flow_quantize(bias, coefficients, q=Q):
    """Feasible constructive quantization, not a constrained training optimizer."""
    h, d = len(bias), len(coefficients[0])
    if sum(bias) != 1 or any(
        b < sum(abs(v) for v in w) for b, w in zip(bias, coefficients, strict=True)
    ) or any(sum(w[k] for w in coefficients) != 0 for k in range(d)):
        raise ValueError("real box feasibility")
    result = [[0] * d for _ in range(h)]
    for k in range(d):
        pos = [[j, w[k]] for j, w in enumerate(coefficients) if w[k] > 0]
        neg = [[j, -w[k]] for j, w in enumerate(coefficients) if w[k] < 0]
        a = b = 0
        while a < len(pos) and b < len(neg):
            flow = min(pos[a][1], neg[b][1])
            scaled = q * flow
            amount = scaled.numerator // scaled.denominator
            result[pos[a][0]][k] += amount
            result[neg[b][0]][k] -= amount
            pos[a][1] -= flow
            neg[b][1] -= flow
            a += pos[a][1] == 0
            b += neg[b][1] == 0
        assert a == len(pos) and b == len(neg)
    scaled = [b * q for b in bias]
    rounded = [v.numerator // v.denominator for v in scaled]
    order = sorted(range(h), key=lambda j: (-(scaled[j] - rounded[j]), j))
    for j in order[:q - sum(rounded)]:
        rounded[j] += 1
    model = [row + [b] for row, b in zip(result, rounded, strict=True)]
    validate_model(model, q)
    return model


def nearest_even(value):
    quotient, remainder = divmod(value.numerator, value.denominator)
    return quotient + int(2 * remainder > value.denominator or (
        2 * remainder == value.denominator and quotient % 2 == 1
    ))


def compositions(total, parts):
    if parts == 1:
        yield (total,)
    else:
        for first in range(total + 1):
            for tail in compositions(total - first, parts - 1):
                yield (first,) + tail


def errors(output, raw, q):
    return [abs(y * q - a) for y, a in zip(output, raw, strict=True)]


def run():
    q, h, cases = 4, 3, 0
    choices = list(compositions(q, h))
    for raw in compositions(q * q, h):
        answer = allocate(raw, q)
        error = errors(answer, raw, q)
        missing = q - sum(a // q for a in raw)
        assert sum(answer) == q and min(answer) >= 0 and max(answer) <= q
        assert max(error) < q
        assert F(max(error), q * q) <= F(h - 1, h * q)
        assert F(sum(error), q * q) <= F(2 * missing * (h - missing), h * q)
        alternatives = [errors(c, raw, q) for c in choices]
        assert sum(error) == min(sum(e) for e in alternatives)
        assert sum(e * e for e in error) == min(sum(v * v for v in e) for e in alternatives)
        cases += 1
    assert allocate([6, 6, 4], 4) == [2, 1, 1]
    assert allocate([Q * Q]) == [Q]
    assert allocate([Q * Q, 0, 0]) == [Q, 0, 0]

    raw = [Q * Q // 16 + Q // 2] * 8 + [Q * Q // 16 - Q // 2] * 8
    answer = allocate(raw)
    sharp = F(sum(errors(answer, raw, Q)), Q * Q)
    assert sharp == F(16, 2 * Q)
    assert answer[:8] == [Q // 16 + 1] * 8
    assert answer[8:] == [Q // 16 - 1] * 8
    raw_tie = [Q // 16] * 15 + [(Q - 1) * Q + Q // 16]
    tie_answer = allocate(raw_tie)
    sharp_inf = F(max(errors(tie_answer, raw_tie, Q)), Q * Q)
    assert sharp_inf == F(15, 16 * Q) and tie_answer[0] == 1

    bias = [F(2, 5 * Q), F(2, 5 * Q), 1 - F(4, 5 * Q)]
    independent = [nearest_even(b * Q) for b in bias]
    assert independent == [0, 0, Q - 1]
    bias2 = [F(149, 100 * Q), 1 - F(149, 100 * Q)]
    coef2 = [[F(149, 200 * Q)] * 2, [-F(149, 200 * Q)] * 2]
    bad = [[nearest_even(v * Q) for v in w] + [nearest_even(b * Q)]
           for w, b in zip(coef2, bias2, strict=True)]
    bad_raw = Q * bad[0][-1] + sum(w * -Q for w in bad[0][:-1])
    assert bad_raw == -Q
    try:
        validate_model(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("infeasible independent rounding admitted")

    real_bias = [F(1, 3)] * 3
    real_w = [[F(1, 7), F(0)], [-F(1, 7), F(1, 11)], [F(0), -F(1, 11)]]
    model = flow_quantize(real_bias, real_w)
    rows = [list(row) for row in product([-Q, Q], repeat=2)] + [[0, 0], [Q // 3, -Q // 7]]
    output = [-99] * (len(rows) * 3 + 2)
    scores_into(model, rows, output)
    assert output[-2:] == [-99, -99]
    for i, row in enumerate(rows):
        for j in range(3):
            target = real_bias[j] + sum(real_w[j][k] * F(row[k], Q) for k in range(2))
            error = abs(F(model[j][-1], Q) - real_bias[j])
            error += sum(abs(F(model[j][k], Q) - real_w[j][k]) for k in range(2))
            assert abs(F(output[3 * i + j], Q) - target) < F(1, Q) + error
    validate_model(flow_quantize(bias2, coef2))
    sentinel = [71] * 6
    original = sentinel[:]
    bad_model = [w[:] for w in model]
    bad_model[-1][-1] += 1
    for candidate, inputs in [(model, [[0, 0], [0, Q + 1]]), (bad_model, [[0, 0]])]:
        try:
            scores_into(candidate, inputs, sentinel)
        except ValueError:
            assert sentinel == original
        else:
            raise AssertionError("invalid batch not rejected")

    return {
        "schema": "hepta.research.simplex-affine.reference.v1",
        "scope": "Exact synthetic arithmetic; no native HIA, real data, scoring or training.",
        "q24": Q,
        "small_lattice": {"q": q, "heads": h, "accumulator_cases": cases,
                          "candidate_outputs_per_case": len(choices),
                          "global_l1_l2_optimum_verified": True},
        "q24_sharp_l1": {"heads": 16, "value": str(sharp), "bound_attained": True},
        "q24_sharp_linf": {"heads": 16, "value": str(sharp_inf), "bound_attained": True},
        "independent_bias_rounding": {"sum": sum(independent), "required": Q},
        "independent_weight_rounding": {"negative_accumulator": bad_raw, "rejected": True},
        "joint_quantization": {"weights": model, "corners_and_interior_rows": len(rows), "valid": True},
        "reference_preflight": {"late_input_rejected_without_write": True,
                                "late_parameter_rejected_without_write": True,
                                "success_tail_unchanged": True},
        "limitations": ["No native atomicity test", "No statistical quality claim",
                        "No HCSN state-space or constrained-training equivalence"],
    }


if __name__ == "__main__":
    result = run()
    result["source_sha256"] = sha256(Path(__file__).read_bytes()).hexdigest()
    text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_text(text)
    print(text, end="")
