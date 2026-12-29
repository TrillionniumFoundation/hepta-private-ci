"""Specific hidden-law, null-history, baseline and carried-promise counterexamples."""
from dataclasses import replace
from fractions import Fraction as F
import math
from vector_contracts import LawViolation
from vector_promises import (follow_visible, replan, replace_child, selection_payload)
from vector_recording import write


def stop(owner, output):
    return next(r for r in owner.records if r.action_id == 'stop'+str(output))


def one_query(owner, output):
    return next(r for r in owner.records if r.action_id == 'query'
                and all(c is None or c.action_id == 'stop'+str(output) for c in r.children))


def run(root, owners):
    records = []

    def retain(name, value):
        write(root/(name+'.json'), value)
        records.append(name)

    fixed = owners['fixed_00_11_support']
    possible = tuple(sorted(fixed.admitted.histories))
    retain('FIXED_SUPPORT', {'histories': possible, 'true_maximum_query_path_work': 3,
                             'excluded_histories': ('h01', 'h10')})
    if possible != ('h', 'h0', 'h00', 'h1', 'h11'):
        raise AssertionError('The fixed00/11 laws were switched between histories')
    deep = next(r for r in fixed.records if r.action_id == 'query'
                and all(c is None or c.action_id == 'query' for c in r.children))
    if deep.max_work != 3:
        raise AssertionError('Impossible cross-law paths entered maximum work')
    first = follow_visible(fixed, fixed.commit_baseline(deep), 0)
    try:
        follow_visible(fixed, first, 1)
    except LawViolation:
        pass
    else:
        raise AssertionError('The event excluded by the fixed active law was accepted')

    zero = owners['zero_nominal_possible']
    query = next(r for r in zero.records if r.action_id == 'query' and r.max_work == 6)
    parent = zero.commit_baseline(query)
    unseen = follow_visible(zero, parent, 1)
    history = zero.admitted.histories[unseen.record.node_id]
    grouped = [r for r in zero.records if r.action_id == 'query' and r.children[0] is query.children[0]]
    retain('ZERO_NOMINAL', {'root_nominal_probabilities': zero.admitted.nominal_probabilities['h', 'query'],
        'unseen': selection_payload(unseen), 'null_history_joint': history.joint_weights,
        'root_values_varying_only_null_subtree': [r.utility for r in grouped],
        'worst_work': query.max_work})
    if (history.nominal_mass != 0 or not history.zero_nominal_extension or history.active_ids != ('b',)
            or unseen.remaining_work != 5 or any(r.utility != query.utility for r in grouped)):
        raise AssertionError('A nominal-zero but physically possible history was omitted or given fake Bayes mass')

    bayes = owners['same_support_bayes'].admitted.histories['h00']
    retain('POSTERIOR', {'history': bayes.node_id, 'joint': bayes.joint_weights,
                         'nominal_mass': bayes.nominal_mass, 'posterior': bayes.nominal_weights,
                         'incorrect_restarted_initial': (F(1, 3), F(2, 3))})
    if bayes.nominal_mass != F(5, 24) or bayes.nominal_weights != (('a', F(3, 5)), ('b', F(2, 5))):
        raise AssertionError('The initial mixture was reset instead of conditioned')

    mixed = owners['terminal_mixture'].records[0].utility
    averaged = math.log(8)/8
    retain('NONLINEAR_MIXTURE', {'mixed_ce': mixed, 'mean_law_ce': averaged,
                                'absolute_difference': abs(mixed-averaged)})
    if abs(mixed-averaged) < 0.01:
        raise AssertionError('Averaging law values replaced the complete terminal mixture')

    worst = owners['worst_is_not_per_law']
    baseline, candidate = stop(worst, 0), stop(worst, 1)
    selected = worst.against_baseline(baseline)
    retain('PER_LAW_BASELINE', {'baseline': baseline.moments, 'candidate': candidate.moments,
                               'selected': selection_payload(selected)})
    if not (max(candidate.moments) < max(baseline.moments)
            and candidate.moments[0] > baseline.moments[0] and selected.record is baseline):
        raise AssertionError('A lower worst moment was substituted for per-law nonregression')

    private = owners['no_private_actions']
    decision = private.select_root((('a', F(1, 4)), ('b', F(1, 4))))
    retain('SHARED_PUBLIC_ACTION', {'attainable': [r.moments for r in private.records],
                                   'fake_law_private_vector': (F(1, 4), F(1, 4)),
                                   'actual_selection_is_none': decision is None})
    if decision is not None:
        raise AssertionError('Different hidden laws privately selected different root actions')

    owner = owners['carried_risk_replan']
    baseline = one_query(owner, 0)
    parent = owner.commit_baseline(baseline)
    child = follow_visible(owner, parent, 0)
    revised = replan(owner, child)
    whole = replace_child(owner, parent, 0, revised)
    retain('LEGAL_REPLAN', {'parent': selection_payload(parent), 'child': selection_payload(child),
        'replanned_child': selection_payload(revised), 'reassembled_parent': selection_payload(whole),
        'old_root_moment': baseline.moments, 'new_root_moment': whole.record.moments})
    if (child.bounds != (F(1, 4),) or revised.record.moments != (F(1, 8),)
            or whole.record.moments != (F(1, 4),) or whole.record.utility < parent.record.utility
            or whole.remaining_work != 2 or revised.remaining_work != 1):
        raise AssertionError('A lawful child replacement did not preserve the inherited root contract')

    owner = owners['root_reset_counterexample']
    parent = owner.commit_baseline(one_query(owner, 0))
    child = follow_visible(owner, parent, 0)
    rejected = []
    variants = [('root_threshold', replace(child, bounds=(F(1, 2),))),
                ('work_reset', replace(child, remaining_work=2)),
                ('law_relabel', replace(child, law_ids=('b',)))]
    for name, forged in variants:
        try:
            replan(owner, forged)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError('A fabricated child promise was accepted')
    retain('ROOT_RESET', {'root_bound': parent.bounds, 'carried_child': child.bounds,
        'incorrect_child_terminal': F(1, 2), 'incorrect_root_moment': 2*F(1, 2),
        'refused_fabricated_handles': rejected})
    if child.bounds != (F(1, 4),) or parent.bounds != (F(1, 2),) or len(rejected) != 3:
        raise AssertionError('The root-threshold reset counterexample changed')
    return {'semantic_records': records, 'impossible_event_refusals': 1,
            'fabricated_promise_refusals': 3, 'qualified_replanning_changes': 1}
