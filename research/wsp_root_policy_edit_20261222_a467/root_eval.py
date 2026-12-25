"""Exact finite DAG root evaluation with two independently summed identities."""
from fractions import Fraction as F


def q_value(law, values, i, a, bounded):
    if a in (0, 4, 5):
        return law['rewards'][i][a]
    return bounded(sum((p*(values[j]-fee) for p, j, fee in law['edges'][i][a]), F(0)))


def evaluate(law, actions, parent, old, counts, bounded):
    n = law['n']
    assert len(actions) == len(parent) == len(old) == n
    assert all(0 <= a < 6 and law['masks'][i][a] for i, a in enumerate(actions))
    values, calls = {}, {}

    def visit(i):
        if i in values:
            return
        a = actions[i]
        if a in (0, 4, 5):
            values[i], calls[i] = law['rewards'][i][a], F(1)
        else:
            value, duration = F(0), F(1)
            for p, j, fee in law['edges'][i][a]:
                if not p:
                    continue
                visit(j)
                value = bounded(value+p*(values[j]-fee))
                duration = bounded(duration+p*calls[j])
                counts['reachable_backward_edges'] += 1
            values[i], calls[i] = value, duration
        counts['reachable_backward_states'] += 1
    visit(0)
    d, pre = {0: F(1)}, {0: F(1)}
    advantage_sum, first_sum = F(0), F(0)
    terminal_advantage = terminal_first = first_mass = F(0)
    negative_advantage = negative_conditional = 0
    first_count = reachable_changed = 0
    for i in sorted(values):
        a, mass = actions[i], d[i]
        assert mass > 0
        advantage = bounded(q_value(law, old, i, a, bounded)-old[i])
        contribution = bounded(mass*advantage)
        advantage_sum = bounded(advantage_sum+contribution)
        negative_advantage += advantage < 0
        conditional = bounded(values[i]-old[i])
        negative_conditional += conditional < 0
        if a in (0, 4, 5):
            terminal_advantage = bounded(terminal_advantage+contribution)
        pmass = pre.get(i, F(0))
        if a != parent[i]:
            reachable_changed += 1
            first = bounded(pmass*conditional)
            first_sum = bounded(first_sum+first)
            first_mass = bounded(first_mass+pmass)
            first_count += pmass > 0
            if a in (0, 4, 5):
                terminal_first = bounded(terminal_first+first)
            pmass = F(0)
        if a not in (0, 4, 5):
            for p, j, fee in law['edges'][i][a]:
                if not p:
                    continue
                d[j] = bounded(d.get(j, F(0))+mass*p)
                pre[j] = bounded(pre.get(j, F(0))+pmass*p)
                counts['reachable_forward_edges'] += 1
    gain = bounded(values[0]-old[0])
    assert gain == advantage_sum == first_sum, 'exact policy difference identities'
    assert calls[0] == sum(d.values(), F(0)), 'duration occupancy identity'
    assert 0 <= first_mass <= 1
    counts['unique_policy_DPs'] += 1
    counts['policy_identity_checks'] += 2
    exact = dict(value=values[0], gain=gain, calls=calls[0],
                 terminal_advantage=terminal_advantage,
                 continuation_advantage=advantage_sum-terminal_advantage,
                 terminal_first=terminal_first,
                 continuation_first=first_sum-terminal_first, first_mass=first_mass)
    return dict(**{k: str(v) for k, v in exact.items()},
                reachable_states=len(values), reachable_changed_states=reachable_changed,
                reachable_negative_advantage_states=negative_advantage,
                reachable_negative_conditional_states=negative_conditional,
                first_divergence_states=first_count)


def mean_interval(values, digits=18):
    scale = 10**digits
    lo = sum(v.numerator*scale//v.denominator for v in values)
    hi = sum(-((-v.numerator*scale)//v.denominator) for v in values)
    denominator = len(values)*scale
    return F(lo, denominator), F(hi, denominator)


def record_mean(values):
    lo, hi = mean_interval(values)
    return dict(lower_exact=str(lo), upper_exact=str(hi),
                display=sum(float(v) for v in values)/len(values))


def select(ids, gains, norms):
    equivalents = {}
    for name in ids:
        equivalents.setdefault(tuple(gains[name]), []).append(name)
    choices = [min(names, key=lambda name: (norms[name], name))
               for names in equivalents.values()]
    if len(choices) == 1:
        return dict(status='EXACT_VECTOR_TIE', candidate=choices[0], digits=0)
    for digits in (18, 36, 72, 144, 288):
        intervals = {name: mean_interval(gains[name], digits) for name in choices}
        for name in choices:
            if all(name == other or intervals[name][0] > intervals[other][1]
                   for other in choices):
                return dict(status='CERTIFIED', candidate=name, digits=digits)
    return dict(status='UNKNOWN', candidate='parent', digits=288)
