"""Prespecified exact-rational bounds for a new joint-value blind comparison."""
from fractions import Fraction as F
import math

COUNT = 128
DOMAINS = ('iid', 'ood')
LABELS = ('terminal_q61', 'joint_q91', 'terminal_fista', 'terminal_adam')
OBJECTIVES = ('linear', 'ndu')
CONTRASTS = tuple((label, 'original') for label in LABELS) + (
    ('terminal_q61', 'joint_q91'), ('terminal_q61', 'terminal_fista'), ('terminal_q61', 'terminal_adam'))
CAP = {'iid': F(616, 1000), 'ood': F(1201, 1000)}
ROOT = F(176776696, 10**9)


def band(lo, hi):
    assert lo <= hi
    return {'lo': str(lo), 'hi': str(hi), 'display': [float(lo), float(hi)]}


def constants(known_count):
    family = len(CONTRASTS) * len(DOMAINS) * len(OBJECTIVES)
    argument = 2 * family * 20
    exp_lower = sum(F(8**k, math.factorial(k)) for k in range(24))
    assert family == 28 and argument == 1120 and exp_lower > argument
    assert ROOT**2 > F(8, 2 * COUNT)
    lost = 512 * COUNT * (F(1, 3 * 48**6 - known_count - COUNT + 1) +
                          F(1, 3 * 72**6 - known_count - COUNT + 1))
    return {'familywise_alpha': '1/20', 'simultaneous_intervals': family, 'n_per_domain': COUNT,
            'log_argument': argument, 'log_upper': 8, 'exp8_lower': str(exp_lower),
            'sqrt_upper': str(ROOT), 'conditional_lost_history_collision_upper': str(lost),
            'collision_upper_display': float(lost), 'all_missing_history_excluded': False,
            'linear_pair_support': {d: [str(-2-CAP[d]), str(2+CAP[d])] for d in DOMAINS},
            'ndu_pair_support': ['-2', '2']}


def summarize(worlds, known_count):
    assert len(worlds) == 2 * COUNT
    mapped = {(w['domain'], w['ordinal']): w for w in worlds}
    assert set(mapped) == {(d, i) for d in DOMAINS for i in range(COUNT)}
    assert len(mapped) == len(worlds)
    result = {'constants': constants(known_count), 'candidate_selection': False,
              'estimand': 'uniform declared public marginal after fixed known-history exclusion',
              'domains': {}}
    for domain in DOMAINS:
        rows = [mapped[domain, i] for i in range(COUNT)]
        objectives = {}
        for objective in OBJECTIVES:
            limit = 2 + CAP[domain] if objective == 'linear' else F(2)
            radius = 2 * limit * ROOT
            contrasts = []
            for candidate, baseline in CONTRASTS:
                pairs = []
                for row in rows:
                    x = row['models'][candidate][objective]['independent_gain']
                    y = {'lo': '0', 'hi': '0'} if baseline == 'original' else row['models'][baseline][objective]['independent_gain']
                    lo = max(-limit, F(x['lo']) - F(y['hi']))
                    hi = min(limit, F(x['hi']) - F(y['lo']))
                    assert lo <= hi
                    pairs.append((lo, hi))
                lo = sum((x[0] for x in pairs), F()) / COUNT
                hi = sum((x[1] for x in pairs), F()) / COUNT
                ci = band(max(-limit, lo - radius), min(limit, hi + radius))
                positive = sum(a > 0 for a, b in pairs)
                negative = sum(b < 0 for a, b in pairs)
                zero = sum(a == b == 0 for a, b in pairs)
                contrasts.append({'candidate': candidate, 'baseline': baseline,
                    'finite_mean_gain': band(lo, hi), 'simultaneous_95_percent_population_interval': ci,
                    'half_width_exact': str(radius), 'positive_roots': positive, 'negative_roots': negative,
                    'zero_roots': zero, 'unresolved_roots': COUNT - positive - negative - zero,
                    'positive_population_gain_certified': F(ci['lo']) > 0})
            objectives[objective] = {'contrasts': contrasts, 'models': {label: {
                'states': sum(w['models'][label][objective]['states'] for w in rows),
                'changed_actions': sum(w['models'][label][objective]['changed_actions'] for w in rows),
                'negative_states': sum(w['models'][label][objective]['negative_states'] for w in rows),
                'unresolved_states': sum(w['models'][label][objective]['unresolved_states'] for w in rows),
                'all_state_retention': all(w['models'][label][objective]['all_state_retention'] for w in rows)
            } for label in LABELS}}
        result['domains'][domain] = {'n': COUNT, 'objectives': objectives}
    return result
