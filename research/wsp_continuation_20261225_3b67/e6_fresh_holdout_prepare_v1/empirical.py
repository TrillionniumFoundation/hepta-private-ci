"""Rigorous pooled-PMF intervals without adding enormous world denominators.

Each conditional atom is rounded down on a fixed Q96 probability grid. The
missing mass is placed at the two declared loss endpoints. Both completions
are unit PMFs; their CVaRs enclose the true equally weighted mixture CVaR.
This is a numerical enclosure, not a population confidence interval.
"""
from collections import defaultdict
from fractions import Fraction as F
from domain import COHORTS, LABELS, LAWS, PAIRS, TAIL, need

Q = 1 << 96
MAX_SUPPORT = 131072


def floor_q(value):
    need(type(value) is F, 'EXACT_Q96_INPUT')
    return (value.numerator * Q) // value.denominator


def upper_q(value):
    lo = floor_q(value)
    return lo + (F(lo, Q) != value)


def unit_tail(loss_units, denominator):
    need(type(denominator) is int and denominator > 0
         and all(type(n) is int and n >= 0 and type(x) is F for x, n in loss_units.items())
         and sum(loss_units.values()) == denominator, 'COMPLETE_UNIT_GRID_PMF')
    remaining, weighted = F(denominator, 20), F()
    for loss in sorted(loss_units, reverse=True):
        take = min(remaining, loss_units[loss])
        weighted += loss * take
        remaining -= take
        if not remaining:
            break
    need(remaining == 0, 'POOLED_TAIL_COMPLETE')
    return weighted / (denominator * TAIL)


class Pool:
    def __init__(self, expected_worlds, loss_upper, counts):
        need(type(expected_worlds) is int and 2 <= expected_worlds <= 2048
             and type(loss_upper) is F and 1 <= loss_upper <= 3, 'FIXED_POOL_EXTENT_AND_SUPPORT')
        self.expected, self.upper, self.counts = expected_worlds, loss_upper, counts
        self.ids, self.mass = set(), defaultdict(int)
        self.calls_lower = self.calls_upper = 0

    def add(self, world_id, value):
        need(type(world_id) is tuple and len(world_id) == 2 and world_id not in self.ids
             and len(self.ids) < self.expected, 'ONE_COMPLETE_WORLD_PER_POOL')
        need(type(value) is dict and type(value['payoff']) is dict
             and sum(value['payoff'].values(), F()) == 1
             and type(value['calls']) is F and 1 <= value['calls'] <= 7,
             'COMPLETE_CONDITIONAL_POOL_INPUT')
        for payoff, probability in value['payoff'].items():
            need(type(payoff) is F and type(probability) is F and -1 <= -payoff <= self.upper
                 and 0 < probability <= 1, 'DECLARED_POOLED_LOSS_DOMAIN')
            self.mass[-payoff] += floor_q(probability)
            self.counts['pooled_atom_Q96_floor_conversions'] += 1
        need(len(self.mass) <= MAX_SUPPORT, 'POOLED_SUPPORT_CAP')
        self.calls_lower += floor_q(value['calls'])
        self.calls_upper += upper_q(value['calls'])
        self.ids.add(world_id)
        self.counts['pooled_world_additions'] += 1

    def report(self):
        need(len(self.ids) == self.expected, 'NO_PARTIAL_POOL_REPORT')
        denominator = self.expected * Q
        missing = denominator - sum(self.mass.values())
        need(0 <= missing <= denominator, 'NONNEGATIVE_PROBABILITY_DEFECT')
        low, high = dict(self.mass), dict(self.mass)
        low[F(-1)] = low.get(F(-1), 0) + missing
        high[self.upper] = high.get(self.upper, 0) + missing
        risk_lower, risk_upper = unit_tail(low, denominator), unit_tail(high, denominator)
        fixed_loss = sum((loss * mass for loss, mass in self.mass.items()), F())
        mean_lower = -(fixed_loss + self.upper * missing) / denominator
        mean_upper = -(fixed_loss - missing) / denominator
        calls_lower, calls_upper = F(self.calls_lower, denominator), F(self.calls_upper, denominator)
        need(mean_lower <= mean_upper and risk_lower <= risk_upper and calls_lower <= calls_upper,
             'OUTWARD_POOLED_INTERVALS')
        self.counts['complete_pooled_CVaR_tail_integrals'] += 2
        return {'worlds': self.expected, 'support_atoms_before_missing_mass_completion': len(self.mass),
                'probability_floor_scale': str(Q), 'missing_mass': str(F(missing, denominator)),
                'mean': [str(mean_lower), str(mean_upper)],
                'risk': [str(risk_lower), str(risk_upper)],
                'calls': [str(calls_lower), str(calls_upper)],
                'J': [str(mean_lower-risk_upper/4-calls_upper/100),
                      str(mean_upper-risk_lower/4-calls_lower/100)],
                'semantics': 'Bounds for CVaR of the complete world mixture; not average world CVaR.',
                'population_confidence_interval': False}


