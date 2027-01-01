"""Invoked only after the complete primary files and seal are durable."""
from fractions import Fraction
import fraction_reference as oracle

M = 134217728
BETS = (0, 65536, 32768, 16384, 8192, 4096, 2048, 1024,
        512, 256, 128, 64, 32, 16, 8, 4, 2, 1)


def run_reference(inputs, primary_groups, save_group):
    observed = {group['name']: group for group in primary_groups}
    counts = {'normalize_attempts': 0, 'normalize_returns': 0,
              'readout_attempts': 0, 'readout_returns': 0,
              'expected_rejections': 0, 'checks': 0}
    complete = []

    def check(condition, label):
        counts['checks'] += 1
        if not condition:
            raise AssertionError(label)

    def norm(state, a, d):
        counts['normalize_attempts'] += 1
        result = oracle.normalize(state['m'], state['e'], a, d, state['zero'])
        counts['normalize_returns'] += 1
        return result

    def out(state):
        counts['readout_attempts'] += 1
        result = oracle.readout(state['m'], state['e'], state['zero'])
        counts['readout_returns'] += 1
        return result

    def state_only(row):
        return {name: row[name] for name in ('m', 'e', 'zero')}

    def factor(z, r, b):
        return Fraction(1) + Fraction(b, 65536) * Fraction(z-r, 65536+r)

    def compare(old, exact, actual, a, d):
        check(state_only(exact) == actual['after'], 'independent normalized state')
        check(exact['k'] == actual['k'], 'independent normalization shift')
        if not old['zero'] and a > 0:
            local = Fraction(old['m'] * a, d)
            stored_local = Fraction(exact['m']) * Fraction(2) ** exact['k']
            check(local * Fraction(M-1, M) <= stored_local <= local,
                  'independent one-step rounding bounds')

    def group(name, function):
        rows = []
        try:
            function(rows)
            result = {'name': name, 'status': 'passed', 'records': rows,
                      'counts_after': dict(counts)}
        except BaseException as error:
            save_group({'name': name, 'status': 'failed', 'records': rows,
                        'error_type': type(error).__name__, 'error': str(error),
                        'counts_after': dict(counts)})
            raise
        save_group(result)
        complete.append(result)

    def kernel(rows):
        records = observed['generic_normalization']['records']
        check(len(records) == len(inputs['normalizers']), 'kernel roster')
        for case, actual in zip(inputs['normalizers'], records):
            old = state_only(case)
            expected = norm(old, case['a'], case['d'])
            compare(old, expected, actual['trace'], case['a'], case['d'])
            rows.append({'id': case['id'], 'oracle': expected})

    def scores(rows):
        records = iter(observed['reachable_score_factors']['records'])
        number = 0
        for pattern in inputs['score_patterns']:
            for bet in BETS:
                actual = next(records)
                f = factor(pattern['z'], pattern['r'], bet)
                check(Fraction(actual['trace']['a'], actual['trace']['d']) == f,
                      'independent score multiplier')
                old = {'m': M, 'e': -27, 'zero': False}
                expected = norm(old, f.numerator, f.denominator)
                compare(old, expected, actual['trace'], f.numerator, f.denominator)
                rows.append({'pattern': pattern['id'], 'bet': bet,
                             'factor': [f.numerator, f.denominator], 'oracle': expected})
                number += 1
        check(next(records, None) is None and number == 144, 'score roster')

    def readouts(rows):
        records = observed['bounded_readout']['records']
        check(len(records) == len(inputs['readouts']), 'readout roster')
        for case, actual in zip(inputs['readouts'], records):
            expected = out(case)
            check(expected == actual['value'], 'independent readout')
            rows.append({'id': case['id'], 'oracle': expected})

    def mixtures(rows):
        records = observed['conservative_mixture_boundaries']['records']
        check(len(records) == len(inputs['mixtures']), 'mixture roster')
        for case, actual in zip(inputs['mixtures'], records):
            values = [out(state) for state in case['states']]
            target = 18 * 20 * case['trial'] * (case['trial']+1) * 1048576
            check(values == actual['result']['values'], 'mixture component floors')
            check(sum(values) == actual['result']['total'], 'mixture total')
            check(target == actual['result']['threshold'], 'mixture target')
            reached = sum(values) >= target
            check(reached == actual['result']['threshold_reached'], 'mixture decision')
            raw = Fraction(0)
            for state in case['states']:
                if not state['zero']:
                    check(-128 <= state['e'] <= -6, 'fixed aggregate reference exponent cap')
                    raw += Fraction(state['m']) * Fraction(2) ** state['e']
            a = Fraction(target, 1048576)
            check(not reached or raw >= a, 'floor cannot cause false threshold crossing')
            if case['id'] == 'downward_readout_rejects_exact_raw_threshold':
                check(raw == a and not reached and sum(values) == target-1,
                      'conservative readout loss example')
            rows.append({'id': case['id'], 'raw_sum': [raw.numerator, raw.denominator],
                         'floored_sum': sum(values), 'target': target, 'reached': reached})

    def streams(rows):
        records = observed['finite_initialized_streams']['records']
        check(len(records) == len(inputs['streams']), 'stream roster')
        for case, actual in zip(inputs['streams'], records):
            check(case == actual['input'], 'stream frozen input')
            states = [{'m': M, 'e': -27, 'zero': False} for _ in BETS]
            status, used = 'active', 0
            reference_steps = []
            rows.append({'id': case['id'], 'steps': reference_steps})
            for index, score in enumerate(case['scores'], 1):
                if status != 'active':
                    break
                check(index <= len(actual['history']), 'primary prematurely stopped')
                saved = actual['history'][index-1]
                check(saved['n'] == index and saved['score'] == score, 'stream step identity')
                check(len(saved['states']) == 18, 'stream state count')
                new_states = []
                for old, bet, item in zip(states, BETS, saved['states']):
                    f = factor(score, case['r'], bet)
                    check(Fraction(item['a'], item['d']) == f, 'stream factor')
                    expected = norm(old, f.numerator, f.denominator)
                    compare(old, expected, item, f.numerator, f.denominator)
                    new_states.append(state_only(expected))
                states = new_states
                values = [out(state) for state in states]
                target = 18 * 20 * case['trial'] * (case['trial']+1) * 1048576
                reached = sum(values) >= target
                status = ('accepted' if reached else 'budget_exhausted'
                          if index == case['limit'] else 'active')
                check(saved['status'] == status, 'independent first-hit/budget status')
                check(saved['readout']['values'] == values and saved['readout']['total'] == sum(values),
                      'stream floor readout')
                check(saved['readout']['threshold'] == target and
                      saved['readout']['threshold_reached'] == reached, 'stream threshold')
                reference_steps.append({'n': index, 'states': states,
                                        'floored_sum': sum(values), 'status': status})
                used = index
            check(status != 'active' and used == len(actual['history']), 'independent exact stop length')
            check(status == actual['final_status'] and used == actual['consumed'], 'independent final status')
            rows[-1].update({'final_status': status, 'consumed': used})

    def deep(rows):
        records = observed['deep_positive_negative_prefix']['records']
        check(len(records) == inputs['negative_half_prefix_steps']+1, 'deep prefix roster')
        state = {'m': M, 'e': -27, 'zero': False}
        for index in range(inputs['negative_half_prefix_steps']):
            expected = norm(state, 1, 2)
            actual = records[index]
            compare(state, expected, {'after': actual['state'], 'k': actual['k']}, 1, 2)
            state = state_only(expected)
            value = out(state)
            check(value == actual['readout'] and not state['zero'], 'deep positive readout')
            rows.append({'step': index+1, 'oracle': state, 'readout': value})

    def refusals(rows):
        for case in inputs['invalid']:
            if case['kind'] not in ('normalize', 'readout'):
                continue
            args = case['args']
            expected_type = (TypeError if case['id'].startswith('bool_') else
                             OverflowError if case['id'] in ('floor_exhausted', 'upper_overflow')
                             else ValueError)
            try:
                if case['kind'] == 'normalize':
                    norm(args, args['a'], args['d'])
                else:
                    out(args)
            except (TypeError, ValueError, OverflowError) as error:
                check(type(error) is expected_type, 'oracle refusal type')
                counts['expected_rejections'] += 1
                rows.append({'id': case['id'], 'type': type(error).__name__, 'message': str(error)})
            else:
                raise AssertionError('oracle failed to refuse: ' + case['id'])
        check(len(rows) == 15, 'oracle rejection coverage count')

    group('independent_generic_kernel', kernel)
    group('independent_score_factors', scores)
    group('independent_readout', readouts)
    group('independent_mixture', mixtures)
    group('independent_initialized_streams', streams)
    group('independent_deep_positive_prefix', deep)
    group('independent_normalizer_refusals', refusals)
    return {'status': 'passed', 'groups': complete, 'counts': counts,
            'scope': 'Exact arithmetic/control comparison only; no IID/source/owner premise verification',
            'scientific_power_samples': 0}
