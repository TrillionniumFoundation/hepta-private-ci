"""Fixed exact-arithmetic witnesses and exhaustive old-graph exchange checks."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time
import traceback

from exchange_core import LEGITIMACY, encode, exchange_lower_bound, residual_excludes_inversion
from graph_checks import check_graph
from holding_profile import (EXPECTED_SOURCE_SHA, compile_profile, margin_requirement,
                             phase_weight)


CONDITIONS = {name: True for name in LEGITIMACY}
EXPECTED_WEIGHTS = {'text.initialize': 2245409, 'text.advance': 55025, 'text.readout': 259,
                    'image.initialize': 585185, 'image.readout': 143265,
                    'speech.initialize': 1458977, 'speech.readout': 593697}


def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def linear_paths(delta, rho, c, d, before, after, value, prefix):
    def inverse(rhs):
        return rhs / (1 + delta*rho)
    early = inverse(inverse(value-d-after)-d-c-before)
    late = inverse(inverse(value-d-c-before)-d-before)
    for _ in range(prefix):
        early, late = inverse(early), inverse(late)
    return early, late


def expected_rejection(function):
    try:
        function()
    except ValueError:
        return dict(rejected=True)
    raise AssertionError('an unestablished premise was accepted')


def base_arguments():
    return dict(delta=F(1), rho=F(1), lambda_=F(0), action_fee=F(1, 4),
                dispatch_fee=F(0), holding_before=F(1), holding_after=F(0),
                continuation_upper=F(0), prefix_steps=0, conditions=CONDITIONS)


def run(output):
    output.mkdir(exist_ok=False)
    start, records, gain_table, error = time.monotonic(), [], {}, None

    def record(name, function):
        try:
            records.append(dict(case=name, passed=True, details=function()))
        except Exception as exc:
            records.append(dict(case=name, passed=False, error=repr(exc), traceback=traceback.format_exc()))
            raise

    try:
        root = Path(__file__).parent
        assert identity(root/'frozen_contract.py')['sha256'] == EXPECTED_SOURCE_SHA
        metadata = json.loads((root/'FROZEN_CONTRACT_METADATA.json').read_bytes())
        profile = compile_profile(metadata)
        index = 0
        for delta, rho, ticks, margin, value, dispatch in itertools.product(
                (F(1, 2), F(1)), (F(1, 2), F(1)), (1, 100, 10001),
                (1, 256), (F(-2), F(-1)), (F(0), F(1, 8))):
            weight = phase_weight(ticks, delta, rho, margin)
            c, before, after = F(ticks, profile['scale']), F(1, 8)+F(weight, profile['scale']), F(1, 8)
            prefix = 3*(index % 2)

            def linear_case():
                bound = exchange_lower_bound(delta, rho, F(0), c, dispatch, before,
                    after, value, prefix, CONDITIONS)
                early, late = linear_paths(delta, rho, c, dispatch, before, after, value, prefix)
                assert early-late == bound['root_gain_lower'] > 0
                return dict(delta=delta, rho=rho, cost_ticks=ticks, margin_ticks=margin,
                    early_value=early, late_value=late, gain=early-late, bound=bound, sharp=True)

            record('linear_exchange_' + str(index), linear_case)
            index += 1
        assert index == 96
        unique, multiplicities = {}, {}
        for kind in profile['kinds']:
            for action, cost, weight in zip(profile['actions'][kind], profile['costs'][kind], profile['weights'][kind]):
                if action in unique:
                    assert unique[action] == (cost, weight)
                unique[action] = (cost, weight)
                multiplicities[action] = multiplicities.get(action, 0)+1
        assert set(unique) == set(EXPECTED_WEIGHTS)
        delta, rho = profile['parameters']['delta'], profile['parameters']['rho']
        for action, (cost, weight) in sorted(unique.items()):

            def weight_case():
                ceiling = weight-256
                assert ceiling-1 < delta*rho*cost <= ceiling
                assert weight == EXPECTED_WEIGHTS[action]
                assert weight-delta*rho*cost >= 256
                return dict(action=action, incremental_ticks=cost, weight_ticks=weight,
                            multiplicity=multiplicities[action], strict_margin_ticks=weight-delta*rho*cost)

            record('phase_weight_' + action, weight_case)

        def profile_case():
            assert 1+rho < F(41, 40)
            assert profile['scale']*profile['loss_upper'] < 101
            assert 2*41**36 < 5*40**36
            assert profile['margin_requirement'] < F(505, 2) < 256
            assert profile['initial_holding_ticks'] == 5856052
            assert profile['maximum_fee_ticks'] == 119113652
            assert F(profile['maximum_fee_ticks'], profile['scale']) < profile['parameters']['reward_bound']
            return dict(profile=profile, full_declared_phase_count=sum(multiplicities.values()),
                        full_phase_list_is_not_an_admitted_actual_trajectory=True)

        record('target_profile_margin_and_fee_domain', profile_case)
        for budget in (1_000_000, 1_300_000, 1_610_000):
            record('exhaustive_old_graph_' + str(budget), lambda: check_graph(profile, budget, output, gain_table))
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

        def weak_margin_case():
            early, late = linear_paths(F(1), F(1), F(1, 4), F(0), F(1, 4), F(0), F(-1), 0)
            assert early == late
            return dict(margin_ticks=0, early_value=early, late_value=late,
                        exact_optimality_does_not_exclude_the_wait=True)

        record('zero_margin_can_leave_an_exact_tie', weak_margin_case)

        def old_tolerance_case():
            early, late = linear_paths(delta, rho, F(100, profile['scale']),
                F(profile['dispatch'], profile['scale']), F(3, profile['scale']), F(0), F(-1), 34)
            assert 0 < early-late < profile['loss_upper']
            assert not residual_excludes_inversion(profile['loss_upper'], early-late)
            return dict(counterexample_lambda=0, policy_class='two fixed orderings in a synthetic linear member',
                        early_value=early, late_value=late, delayed_policy_loss=early-late,
                        allowed_loss=profile['loss_upper'], delayed_policy_is_epsilon_optimal=True,
                        is_actual_nonlinear_completion_result=False)

        record('small_strict_gain_does_not_exclude_epsilon_optimal_delay', old_tolerance_case)
        record('reject_insufficient_margin', lambda: expected_rejection(lambda: margin_requirement(
            delta, rho, profile['loss_upper'], profile['horizon'], profile['scale'], 1)))
        record('reject_negative_action_ticks', lambda: expected_rejection(lambda: phase_weight(-1, delta, rho)))
        assert len(records) == 120
    except Exception as exc:
        error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    gain_path = output/'GAIN_TABLE.json'
    gain_path.write_text(json.dumps(encode(gain_table), ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    result = dict(schema='hepta.holding-exchange-qualification.v2',
        passed=error is None and len(records)==120 and all(row['passed'] for row in records),
        cases=records, case_count=len(records), expected_cases=120, error=error,
        gain_table=dict(file=gain_path.name, **identity(gain_path)),
        elapsed_seconds=time.monotonic()-start, model_calls=0, native_calls=0,
        training_updates=0, nonlinear_inverse_solves=0, old_contract_metadata_evaluation=True,
        scope='Exact arithmetic and all adjacent exchanges in the three unchanged metadata graphs; no new deployed policy.')
    (output/'QUALIFICATION.json').write_text(json.dumps(encode(result), ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(passed=result['passed'], cases=len(records), error=error is not None)))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    raise SystemExit(run(parser.parse_args().output))
