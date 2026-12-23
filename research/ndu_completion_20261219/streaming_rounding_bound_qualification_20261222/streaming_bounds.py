"""Fixed 160-bit upward aggregation of the two declared nonnegative row bounds."""
from fractions import Fraction

BITS = 160
SCALE = 1 << BITS
FACTOR = Fraction(728, 5)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def keys(values):
    need(type(values) is tuple and 1 <= len(values) <= 512, "declared_row_domain")
    need(all(type(k) is int and k >= 0 for k in values) and len(set(values)) == len(values),
         "unique_declared_row_keys")
    return set(values)


def upward(value):
    need(type(value) is Fraction and value >= 0, "nonnegative_exact_bound")
    return (SCALE * value.numerator + value.denominator - 1) // value.denominator


def aggregate(rows, expected_keys):
    expected = keys(expected_keys)
    seen, error_sum, q_sum, divisions, input_bits = set(), 0, 0, 0, 0
    for row in rows:
        need(type(row) is tuple and len(row) == 3, "row_layout")
        key, deviation, pair = row
        need(type(key) is int and key in expected and key not in seen, "row_identity")
        need(type(pair) is tuple and len(pair) == 2, "both_endpoint_bounds")
        need(all(type(v) is Fraction and v >= 0 for v in (deviation, *pair)), "row_bound_domain")
        input_bits = max(input_bits, *(max(v.numerator.bit_length(), v.denominator.bit_length())
                                      for v in (deviation, *pair)))
        error_sum += upward(FACTOR * deviation)
        q_sum += upward(pair[0] + pair[1])
        divisions += 2
        seen.add(key)
    need(seen == expected, "complete_declared_rows")
    return dict(keys=tuple(sorted(seen)), count=len(seen), error_sum=error_sum, q_sum=q_sum,
                upward_divisions=divisions, input_max_bits=input_bits,
                accumulator_max_bits=max(error_sum.bit_length(), q_sum.bit_length()))


def merge(parts, expected_keys):
    expected = keys(expected_keys)
    seen, error_sum, q_sum, divisions, input_bits = set(), 0, 0, 0, 0
    for part in parts:
        local = keys(part["keys"])
        need(not seen.intersection(local) and local <= expected and part["count"] == len(local),
             "disjoint_declared_chunks")
        need(all(type(part[k]) is int and part[k] >= 0 for k in
                 ("error_sum", "q_sum", "upward_divisions", "input_max_bits")), "chunk_integer_domain")
        need(part["upward_divisions"] == 2 * part["count"], "chunk_work_contract")
        seen.update(local)
        error_sum += part["error_sum"]
        q_sum += part["q_sum"]
        divisions += part["upward_divisions"]
        input_bits = max(input_bits, part["input_max_bits"])
    need(seen == expected, "complete_chunk_union")
    return dict(keys=tuple(sorted(seen)), count=len(seen), error_sum=error_sum, q_sum=q_sum,
                upward_divisions=divisions, input_max_bits=input_bits,
                accumulator_max_bits=max(error_sum.bit_length(), q_sum.bit_length()))


def values(summary, lower_bound):
    need(type(lower_bound) is Fraction and 1 <= summary["count"] <= 512, "summary_value_domain")
    denominator = summary["count"] * SCALE
    error = Fraction(summary["error_sum"], denominator)
    qbound = Fraction(summary["q_sum"], denominator)
    return dict(error=error, qbound=qbound, transferred=lower_bound - error - qbound)
