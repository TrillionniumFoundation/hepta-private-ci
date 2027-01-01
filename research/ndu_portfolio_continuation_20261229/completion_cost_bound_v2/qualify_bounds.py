"""Predeclared exact linear counterexamples and arithmetic boundary checks."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time
import traceback

from bounds import Prefix, combine_audit, generation_gain_lower
from bounds import rational, rational_record, require_comparable, setup_bound


def expect_rejection(function):
    try:
        function()
    except ValueError:
        return
    raise AssertionError('expected a rejected comparison or arithmetic input')


def metadata():
    names = ('input', 'model', 'objective', 'cost_schema', 'state_map', 'legal_action_set')
    values = {name: hashlib.sha256(('synthetic ' + name).encode()).hexdigest() for name in names}
    values.update(initial_generation_budget=(20, 171, 19536), horizon=36,
                  common_setup_fee_ticks=10_000_000, prefix_profile=(1., .02, .005),
                  setup_admitted=True, setup_completed=True, generation_completed=True,
                  feasible_in_common_generation_graph=True)
    return values


def qualify(rows):
    def record(name, check):
        try:
            details = check()
        except BaseException as error:
            rows.append({'case': name, 'passed': False, 'error': repr(error)})
            raise
        rows.append({'case': name, 'passed': True, 'details': details})

    grid = itertools.product((F(1, 2), F(1)), (F(1, 2), F(1)),
                             (F(-2), F(-1)), (F(0), F(1, 4)),
                             (F(0), F(1, 8)), (0, 1))
    for index, (delta, rho, vb, loss, flat, work) in enumerate(grid):
        def linear(delta=delta, rho=rho, vb=vb, loss=loss, flat=flat, work=work):
            # Independent exact scalar equation (1 + delta*rho) J = V - delta*fee.
            jp = (vb - loss - delta * (flat + F(work, 8))) / (1 + delta * rho)
            jb = (vb - delta * flat) / (1 + delta * rho)
            bound = setup_bound(Prefix(delta, rho, 0), loss, work, 1, 8)
            assert jb - jp == bound['loss_upper']
            assert combine_audit(bound, (jp, jp), (jb, jb))['advantage_lower'] == jp - jb
            return {'exact_loss': rational_record(jb - jp), 'sharp': True}
        record('linear_sharp_' + str(index), linear)

    prefix = Prefix(1, 1, 0)
    zero = setup_bound(prefix, 0, 0, 1, 8)

    def paid_optimal():
        jp, jb = F(-9, 16), F(-1, 2)
        bound = setup_bound(prefix, 0, 1, 1, 8)
        assert jp - jb == bound['advantage_lower'] < 0
        return {'optimal_generation_still_loses': rational_record(jp - jb)}
    record('paid_optimal_can_lose', paid_optimal)

    def different_actions():
        a, b = metadata(), metadata()
        b['legal_action_set'] = hashlib.sha256(b'larger action set').hexdigest()
        expect_rejection(lambda: require_comparable(a, b))
        assert F(-1, 2) < zero['advantage_lower']
        return {'outside_assumptions_counterexample': rational_record(F(-1, 2))}
    record('different_actions_counterexample', different_actions)

    for key, replacement in (
            ('initial_generation_budget', (21, 171, 19536)),
            ('setup_admitted', False), ('setup_completed', False),
            ('generation_completed', False), ('feasible_in_common_generation_graph', False),
            ('objective', hashlib.sha256(b'changed objective').hexdigest())):
        def rejected(key=key, replacement=replacement):
            a, b = metadata(), metadata(); b[key] = replacement
            expect_rejection(lambda: require_comparable(a, b))
            return {'rejected_field': key}
        record('reject_' + key, rejected)

    def actual_gap():
        gap = rational(1e-8)
        assert gap > F(1, 100_000_000)
        cap = F(1, 1000) + gap
        upper = F('0.001000010000000001')
        assert cap <= upper
        return {'exact_cap': rational_record(cap), 'decimal_rational_upper': rational_record(upper)}
    record('binary64_gap_and_exact_cap', actual_gap)

    def actual_profile():
        p = Prefix(1., .02, .005)
        independent = 1 / (1 + F.from_float(.02) - F.from_float(.005))
        assert p.inverse_lipschitz == independent < 1
        require_comparable(metadata(), metadata())
        return {'actual_binary64_C': rational_record(independent)}
    record('actual_binary64_profile', actual_profile)

    def wide_audit():
        bound = setup_bound(prefix, F(1, 50), 0, 1, 8)
        interval = (F(-11, 10), F(-9, 10))
        result = combine_audit(bound, interval, interval)
        assert interval[1] - interval[0] > bound['loss_upper']
        assert result['advantage_lower'] == F(-1, 100)
        return {'wide_audit_is_consistent': True}
    record('wide_audit_is_not_a_failure', wide_audit)

    def inconsistent():
        expect_rejection(lambda: combine_audit(zero, (-2, -2), (-1, -1)))
        return {'inconsistency_rejected': True}
    record('inconsistent_bounds_rejected', inconsistent)

    def positive_audit():
        result = combine_audit(zero, (F(-1, 2), F(-2, 5)), (-1, F(-9, 10)))
        assert result['advantage_lower'] == F(2, 5)
        assert result['conditional_lower_bound_is_positive']
        return {'positive_lower': rational_record(result['advantage_lower'])}
    record('positive_audit_bound', positive_audit)

    def model_error():
        bound = setup_bound(prefix, 0, 0, 1, 8, F(1, 4), F(1, 8))
        result = combine_audit(bound, (-1, -1), (-1, -1), audit_is_generation_model=True)
        assert result['advantage_lower'] == F(-3, 16)
        assert result['advantage_upper'] == F(3, 16)
        return {'error_allowance': rational_record(bound['audit_model_error_allowance'])}
    record('model_audit_requires_error_expansion', model_error)

    def gain_sign():
        for advantage in (F(-1, 4), F(1, 8), F(1, 2)):
            actual = (advantage - F(1, 8)) / 2
            assert generation_gain_lower(prefix, advantage, F(1, 8)) == actual
        return {'negative_zero_positive_checked': True}
    record('common_prefix_sign_threshold', gain_sign)

    def malformed():
        checks = [lambda: rational(float('nan')), lambda: rational(True),
                  lambda: Prefix(0, 1, 0), lambda: Prefix(1, 0, 0),
                  lambda: setup_bound(prefix, -1, 0, 1, 8),
                  lambda: setup_bound(prefix, 0, True, 1, 8),
                  lambda: setup_bound(prefix, 0, 1, -1, 8),
                  lambda: setup_bound(prefix, 0, 1, 1, 0),
                  lambda: combine_audit(zero, (-1, -2), (-1, -1)),
                  lambda: generation_gain_lower(prefix, 1, -1)]
        for check in checks: expect_rejection(check)
        return {'rejected_inputs': len(checks)}
    record('malformed_inputs', malformed)
    assert len(rows) == 80


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--output', required=True)
    args = parser.parse_args(); output = Path(args.output); output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter(); rows = []; passed = False; error = None
    try:
        qualify(rows); passed = True
    except BaseException:
        error = traceback.format_exc()
        (output / 'failure.txt').write_text(error)
    report = {'schema': 'hepta.setup-bound-qualification.v1', 'passed': passed,
              'cases': rows, 'case_count': len(rows), 'expected_cases': 80,
              'elapsed_seconds': time.perf_counter() - start, 'error': error,
              'native_invocations': 0, 'model_calls': 0, 'training_updates': 0}
    (output / 'QUALIFICATION.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps({k: report[k] for k in ('passed', 'case_count', 'elapsed_seconds')}))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