class EmpiricalMixtures:
    def __init__(self, upper, counts, pairs=PAIRS):
        need(type(pairs) is int and 2 <= pairs <= PAIRS and set(upper) == set(COHORTS),
             'FIXED_EMPIRICAL_COHORTS')
        self.pairs, self.counts = pairs, counts
        self.pools = {(c, law, label): Pool(pairs if c != 'pooled' else 2*pairs, upper[c], counts)
                      for c in COHORTS for law in LAWS for label in LABELS}
        self.same = {(c, law): {'payoff': True, 'calls': True} for c in COHORTS for law in LAWS}
        self.seen = set()
        self.poisoned = False

    def add(self, split, index, values):
        need(not self.poisoned, 'POISONED_EMPIRICAL_ACCUMULATOR')
        try:
            need(split in ('iid', 'ood') and type(index) is int and 0 <= index < self.pairs
                 and (split, index) not in self.seen and set(values) == set(LAWS), 'EXACT_EMPIRICAL_WORLD_ID')
            for law in LAWS:
                need(set(values[law]) == set(LABELS), 'TWO_ACTUAL_MODEL_DISTRIBUTIONS')
                for c in (split, 'pooled'):
                    for label in LABELS:
                        self.pools[c, law, label].add((split, index), values[law][label])
                    for key in ('payoff', 'calls'):
                        self.same[c, law][key] &= values[law]['e6'][key] == values[law]['candidate'][key]
            self.seen.add((split, index))
        except BaseException:
            self.poisoned = True
            raise

    def report(self):
        need(not self.poisoned and self.seen == {(s, i) for s in ('iid', 'ood') for i in range(self.pairs)},
             'ALL_PREDECLARED_WORLDS_REQUIRED')
        rows = {key: pool.report() for key, pool in self.pools.items()}
        differences = []
        for c in COHORTS:
            for law in LAWS:
                parent, candidate = rows[c, law, 'e6'], rows[c, law, 'candidate']
                pl, pu = map(F, parent['mean']); cl, cu = map(F, candidate['mean'])
                mean = (cl-pu, cu-pl)
                pl, pu = map(F, parent['risk']); cl, cu = map(F, candidate['risk'])
                risk = (pl-cu, pu-cl)
                pl, pu = map(F, parent['calls']); cl, cu = map(F, candidate['calls'])
                calls = (pl-cu, pu-cl)
                if self.same[c, law]['payoff']:
                    mean = risk = (F(), F())
                if self.same[c, law]['calls']:
                    calls = (F(), F())
                j = tuple(mean[k] + risk[k]/4 + calls[k]/100 for k in (0, 1))
                differences.append({'cohort': c, 'law': law,
                    'direction': 'candidate-parent mean/J; parent-candidate risk/calls',
                    'intervals': {name: [str(a), str(b)] for name, (a, b) in
                                  (('mean', mean), ('risk', risk), ('calls', calls), ('J', j))},
                    'all_world_payoff_pmfs_identical': self.same[c, law]['payoff'],
                    'all_world_calls_identical': self.same[c, law]['calls'],
                    'empirical_relative_Pareto_and_strict_J_proved':
                        mean[0] >= 0 and risk[0] >= 0 and calls[0] >= 0 and j[0] > 0,
                    'population_quality_claim': False})
        return {'schema': 'hepta.e6.fresh-holdout.pooled-empirical-enclosures.v1',
                'pairs': self.pairs, 'worlds': 2*self.pairs,
                'rows': [{'cohort': c, 'law': law, 'label': label, **value}
                         for (c, law, label), value in rows.items()],
                'differences': differences, 'decision': None, 'production_eligible': False}
