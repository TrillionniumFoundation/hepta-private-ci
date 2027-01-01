"""Exact saved-PMF checks; no graph, model, optimizer or distribution generation."""
from fractions import Fraction as F

ARMS = ('direct_q147', 'direct_belief49', 'direct_joint196',
        'pgd20', 'pgd100', 'pgd500', 'pgd2000')
PARENT = 'E6_BASELINE'
SELECTED = (PARENT,) + tuple('filtered_' + a for a in ARMS)
ALL_POLICIES = set(SELECTED) | {'old_' + a for a in ARMS}
AXIS = ('ordinal', 'case_id', 'group', 'split', 'states')
LAW = 'same saved normalized canonical own binary-payoff law'
SCALAR_UNSUPPORTED = {'rational scalar size', 'preoperation integer size'}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def decode_atoms(raw, ar, counters):
    need(type(raw) is list and 1 <= len(raw) <= 54, 'complete 1..54 atom list')
    atoms = []
    total = F(0)
    for entry in raw:
        need(type(entry) is dict and set(entry) == {'payoff', 'mass'}, 'exact atom fields')
        loss, mass = -ar.parse(entry['payoff']), ar.parse(entry['mass'])
        need(ar.cmp(mass, F(0)) > 0, 'strict positive atom mass')
        if atoms:
            need(ar.cmp(atoms[-1][0], loss) < 0, 'unique increasing loss support')
        atoms.append((loss, mass))
        total = ar.add(total, mass)
        counters['decoded_atoms'] += 1
        need(counters['decoded_atoms'] <= 177 * 8 * 54, 'selected atom bound')
    need(ar.cmp(total, F(1)) == 0, 'exact probability one; no renormalization')
    return atoms


def hinge_sweep(atoms, thresholds, ar, counters):
    """Ascending atoms and thresholds; two monotone tail accumulators."""
    mass = moment = F(0)
    cursor = len(atoms) - 1
    answers = [None] * len(thresholds)
    for index in range(len(thresholds) - 1, -1, -1):
        ar.budget()
        eta = thresholds[index]
        while cursor >= 0 and ar.cmp(atoms[cursor][0], eta) > 0:
            loss, weight = atoms[cursor]
            mass = ar.add(mass, weight)
            moment = ar.add(moment, ar.mul(weight, loss))
            cursor -= 1
            counters['sweep_atom_insertions'] += 1
        value = ar.sub(moment, ar.mul(eta, mass))
        need(ar.cmp(value, F(0)) >= 0, 'nonnegative exact hinge')
        answers[index] = value
        counters['hinge_values'] += 1
    return answers


def exact_distribution_equal(first, second):
    if len(first) != len(second):
        return False
    return all(a.numerator == b.numerator and a.denominator == b.denominator
               for pair, other in zip(first, second) for a, b in zip(pair, other))


def verify_identity(data, case, sealed_case, seal_pin):
    need(type(data) is dict and set(data) == {
        'case', 'comparisons', 'filtered_actions', 'law', 'per_world_CVaR_not_guaranteed',
        'policies', 'seal', 'sources'}, 'original per-world schema')
    need(data['case'] == {k: case[k] for k in AXIS}, 'same fixed case axis')
    need(data['law'] == LAW and data['per_world_CVaR_not_guaranteed'] is True,
         'original canonical own-law evaluation contract')
    need(data['seal'] == seal_pin and data['filtered_actions'] == sealed_case['filtered'],
         'original globally sealed filtered action identities')
    need(type(data['policies']) is dict and set(data['policies']) == ALL_POLICIES,
         'original fifteen saved roles; select only eight')
    for name in (PARENT, *ARMS):
        need(data['sources'][name] == sealed_case['source_actions'][name],
             'same original parent or candidate action reference')


