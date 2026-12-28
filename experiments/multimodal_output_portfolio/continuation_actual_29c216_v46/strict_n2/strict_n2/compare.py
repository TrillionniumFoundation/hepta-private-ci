"""Diagnostic comparison of two completed new-profile interval evaluations."""
import hashlib
from . import profile as P
from .dyadic import I
from .records import Recorder, encoded


def compare(before, after, *, retain, objective='J_raw'):
    if objective not in ('J_raw', 'J_normalized'):
        raise ValueError('Explicit objective')
    required = ('schema', 'comparison_family_sha256', 'a_definition', 'terminal_mode',
                'support_size', 'payoff_semantics', 'terminal_supports',
                'ordered_packet_ids', 'context_log_f64_le')
    if any(before[x] != after[x] for x in required) or before['schema'] != P.SCHEMA + '.result':
        raise ValueError('Same exact problem and fixed contexts')
    if before['evaluation_completed'] is not True or after['evaluation_completed'] is not True:
        raise ValueError('Both complete interval evaluations')
    for name in ('utility_definition_sha256', 'data_definition_sha256', 'fee_definition_sha256', 'cohort_sha256'):
        if before['binding'][name] != after['binding'][name]:
            raise ValueError('No changed preference, fee or task definition')
    if before['candidate_id'] == after['candidate_id'] or before['input_sha256'] == after['input_sha256']:
        raise ValueError('Distinct complete endpoint data')
    differences = {}
    for name in P.COLUMNS:
        a, b = before['values'][name], after['values'][name]
        if type(a) is not I or type(b) is not I:
            raise TypeError('Actual interval result objects')
        differences[name] = {'difference': I(b.lo - a.hi, b.hi - a.lo),
            'strict_increase_certified': b.lo > a.hi,
            'nonincrease_certified': b.hi <= a.lo,
            'otherwise_inconclusive': not (b.lo > a.hi or b.hi <= a.lo)}
    report = {'schema': P.SCHEMA + '.comparison', 'objective': objective,
        'before_result_sha256': hashlib.sha256(encoded(before)).hexdigest(),
        'after_result_sha256': hashlib.sha256(encoded(after)).hexdigest(),
        'relations': differences, 'changes_historical_gate': False,
        'hard_quality_floor_or_adoption_not_authorized': True}
    Recorder(retain).emit('comparison', report)
    return report
