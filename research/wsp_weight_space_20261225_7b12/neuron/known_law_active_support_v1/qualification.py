"""Six small analytic groups and four refusals before actual data numerics."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
import graph_core as graph
import risk_core as risk
from evidence_io import fraction_bytes, read_fraction


def run():
    counts = defaultdict(int)
    nodes = [dict(reachable=True, tick=0, fee=F(), positive=F(1, 2),
                  legal=(0, 1, 4, 5), edges={1: ((F(1, 3), 1), (F(2, 3), 2))}),
             dict(reachable=True, tick=1, fee=F(1, 10), positive=F(3, 4),
                  legal=(0, 4, 5), edges={}),
             dict(reachable=True, tick=1, fee=F(1, 10), positive=F(1, 4),
                  legal=(0, 4, 5), edges={})]
    graph.validate(nodes)
    proposal, information = graph.propose(nodes, (F(), F(), F()), F(5), counts)
    assert proposal == bytes((1, 5, 4)) and information['root_unrestricted_argmax'] == 0
    joint = graph.policy_pmf(nodes, proposal, counts)
    assert joint == {(F(9, 10), 2): F(3, 4), (F(-11, 10), 2): F(1, 4)}
    values, optimal = graph.price(nodes, F(5), counts)
    assert graph.certify(nodes, values, optimal, F(5), counts)
    assert values[0] == F(51, 200) and optimal == proposal
    enumerated = []
    for a, b in product((0, 4, 5), repeat=2):
        pmf = graph.policy_pmf(nodes, bytes((1, a, b)), counts)
        stat = risk.statistics(*risk.histogram(pmf))
        enumerated.append(stat['net']-5*stat['hinge'])
    for action in (0, 4, 5):
        pmf = graph.policy_pmf(nodes, bytes((action, 0, 0)), counts)
        stat = risk.statistics(*risk.histogram(pmf))
        enumerated.append(stat['net']-5*stat['hinge'])
    assert max(enumerated) == values[0] and len(enumerated) == 12
    safe = ({F(1): F(1, 2), F(-1): F(1, 2)}, F(1))
    alternate = ({F(1): F(7, 10), F(-11, 10): F(3, 10)}, F(1))
    a, b = risk.statistics(*safe), risk.statistics(*alternate)
    penalty = (b['net']-a['net'])/(b['hinge']-a['hinge'])
    q = (F(21, 20)-1)/(20*b['hinge'])
    mixture = risk.mix(safe, alternate, q)
    actual = risk.statistics(*mixture)
    upper = a['net']+(penalty-5)*(F(21, 20)-1)/20-F(1, 4)
    assert penalty == F(37, 3) and q == F(1, 12)
    assert risk.threshold(mixture[0], F(1))['valid'] and actual['risk'] == F(21, 20)
    assert actual['J'] == upper == F(-29, 120)
    ordinary = ({F(-1): F(1)}, F(1))
    rare = ({F(-4): F(1, 100), F(): F(99, 100)}, F(1))
    evidence = []
    alltheta = risk.all_prior((ordinary, rare), (ordinary, ordinary),
        (ordinary, ordinary), lambda i, theta, stats, gates: evidence.append((theta, stats)), counts)
    assert [t for t, _ in evidence] == [F(), F(4, 99), F(1)]
    assert max(s[0]['risk'] for _, s in evidence) == F(52, 33)
    assert not alltheta['all_theta_four_gates']
    assert risk.statistics(*ordinary)['risk'] == 1 and risk.statistics(*rare)['risk'] == F(4, 5)
    for x in (F(), F(-1, 3), F((1 << 64)+1, 1 << 61)):
        raw = fraction_bytes(x)
        assert read_fraction(raw, 0) == (x, len(raw))
    refusals = []
    tests = (
        ('negative_price', lambda: graph.scores(nodes[0], (F(), F(), F()), F(-1), counts, 'negative')),
        ('invalid_policy', lambda: graph.policy_pmf(nodes, bytes((6, 0, 0)), counts)),
        ('wrong_PMF_mass', lambda: risk.histogram({(F(), 1): F(1, 2)})),
        ('negative_zero_fraction', lambda: read_fraction(bytes([1])+fraction_bytes(F())[1:], 0)))
    for name, operation in tests:
        try:
            operation()
        except (ValueError, AssertionError):
            refusals.append(name)
        else:
            raise AssertionError('REFUSAL_ACCEPTED_'+name)
    return {'completed': True, 'analytic_groups': ['saved_potential_forced_root_proposal',
        'inclusive_calls_and_terminal_fees_PMF', '12_policy_pricing_and_local_Bellman_certificate',
        'exact_budget_touch_and_support_line', 'interior_law_mixture_CVaR_regression',
        'three_canonical_fraction_roundtrips'], 'refusals': refusals,
        'synthetic_counts_only': dict(counts), 'actual_Hepta_operations': 0}