def analyze(data, ar, counters, result):
    """Mutate caller-owned evidence so an outer failure retains completed checks."""
    policies = data['policies']
    result.update(parent_thresholds=[], parent_atoms=None, arms={
        arm: dict(status='UNKNOWN', checks=[], exact_distribution_equal=None,
                  first_violation=None, reason='not_started', all_thresholds_completed=False)
        for arm in ARMS})
    try:
        parent = decode_atoms(policies[PARENT]['payoff'], ar, counters)
        thresholds = [loss for loss, _ in parent]
        parent_hinges = hinge_sweep(parent, thresholds, ar, counters)
    except ValueError as exc:
        if str(exc) not in SCALAR_UNSUPPORTED:
            raise
        result['parent_unsupported_reason'] = str(exc)
        for row in result['arms'].values():
            row['reason'] = 'parent_scalar_unsupported'
        return
    result['parent_atoms'] = len(parent)
    result['parent_thresholds'] = [dict(index=i, eta=str(z), parent_hinge=str(h))
        for i, (z, h) in enumerate(zip(thresholds, parent_hinges))]
    for arm in ARMS:
        ar.budget()
        row = result['arms'][arm]
        row['reason'] = None
        try:
            candidate = decode_atoms(policies['filtered_' + arm]['payoff'], ar, counters)
            row['candidate_atoms'] = len(candidate)
            row['exact_distribution_equal'] = exact_distribution_equal(parent, candidate)
            counters['exact_distribution_comparisons'] += 1
            candidate_hinges = hinge_sweep(candidate, thresholds, ar, counters)
            for i, (eta, ph, ch) in enumerate(zip(thresholds, parent_hinges, candidate_hinges)):
                gap = ar.sub(ch, ph)
                sign = ar.cmp(gap, F(0))
                row['checks'].append(dict(index=i, candidate_hinge=str(ch), difference=str(gap),
                    status='VIOLATION' if sign > 0 else 'PASS',
                    relation='positive' if sign > 0 else 'negative' if sign < 0 else 'zero'))
                counters['threshold_comparisons'] += 1
                need(counters['threshold_comparisons'] <= 177 * 7 * 54,
                     'fixed threshold comparison bound')
                if sign > 0 and row['first_violation'] is None:
                    row['first_violation'] = dict(index=i, eta=str(eta), parent_hinge=str(ph),
                                                 candidate_hinge=str(ch), difference=str(gap))
                    row['status'] = 'VIOLATION'
            row['status'] = 'VIOLATION' if row['first_violation'] else 'PASS'
        except ValueError as exc:
            if str(exc) not in SCALAR_UNSUPPORTED:
                raise
            row['reason'] = str(exc)
            row['status'] = 'VIOLATION' if row['first_violation'] else 'UNKNOWN'
        row['all_thresholds_completed'] = len(row['checks']) == len(thresholds)
        row['unknown_threshold_indices'] = list(range(len(row['checks']), len(thresholds)))


def summarize_cases(index, case_results):
    """Only integer counts; do not form pooled probability denominators."""
    summary = {}
    for arm in ARMS:
        counts = dict(PASS=0, VIOLATION=0, UNKNOWN=0)
        splits = {s: dict(PASS=0, VIOLATION=0, UNKNOWN=0)
                  for s in ('old', 'train', 'validation', 'iid', 'ood')}
        equal = 0
        first = None
        for case in index:
            item = case_results.get(case['ordinal'])
            row = item.get('arms', {}).get(arm) if item else None
            status = row['status'] if row else 'UNKNOWN'
            if row and row.get('first_violation') is not None:
                status = 'VIOLATION'
            if status == 'PASS' and not row.get('all_thresholds_completed', False):
                status = 'UNKNOWN'
            counts[status] += 1
            splits[case['split']][status] += 1
            equal += int(row is not None and row.get('exact_distribution_equal') is True)
            if status == 'VIOLATION' and first is None:
                first = dict(case_id=case['case_id'], ordinal=case['ordinal'],
                             witness=row['first_violation'])
        summary[arm] = dict(counts=counts, splits=splits,
            exact_equal_distributions=equal, first_violation=first,
            status='VIOLATION' if counts['VIOLATION'] else 'UNKNOWN' if counts['UNKNOWN'] else 'PASS',
            all_177_all_thresholds_proved=counts['PASS'] == 177,
            arbitrary_same_world_mixture_and_all_beta_guarantee=counts['PASS'] == 177)
    return summary
