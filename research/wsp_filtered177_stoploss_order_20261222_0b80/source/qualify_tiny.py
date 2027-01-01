"""Fixed tiny independent Fraction checks, run only inside the approved event."""
from fractions import Fraction as F

VALID = (
    ('identical', [('0','1/2'),('1','1/2')], [('0','1/2'),('1','1/2')], True),
    ('constant_improvement', [('1','1')], [('0','1')], True),
    ('mean_preserving_contraction', [('-1','1/2'),('1','1/2')], [('0','1')], True),
    ('mean_preserving_spread', [('0','1')], [('-1','1/2'),('1','1/2')], False),
    ('minimum_parent_endpoint', [('0','1/2'),('2','1/2')], [('3/2','1')], False),
    ('maximum_parent_endpoint', [('0','1/2'),('2','1/2')], [('-2','9/10'),('3','1/10')], False),
    ('interior_parent_endpoint', [('0','1/4'),('1','1/2'),('2','1/4')], [('0','1/2'),('2','1/2')], False),
    ('single_global_eta_counterexample', [('1','1/2'),('3','1/2')],
        [('0','1/4'),('2','1/4'),('3','1/2')], False),
)


def counts():
    return dict(decoded_atoms=0, sweep_atom_insertions=0, hinge_values=0,
                exact_distribution_comparisons=0, threshold_comparisons=0)


def raw_atoms(items):
    return [dict(payoff=str(-F(loss)), mass=mass) for loss, mass in items]


def run(core, Arithmetic):
    checks = []
    terms = 0
    ar = Arithmetic(max_operations=20000, cpu_seconds=5, wall_seconds=8)
    counters = counts()
    for name, old, new, expected in VALID:
        parent = core.decode_atoms(raw_atoms(old), ar, counters)
        candidate = core.decode_atoms(raw_atoms(new), ar, counters)
        thresholds = [z for z, _ in parent]
        ph = core.hinge_sweep(parent, thresholds, ar, counters)
        ch = core.hinge_sweep(candidate, thresholds, ar, counters)
        def direct(atoms, eta):
            nonlocal terms
            core.need(all(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) < 64
                          for pair in atoms for x in pair), 'tiny reference operand bound')
            terms += len(atoms)
            core.need(terms <= 1000, 'tiny independent reference term cap')
            return sum((mass * max(F(0), loss - eta) for loss, mass in atoms), F(0))
        core.need(all(a == direct(parent,z) and b == direct(candidate,z)
                      for z,a,b in zip(thresholds,ph,ch)), 'sweep equals independent direct sum')
        union = sorted({z for z,_ in parent+candidate})
        extra = [union[0]-1, *union, union[-1]+1]
        full_reference = [direct(candidate,z) <= direct(parent,z) for z in extra]
        reference_pass = all(full_reference)
        parent_pass = all(a <= b for a,b in zip(ch,ph))
        core.need(reference_pass == parent_pass == expected, 'frozen tiny order outcome')
        checks.append(dict(name=name, expected=expected, passed=True,
                           parent_thresholds=len(thresholds), union_checks=len(extra)))
    bad = (
        ('zero_mass',[dict(payoff='0',mass='0')],'strict positive atom mass'),
        ('duplicate_support',[dict(payoff='0',mass='1/2')]*2,'unique increasing loss support'),
        ('mass_not_one',[dict(payoff='0',mass='1/2')],'exact probability one; no renormalization'),
    )
    for name, atoms, reason in bad:
        try:
            core.decode_atoms(atoms, ar, counters)
        except ValueError as exc:
            core.need(str(exc) == reason, 'specific invalid fixture rejection')
        else:
            raise ValueError('invalid fixture accepted')
        checks.append(dict(name=name, expected='REJECT', passed=True))
    # 2^16384 requires 16385 bits. Input declaration is frozen; no actual PMF is used.
    oversized = str(1 << 16384)
    policies = {core.PARENT: dict(payoff=[dict(payoff='0',mass='1')])}
    for arm in core.ARMS:
        policies['filtered_'+arm] = dict(payoff=[dict(payoff='-'+oversized,mass='1')])
    record = {}
    core.analyze(dict(policies=policies),ar,counters,record)
    core.need(all(row['status']=='UNKNOWN' and row['reason']=='rational scalar size'
                  and not row['all_thresholds_completed'] for row in record['arms'].values()),
              'unsupported numbers cannot qualify')
    checks.append(dict(name='scalar_cap_fail_closed',expected='UNKNOWN_all_seven',passed=True))
    core.need(len(checks)==12, 'fixed twelve qualifications')
    return dict(passed=True,checks=checks,reference_terms=terms,
                arithmetic=ar.summary(),counters=counters,actual_PMF_files_read=0)
