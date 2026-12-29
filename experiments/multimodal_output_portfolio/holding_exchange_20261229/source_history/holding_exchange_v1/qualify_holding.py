"""Predeclared exact witnesses; no nonlinear/native/model execution."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time
import traceback

from holding_exchange import (LEGITIMACY, encode, exchange_lower_bound,
                              holding_ticks, residual_excludes_inversion)


SOURCE_SHA = 'e54b7f4e8a6ec0642e66e32b5399935c532369eaa83581d8a14b6c65fb20b838'
CONDITIONS = {name: True for name in LEGITIMACY}


def linear_paths(delta, rho, c, d, before, after, value, prefix):
    def inverse(rhs):
        return rhs / (1 + delta * rho)
    early = inverse(inverse(value - d - after) - d - c - before)
    late = inverse(inverse(value - d - c - before) - d - before)
    for _ in range(prefix):
        early, late = inverse(early), inverse(late)
    return early, late


def expected_rejection(function):
    try:
        function()
    except ValueError:
        return {'rejected': True}
    raise AssertionError('an unestablished premise was accepted')


def base_arguments():
    return dict(delta=F(1), rho=F(1), lambda_=F(0), action_fee=F(1, 4),
                dispatch_fee=F(0), holding_before=F(1), holding_after=F(0),
                continuation_upper=F(0), prefix_steps=0, conditions=CONDITIONS)


def run(output):
    output.mkdir(exist_ok=False)
    start = time.monotonic()
    records, error = [], None

    def record(name, function):
        try:
            details = function()
            records.append({'case': name, 'passed': True, 'details': details})
        except Exception as exc:
            records.append({'case': name, 'passed': False, 'error': repr(exc),
                            'traceback': traceback.format_exc()})
            raise

    try:
        metadata_path = Path(__file__).with_name('FROZEN_CONTRACT_METADATA.json')
        metadata_bytes = metadata_path.read_bytes()
        metadata = json.loads(metadata_bytes)
        assert metadata['source']['sha256'] == SOURCE_SHA
        m = metadata['constants']
        linear_index = 0
        for delta, rho, c, alpha_kind, value, d in itertools.product(
                (F(1, 2), F(1)), (F(1, 2), F(1)), (F(1, 4), F(1, 2)),
                ('below', 'equal', 'above'), (F(-2), F(-1)), (F(0), F(1, 8))):
            alpha = {'below': F(0), 'equal': delta*rho, 'above': delta*rho+F(1, 2)}[alpha_kind]
            before, after, prefix = F(1, 8) + alpha*c, F(1, 8), 3*(linear_index % 2)

            def linear_case():
                observed = exchange_lower_bound(delta, rho, F(0), c, d, before,
                                                  after, value, prefix, CONDITIONS)
                early, late = linear_paths(delta, rho, c, d, before, after, value, prefix)
                assert observed['root_gain_lower'] == early - late
                expected_sign = {'below': -1, 'equal': 0, 'above': 1}[alpha_kind]
                assert (int(early > late) - int(early < late)) == expected_sign
                return {'alpha_kind': alpha_kind, 'early_value': early, 'late_value': late,
                        'exact_gain': early-late, 'bound': observed, 'sharp': True}

            record('linear_exchange_' + str(linear_index), linear_case)
            linear_index += 1
        assert linear_index == 96
        phases = []
        for kind, maximum in zip(m['KINDS'], m['MAX_PROGRESS']):
            for step in range(maximum):
                suffix = ('initialize' if step == 0 else
                          'readout' if kind != 'text' or step % 2 else 'advance')
                action = kind + '.' + suffix
                ticks = sum(a*b for a, b in zip(m['NEXT_COST'][action], m['RESOURCE_PRICE_TICKS']))
                phases.append((action, ticks))
        assert len(phases) == 36
        remaining = sum(ticks for _, ticks in phases)
        assert remaining == 292_340_000
        assert max(ticks for _, ticks in phases) == 112_257_600
        assert min(ticks for _, ticks in phases) == 100
        unit = m['TICKS_PER_CU']
        delta, rho, lam = (F.from_float(m['PROFILE'][key]) for key in ('delta', 'rho', 'lambda_'))
        largest_fee = m['DISPATCH_TICKS'] + 112_257_600 + remaining // 32
        assert largest_fee == 122_393_225
        assert F(largest_fee, unit) < F.from_float(m['PROFILE']['reward_bound'])
        for index, (action, ticks) in enumerate(phases):

            def tick_case():
                first, second = holding_ticks(remaining, remaining-ticks, ticks)
                assert first-second >= ticks // 32 > delta*rho*ticks
                c, d, before, after = (F(ticks, unit), F(m['DISPATCH_TICKS'], unit),
                                       F(first, unit), F(second, unit))
                observed = exchange_lower_bound(delta, rho, lam, c, d, before, after,
                                                  F(0), 34, CONDITIONS)
                early, late = linear_paths(delta, rho, c, d, before, after, F(-1), 34)
                assert early-late == observed['root_gain_lower'] > 0
                return {'action': action, 'incremental_ticks': ticks,
                        'remaining_ticks': remaining, 'holding_before_ticks': first,
                        'holding_after_ticks': second, 'bound': observed,
                        'lambda_zero_worst_case_gain': early-late,
                        'actual_phase_trajectory_or_resource_admission': False}

            record('declared_phase_cost_' + str(index), tick_case)
            remaining -= ticks
        assert remaining == 0
        for flag in LEGITIMACY:
            arguments = base_arguments()
            arguments['conditions'] = {**CONDITIONS, flag: False}
            record('reject_' + flag, lambda: expected_rejection(lambda: exchange_lower_bound(**arguments)))
        arguments = base_arguments()
        arguments['continuation_upper'] = F(1)
        record('reject_positive_domain', lambda: expected_rejection(lambda: exchange_lower_bound(**arguments)))
        arguments = base_arguments()
        arguments['lambda_'] = arguments['rho']
        record('reject_invalid_profile', lambda: expected_rejection(lambda: exchange_lower_bound(**arguments)))
        record('reject_wrong_remaining_cost', lambda: expected_rejection(lambda: holding_ticks(101, 0, 100)))

        def zero_cost_case():
            arguments = base_arguments()
            arguments.update(action_fee=F(0), holding_before=F(0), holding_after=F(0))
            observed = exchange_lower_bound(**arguments)
            assert observed['root_gain_lower'] == 0 and not observed['strict_increase_guaranteed']
            return observed

        record('zero_cost_is_not_strict', zero_cost_case)

        def residual_case():
            before, after = holding_ticks(100, 0, 100)
            observed = exchange_lower_bound(delta, rho, lam, F(100, unit),
                F(m['DISPATCH_TICKS'], unit), F(before, unit), F(after, unit), F(0), 34, CONDITIONS)
            gap_limit = F.from_float(m['POLICY_GAP_CU'])
            assert observed['root_gain_lower'] > 0
            assert not residual_excludes_inversion(gap_limit, observed['root_gain_lower'])
            assert residual_excludes_inversion(F(0), observed['root_gain_lower'])
            return {'gap_limit': gap_limit, 'swap_gain_lower': observed['root_gain_lower'],
                    'old_gap_gate_excludes_every_inversion': False}

        record('strict_exact_gain_does_not_replace_residual_gate', residual_case)
        assert len(records) == 144
    except Exception as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    result = {'schema': 'hepta.holding-exchange-qualification.v1',
              'passed': error is None and len(records) == 144 and all(row['passed'] for row in records),
              'cases': records, 'case_count': len(records), 'expected_cases': 144, 'error': error,
              'elapsed_seconds': time.monotonic()-start, 'model_calls': 0, 'native_calls': 0,
              'training_updates': 0, 'nonlinear_inverse_solves': 0,
              'metadata_sha256': hashlib.sha256(metadata_bytes).hexdigest() if 'metadata_bytes' in locals() else None,
              'scope': 'Exact linear witnesses and conditional fee/arithmetic guards; no actual new policy.'}
    (output/'QUALIFICATION.json').write_text(json.dumps(encode(result), ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'passed': result['passed'], 'cases': len(records), 'error': error is not None}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    raise SystemExit(run(parser.parse_args().output))
