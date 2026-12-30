"""Small exact trajectory controls for the affine-Q24 finite-horizon theorem."""
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import time

Q = 1 << 24
LIMIT = 8 * Q


def mv(matrix, vector):
    return [sum((a * x for a, x in zip(row, vector)), Fraction(0)) for row in matrix]


def ceiling(value):
    value = Fraction(value)
    assert value >= 0
    return (value.numerator + value.denominator - 1) // value.denominator


def raw_map(weights, bias, state):
    size = len(state)
    assert 0 < size <= 64 and len(weights) == len(bias) == size
    assert all(len(row) == size for row in weights)
    assert all(type(x) is int and abs(x) <= LIMIT for row in weights for x in row)
    assert all(type(x) is int and abs(x) <= LIMIT for x in bias + state)
    numerators = [b * Q + sum(w * z for w, z in zip(row, state)) for row, b in zip(weights, bias)]
    assert all(abs(x) < (1 << 127) for x in numerators)
    output = [int(Fraction(x, Q)) for x in numerators]
    assert all(abs(x) <= LIMIT for x in output)
    return output


def error_contract(weights, edited_weights, bias, edited_bias, bound):
    size = len(bound)
    matrix = [[Fraction(abs(x), Q) for x in row] for row in weights]
    beta = [abs(edited_bias[i] - bias[i])
            + sum((Fraction(abs(edited_weights[i][j] - weights[i][j]), Q) * bound[j]
                   for j in range(size)), Fraction(0)) for i in range(size)]
    return matrix, beta


def next_envelope(matrix, beta, envelope):
    assert all(type(x) is int and x >= 0 for x in envelope)
    return [ceiling(x + b) for x, b in zip(mv(matrix, envelope), beta)]


def weighted_norm(values, vector):
    return max(Fraction(abs(x), v) for x, v in zip(values, vector))


def scenario(name, weights, edited_weights, bias, edited_bias, bound, domain, before, after,
             vector, q=Fraction(1, 2), horizon=8):
    dimension = len(bound)
    assert len(vector) == dimension and all(v > 0 for v in vector) and 0 <= q < 1
    domain = [tuple(s) for s in domain]
    assert domain and tuple(before) in domain and tuple(after) in domain
    assert all(len(s) == dimension and all(abs(x) <= h for x, h in zip(s, bound)) for s in domain)
    for state in domain:
        assert tuple(raw_map(weights, bias, list(state))) in domain
        assert tuple(raw_map(edited_weights, edited_bias, list(state))) in domain
    matrix, beta = error_contract(weights, edited_weights, bias, edited_bias, bound)
    assert all(x <= q * v for x, v in zip(mv(matrix, vector), vector))
    envelope = [abs(x-y) for x, y in zip(before, after)]
    initial_norm = weighted_norm(envelope, vector)
    additive_norm = weighted_norm([b+1 for b in beta], vector)
    records = []
    for t in range(horizon+1):
        error = [abs(x-y) for x, y in zip(before, after)]
        relaxed = q**t * initial_norm + (1-q**t) * additive_norm / (1-q)
        assert all(x <= upper for x, upper in zip(error, envelope))
        assert weighted_norm(error, vector) <= weighted_norm(envelope, vector) <= relaxed
        records.append(dict(t=t, reference=before, edited=after, raw_absolute_error=error,
                            integer_envelope=envelope, weighted_error=str(weighted_norm(error, vector)),
                            weighted_envelope=str(weighted_norm(envelope, vector)),
                            relaxed_weighted_bound=str(relaxed)))
        if t == horizon:
            break
        reference_next = raw_map(weights, bias, before)
        edited_next = raw_map(edited_weights, edited_bias, after)
        actual_next = [abs(x-y) for x, y in zip(reference_next, edited_next)]
        one_step = next_envelope(matrix, beta, error)
        assert all(x <= upper for x, upper in zip(actual_next, one_step))
        envelope = next_envelope(matrix, beta, envelope)
        before, after = reference_next, edited_next
    return dict(name=name, raw_weights=weights, edited_raw_weights=edited_weights,
                raw_bias=bias, edited_raw_bias=edited_bias, H=bound, domain=domain,
                M=[[str(x) for x in row] for row in matrix], beta=[str(x) for x in beta],
                positive_vector=vector, q=str(q), horizon=horizon, common_external_forcing="identically zero",
                domain_invariance_checked=True, records=records)


def main():
    began = time.perf_counter()
    cases = [
        scenario("identical_two_cycle_zero_exact_envelope", [[-Q//2]], [[-Q//2]], [1], [1], [1],
                 [(0,), (1,)], [0], [0], [1]),
        scenario("opposite_phases_of_same_two_cycle", [[-Q//2]], [[-Q//2]], [1], [1], [1],
                 [(0,), (1,)], [0], [1], [1]),
        scenario("bias_edit_same_initial_state", [[Q//2]], [[Q//2]], [0], [1], [2],
                 [(0,), (1,), (2,)], [2], [2], [1]),
        scenario("fractional_weight_edit_budget", [[Q//2]], [[Q//4]], [1], [1], [2],
                 [(0,), (1,), (2,)], [2], [2], [1]),
        scenario("two_cell_weighted_norm_and_cross_coupling", [[0,Q//2],[Q//4,0]],
                 [[0,Q//4],[Q//4,0]], [1,1], [1,1], [2,2], list(product(range(3), repeat=2)),
                 [2,2], [2,2], [2,1]),
    ]
    first = cases[0]["records"]
    assert all(r["raw_absolute_error"] == r["integer_envelope"] == [0] for r in first)
    assert [r["reference"] for r in first[:3]] == [[0],[1],[0]]
    assert Fraction(first[1]["relaxed_weighted_bound"]) > 0
    assert all(r["raw_absolute_error"] == [1] for r in cases[1]["records"])
    matrix, beta = [[Fraction(1,2)]], [Fraction(0)]
    decreasing = [[4]]
    for _ in range(3):
        decreasing.append(next_envelope(matrix, beta, decreasing[-1]))
    assert decreasing == [[4],[2],[1],[1]]
    # Isotonicity concerns order of two envelopes, not monotonicity in time.
    for low, high in (([0],[1]), ([1],[4]), ([2],[2])):
        assert all(x <= y for x, y in zip(next_envelope(matrix, beta, low),
                                        next_envelope(matrix, beta, high)))
    result = dict(schema="hepta.affine-q24-finite-horizon-controls.v1",
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), python=platform.python_version(),
        arithmetic="Python integers and exact Fraction; no float state or bound calculation",
        scenarios=cases, scenario_count=len(cases), horizon_each=8,
        envelope_is_not_necessarily_time_nondecreasing=decreasing,
        elapsed_seconds=time.perf_counter()-began, original_12288_controls_repeated=False,
        native_host_or_shared_encoder_execution=False, model_training=False,
        fixed_point_existence_or_uniqueness_claimed=False, universal_proof_from_controls=False)
    Path(__file__).with_name("FINITE_HORIZON_RESULTS.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k != "scenarios"}))


if __name__ == "__main__":
    main()
