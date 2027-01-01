"""Frozen finite integer controls. No Fraction or independent oracle imports."""
from dyadic_core import (BETS, EMIN, INITIAL, I64_MAX, M0, NMAX, Q, Candidate,
                         Refusal, Wealth, Work, budget_can_update, mixture_readout,
                         normalize, readout, score_factor, threshold)


class PrimaryFailure(RuntimeError):
    pass


def wealth(row):
    return Wealth(row['m'], row['e'], row.get('zero', False))


class Group:
    def __init__(self, name):
        self.name = name
        self.records = []
        self.checks = 0
        self.current = None

    def check(self, condition, label):
        self.checks += 1
        if not condition:
            raise PrimaryFailure(label)

    def refusal(self, function, code):
        try:
            function()
        except Refusal as error:
            self.check(error.code == code, 'wrong refusal: ' + error.code + ' expected ' + code)
            return {'refusal': error.code}
        raise PrimaryFailure('expected refusal absent: ' + code)


def run_primary(inputs, save_group):
    work = Work()
    groups = []

    def run(name, function):
        group = Group(name)
        try:
            function(group)
            result = {'name': name, 'status': 'passed', 'checks': group.checks,
                      'records': group.records, 'work_after': work.snapshot()}
        except BaseException as error:
            result = {'name': name, 'status': 'failed', 'checks': group.checks,
                      'current': group.current, 'records': group.records,
                      'error_type': type(error).__name__, 'error': str(error),
                      'work_after': work.snapshot()}
            save_group(result)
            raise
        save_group(result)
        groups.append(result)

    def kernel_cases(group):
        for row in inputs['normalizers']:
            group.current = row['id']
            result, trace = normalize(wealth(row), row['a'], row['d'], work)
            group.check(trace['k'] == row['expected_k'], 'kernel shift')
            group.check(result.zero or M0 <= result.m < 2*M0, 'kernel normal range')
            group.records.append({'id': row['id'], 'input': row, 'trace': trace})

    def score_cases(group):
        for pattern in inputs['score_patterns']:
            for bet in BETS:
                group.current = [pattern['id'], bet]
                a, d = score_factor(pattern['z'], pattern['r'], bet, work)
                result, trace = normalize(INITIAL, a, d, work)
                group.check(trace['k'] is None or trace['k'] >= -17, 'reachable shift')
                group.check(bet != 0 or result == INITIAL, 'constant account')
                if pattern['id'] == 'reachable_k_minus17' and bet == 65536:
                    group.check(trace['k'] == -17, 'production lower shift')
                group.records.append({'pattern': pattern, 'bet': bet, 'trace': trace})

    def read_cases(group):
        for row in inputs['readouts']:
            group.current = row['id']
            state = wealth(row)
            value = readout(state, work)
            group.check(value == row['expected'], 'readout value')
            group.check(state == wealth(row), 'readout changed input')
            group.records.append({'id': row['id'], 'input': row, 'value': value})

    def mixture_cases(group):
        for row in inputs['mixtures']:
            group.current = row['id']
            result = mixture_readout(tuple(wealth(x) for x in row['states']), row['trial'], work)
            group.check(result['threshold_reached'] == row['expected'], 'mixture boundary')
            group.records.append({'id': row['id'], 'input': row, 'result': result,
                                  'scope': 'Synthetic aggregate boundary; no owner/history assertion'})

    def stream_cases(group):
        for row in inputs['streams']:
            group.current = row['id']
            stream = Candidate(row['trial'], row['r'], row['limit'], work)
            history = []
            group.records.append({'id': row['id'], 'input': row, 'history': history})
            for score in row['scores']:
                if stream.status != 'active':
                    break
                history.append(stream.update(score, stream.n+1))
            group.check(stream.status == row['expected_status'], 'stream expected stop')
            before = (stream.n, stream.states, stream.status)
            refused = group.refusal(lambda: stream.update(0, stream.n+1), 'stopped')
            group.check((stream.n, stream.states, stream.status) == before, 'stop state altered')
            group.records[-1].update({'final_status': stream.status,
                                      'consumed': stream.n, 'unconsumed': len(row['scores'])-stream.n,
                                      'after_stop_attempt': refused})

    def deep_prefix(group):
        state = INITIAL
        for i in range(inputs['negative_half_prefix_steps']):
            group.current = i+1
            a, d = score_factor(-Q, 0, Q//2, work)
            state, trace = normalize(state, a, d, work)
            value = readout(state, work)
            group.check(state == Wealth(M0, -27-(i+1)), 'negative half exact state')
            group.check(not state.zero, 'artificial zero')
            if i+1 >= 21:
                group.check(value == 0, 'sub-readout should be zero')
            group.records.append({'step': i+1, 'state': state.row(), 'k': trace['k'], 'readout': value})
        group.check(group.records[48]['state']['e'] == -76, 'negative49 state')
        group.records.append({'historical_comparison_scope':
                              'New normalized run only; old Q16/37/3880 originals not executed or requalified',
                              'old_absolute_Q16_exact_power_floor_at49': 0,
                              'new_state_at49': group.records[48]['state']})

    def invalid_cases(group):
        def invoke(row):
            args = row['args']
            if row['kind'] == 'normalize':
                return normalize(wealth(args), args['a'], args['d'], work)
            if row['kind'] == 'factor':
                return score_factor(args['z'], args['r'], args['b'], work)
            if row['kind'] == 'readout':
                return readout(wealth(args), work)
            if row['kind'] == 'budget':
                return budget_can_update(args['n'], args['limit'])
            if row['kind'] == 'threshold':
                return threshold(args['trial'], work)
            if row['kind'] == 'mixture':
                return mixture_readout(tuple(wealth(x) for x in args['states']), args['trial'], work)
            raise PrimaryFailure('unknown fixed invalid kind')
        for row in inputs['invalid']:
            group.current = row['id']
            result = group.refusal(lambda row=row: invoke(row), row['expected_code'])
            group.records.append({'input': row, **result})

    def lifecycle(group):
        stream = Candidate(1, 0, 2, work)
        before = stream.states
        first = group.refusal(lambda: stream.update(0, 2), 'sequence')
        group.check(stream.status == 'invalid' and stream.n == 0 and stream.states == before,
                    'bad sequence must stop without committing wealth')
        second = group.refusal(lambda: stream.update(0, 1), 'stopped')
        group.records.append({'id': 'sequence_is_terminal', 'first': first, 'retry': second})
        stream = Candidate(1, 0, 2, work)
        stream.gain = 1
        result = group.refusal(lambda: stream.update(0, 1), 'context_changed')
        group.check(stream.status == 'invalid' and stream.n == 0, 'context failure state')
        group.records.append({'id': 'context_change', **result})
        stream = Candidate(64, 0, 1, work)
        returned = stream.update(0, 1)
        result = group.refusal(lambda: stream.update(Q, 2), 'stopped')
        group.check(stream.status == 'budget_exhausted' and stream.n == 1, 'finite budget stop')
        group.records.append({'id': 'one_step_budget', 'returned': returned, **result})
        group.check(budget_can_update(NMAX-1, NMAX), 'last safe counter')
        group.check(not budget_can_update(NMAX, NMAX), 'exhausted counter')
        group.records.append({'id': 'i64_counter_boundary', 'nmax': NMAX,
                              'scope': 'Counter component only; no claim of NMAX actual observations'})
        stream = Candidate(1, 0, 2, work)
        stream.states = stream.states[:-1]
        result = group.refusal(lambda: stream.update(0, 1), 'mixture_shape')
        group.check(stream.status == 'invalid' and stream.n == 0, 'malformed mixture stop')
        group.records.append({'id': 'state_shape', **result})
        stream = Candidate(1, 0, 2, work)
        stream.states = (Wealth(True, -27),) + stream.states[1:]
        result = group.refusal(lambda: stream.update(0, 1), 'mantissa')
        group.check(stream.status == 'invalid' and stream.n == 0, 'malformed mantissa stop')
        group.records.append({'id': 'state_mantissa', **result})
        stream = Candidate(1, 0, 2, Work(limit=0))
        result = group.refusal(lambda: stream.update(0, 1), 'work_budget')
        group.check(stream.status == 'invalid' and stream.n == 0, 'work failure stop')
        group.records.append({'id': 'work_cap', **result,
                              'separate_work_meter': stream.work.snapshot()})

    run('generic_normalization', kernel_cases)
    run('reachable_score_factors', score_cases)
    run('bounded_readout', read_cases)
    run('conservative_mixture_boundaries', mixture_cases)
    run('finite_initialized_streams', stream_cases)
    run('deep_positive_negative_prefix', deep_prefix)
    run('literal_rejections', invalid_cases)
    run('lifecycle_and_budget', lifecycle)
    return {'status': 'passed', 'groups': groups,
            'checks': sum(group['checks'] for group in groups),
            'work': work.snapshot(), 'statistical_premises_verified': False,
            'owner_authority': False, 'model_calls': 0, 'new_200000_sample_run': False}
