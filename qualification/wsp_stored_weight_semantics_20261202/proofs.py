"""Exact small counterexamples required by the native stored-weight edit contract."""
from fractions import Fraction as F
import hashlib
import json
import sys


def value(word):
    sign = -1 if word & 0x8000 else 1
    exponent = (word >> 7) & 255
    assert exponent < 255
    mantissa = (word & 127) + (128 if exponent else 0)
    power = max(exponent, 1) - 134
    return sign * F(mantissa) * (F(2)**power)


def round_word(number):
    number = F(number)
    sign = 0x8000 if number < 0 else 0
    number = abs(number)
    assert number <= value(0x7F7F)
    lo, hi = 0, 0x7F7F
    while lo < hi:
        mid = (lo + hi) // 2
        if value(mid) < number:
            lo = mid + 1
        else:
            hi = mid
    if value(lo) == number or lo == 0:
        return sign | lo
    lower = lo - 1
    a, b = number - value(lower), value(lo) - number
    chosen = lower if a < b else lo if b < a else (lower if lower % 2 == 0 else lo)
    return sign | chosen


def matmul(left, right):
    assert len(left[0]) == len(right)
    return [[sum((left[i][k]*right[k][j] for k in range(len(right))), F(0))
             for j in range(len(right[0]))] for i in range(len(left))]


def transpose(matrix):
    return [list(row) for row in zip(*matrix)]


def distance(left, right):
    return sum(((x-y)**2 for a,b in zip(left,right) for x,y in zip(a,b)), F(0))


def main():
    # Each half-way tie over all finite positive adjacent BF16 words is exact.
    ties = 0
    for lower in range(0x7F7F):
        middle = (value(lower)+value(lower+1))/2
        expected = lower if lower % 2 == 0 else lower+1
        assert round_word(middle) == expected
        assert (round_word(-middle) & 0x7FFF) == expected
        ties += 2

    base, increment = F(1), F(1,256)
    applied_word = round_word(base+increment)
    reversed_word = round_word(value(applied_word)-increment)
    assert applied_word == 0x3F80 and reversed_word == 0x3F7F
    inverse = {"base_word":"3f80","increment_exact":str(increment),"applied_word":f"{applied_word:04x}",
        "subtract_increment_word":f"{reversed_word:04x}","exact_word_inverse":False}

    u = [F(1),F(257,256)]
    intended = [[a*b for b in u] for a in u]
    rounded = [[value(round_word(x)) for x in row] for row in intended]
    original_det = intended[0][0]*intended[1][1]-intended[0][1]*intended[1][0]
    rounded_det = rounded[0][0]*rounded[1][1]-rounded[0][1]*rounded[1][0]
    assert original_det == 0 and rounded_det == F(1,128)
    rank = {"intended_outer_product":[[str(x) for x in row] for row in intended],
        "rounded_words":[[f"{round_word(x):04x}" for x in row] for row in intended],
        "intended_determinant":str(original_det),"rounded_determinant":str(rounded_det),
        "intended_rank":1,"stored_rank":2}

    A = [[F(1),F(2),F(3)],[F(-1),F(4),F(5)]]
    B = [[F(2),F(3)],[F(-2),F(1)],[F(4),F(-3)]]
    P = [[F(0),F(-1)],[F(1),F(0)]]
    edited_A, edited_B = matmul(P,A),matmul(B,transpose(P))
    effective_base, effective_edit = matmul(B,A),matmul(edited_B,edited_A)
    assert effective_base == effective_edit
    gauge = {"factor_squared_distance":str(distance(A,edited_A)+distance(B,edited_B)),
        "effective_squared_distance":str(distance(effective_base,effective_edit)),
        "signed_permutation_preserves_operator_exactly":True}
    assert F(gauge["factor_squared_distance"]) > 0

    cross = []
    for a,b,da,db in [(F(0),F(0),F(1),F(1)),(F(1),F(1),F(1),F(-1,2))]:
        full = (b+db)*(a+da)-b*a
        first = b*da+db*a
        assert full == first+db*da and full != first
        cross.append({"A":str(a),"B":str(b),"delta_A":str(da),"delta_B":str(db),
                      "full_effective_delta":str(full),"linearized_delta":str(first),
                      "missing_cross_term":str(db*da)})

    # A finite planning counterexample, not an empirical model quality result.
    reward = lambda subset: F(1) if subset == 3 else F(0)
    cost = F(1,8)
    objective = {str(s):str(reward(s)-cost*s.bit_count()) for s in range(4)}
    assert F(objective["1"]) < F(objective["0"]) and F(objective["2"]) < F(objective["0"])
    assert F(objective["3"]) > F(objective["0"])
    result = {"schema":"hepta.stored-weight-semantic-counterexamples.v1","status":"PASS",
        "exact_adjacent_midpoint_controls":ties,"precision":"exact Fraction; BF16 ties-to-even",
        "rounded_subtraction_is_not_inverse":inverse,"rounding_increases_rank":rank,
        "lora_signed_permutation_gauge":gauge,"lora_cross_terms":cross,
        "atomic_planning_counterexample":objective,
        "real_checkpoint_forward_calls":0,"optimizer_steps":0,"empirical_quality_claimed":False}
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
