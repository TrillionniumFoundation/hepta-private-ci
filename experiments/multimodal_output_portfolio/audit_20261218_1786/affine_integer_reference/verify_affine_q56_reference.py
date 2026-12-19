"""Independent Decimal/analytic checks; no fitting or source observations."""
import hashlib
import json
import time
from decimal import Decimal, localcontext
from functools import lru_cache
from pathlib import Path
from affine_q56_reference import MAX_ELAPSED_NS, MAX_PARAMETER_RAW, Q32, Q56
from affine_q56_reference import bound_constant_affine_segment, nearest_even


def main():
    start = time.perf_counter()
    root = Path(__file__).resolve().parent
    rates = [0, 1, 16, 1 << 16, Q32 // 2, Q32, 8 * Q32 - 1, 8 * Q32]
    times = [0, 1, 999, 1_000_000, 999_999_999, 1_000_000_000,
             1_000_000_001, 10_000_000_000, MAX_ELAPSED_NS - 1, MAX_ELAPSED_NS]
    pairs = {(n, r) for n in times for r in rates}
    for rate in [1, 2, 4, 8]:
        for k in range(14):
            boundary = (1_000_000_000 << k) // (2 * rate)
            for n in [boundary - 1, boundary, boundary + 1]:
                if 0 <= n <= MAX_ELAPSED_NS:
                    pairs.add((n, rate * Q32))
    vectors = [(n, r, c) for n, r in sorted(pairs)
               for c in [-MAX_PARAMETER_RAW, -1, 0, 1, MAX_PARAMETER_RAW]]
    rejected = [(-1, 0, 0), (MAX_ELAPSED_NS + 1, 0, 0), (1, -1, 0),
                (1, MAX_PARAMETER_RAW + 1, 0), (1, 0, MAX_PARAMETER_RAW + 1),
                (1, 0, -MAX_PARAMETER_RAW - 1), (True, 0, 0), (1, False, 0),
                (1, 0, True), (1.0, 0, 0), (1, '1', 0), (1, 0, None)]
    for args in rejected:
        try:
            bound_constant_affine_segment(*args)
        except ValueError:
            pass
        else:
            raise AssertionError(('invalid input accepted', args))
    for n, expected in [(-5, -2), (-3, -2), (-1, 0), (1, 0), (3, 2), (5, 2)]:
        assert nearest_even(n, 2) == expected
    results = []
    with localcontext() as context:
        context.prec = 200
        s32, s56 = Decimal(Q32), Decimal(Q56)

        @lru_cache(None)
        def independent(n, rate):
            t, delta = Decimal(n) / Decimal(1_000_000_000), Decimal(rate) / s32
            d = (-delta * t).exp()
            return d, t if rate == 0 else (Decimal(1) - d) / delta

        for n, rate, intercept in vectors:
            result = bound_constant_affine_segment(n, rate, intercept)
            d, h = independent(n, rate)
            b = Decimal(intercept) * h / s32
            for key, value in [('discount_bounds_q56', d), ('integral_bounds_q56', h),
                               ('instant_bounds_q56', b)]:
                lo, hi = result[key]
                assert Decimal(lo) / s56 <= value <= Decimal(hi) / s56, (n, rate, intercept, key)
            de = abs(Decimal(result['discount_q32']) / s32 - d)
            be = abs(Decimal(result['instant_q32']) / s32 - b)
            assert de <= Decimal(result['discount_error_q56']) / s56
            assert be <= Decimal(result['instant_error_q56']) / s56
            if n == 0:
                assert result['discount_bounds_q56'] == [Q56, Q56]
                assert result['integral_bounds_q56'] == [0, 0]
            if rate == 0:
                assert result['discount_bounds_q56'] == [Q56, Q56]
            if intercept == 0:
                assert result['instant_bounds_q56'] == [0, 0]
            assert result['subdivisions_log2'] <= 14
            assert result['arithmetic_trace']['max_magnitude_bits'] <= 127
            for xi_raw in [-8 * Q32, -Q32 // 3, 1, 8 * Q32]:
                xi = Decimal(xi_raw) / s32
                represented = result['instant_q32'] + nearest_even(result['discount_q32'] * xi_raw, Q32)
                bound = (Decimal(result['instant_error_q56']) + abs(xi) * Decimal(result['discount_error_q56'])) / s56 + Decimal(1) / (2 * s32)
                assert abs(Decimal(represented) / s32 - (b + d * xi)) <= bound
            result.update(independent_decimal_discount=str(d), independent_decimal_integral=str(h),
                          independent_discount_error=str(de), independent_instant_error=str(be))
            results.append(result)
    sources = {}
    for name in ['affine_q56_reference.py', 'verify_affine_q56_reference.py', 'AFFINE_Q56_INTEGER_BOUNDS_ZH.md']:
        data = (root / name).read_bytes()
        sources[name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    cases = (json.dumps(results, sort_keys=True, indent=2) + '\n').encode()
    (root / 'AFFINE_Q56_CASES.json').write_bytes(cases)
    summary = {'schema': 'hepta.ndu.affine-q56-reference.v1', 'status': 'passed',
               'scope': 'Integer arithmetic on deterministic mathematical fixtures',
               'sources': sources, 'decimal_precision': 200, 'cases': len(results),
               'distinct_time_rate_pairs': len(pairs), 'rejected_invalid_inputs': len(rejected),
               'signed_ties_even_cases': 6, 'one_step_target_checks': 4 * len(results),
               'max_subdivisions_log2': max(x['subdivisions_log2'] for x in results),
               'max_intermediate_magnitude_bits': max(x['arithmetic_trace']['max_magnitude_bits'] for x in results),
               'max_discount_error_bound_q56': max(x['discount_error_q56'] for x in results),
               'max_instant_error_bound_q56': max(x['instant_error_q56'] for x in results),
               'cases_bytes': len(cases), 'cases_sha256': hashlib.sha256(cases).hexdigest(),
               'elapsed_seconds': time.perf_counter() - start, 'actual_clock_or_outcome_used': False,
               'new_training_or_sampling': False, 'rust_or_hia_executed': False,
               'proof_is_separate_from_numeric_checks': True}
    (root / 'AFFINE_Q56_READBACK.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
