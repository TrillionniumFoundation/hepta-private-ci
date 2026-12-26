"""Exact fixed-policy risk and all-prior certificates; no policy search."""
from fractions import Fraction as F
from graph_core import checked, need

TAIL, GAMMA, COST, ETA = F(1, 20), F(1, 4), F(1, 100), F(1)
METRICS = ('mean', 'risk', 'calls', 'J')


def histogram(joint):
    need(type(joint) is dict and 1 <= len(joint) <= 1932, 'JOINT_SIZE')
    out, calls = {}, F()
    for (r, n), p in joint.items():
        need(type(n) is int and 1 <= n <= 7 and -4 <= checked(r) <= 1
             and 0 < checked(p) <= 1, 'JOINT_RANGE')
        out[r] = checked(out.get(r, F()) + p)
        calls = checked(calls + n*p)
    need(sum(out.values(), F()) == 1 and len(out) <= 276, 'REWARD_MASS_SUPPORT')
    return out, calls


def statistics(distribution, calls):
    need(type(distribution) is dict and 1 <= len(distribution) <= 276,
         'DISTRIBUTION_SIZE')
    need(sum(distribution.values(), F()) == 1 and all(p > 0 for p in distribution.values()),
         'DISTRIBUTION_MASS')
    need(1 <= checked(calls) <= 7, 'EXPECTED_CALLS')
    mean = checked(sum((r*p for r, p in distribution.items()), F()))
    hinge = checked(sum((max(-r-ETA, F())*p for r, p in distribution.items()), F()))
    left, tail = TAIL, F()
    for r, p in sorted(distribution.items()):
        take = min(left, p)
        tail = checked(tail-r*take)
        left -= take
        if not left:
            break
    need(left == 0, 'TAIL_MASS')
    risk = checked(tail/TAIL)
    net = checked(mean-COST*calls)
    return dict(mean=mean, calls=calls, risk=risk, J=checked(net-GAMMA*risk),
                net=net, hinge=hinge, F_eta1=checked(net-5*hinge-GAMMA))


def threshold(distribution, eta):
    strict = sum((p for r, p in distribution.items() if -r > eta), F())
    weak = sum((p for r, p in distribution.items() if -r >= eta), F())
    return {'strict_mass': checked(strict), 'weak_mass': checked(weak),
            'valid': strict <= TAIL <= weak}


def mix(first, second, probability):
    need(0 <= checked(probability) <= 1, 'MIXTURE_WEIGHT')
    a, na = first
    b, nb = second
    out = {r: checked((1-probability)*a.get(r, F())+probability*b.get(r, F()))
           for r in a.keys() | b.keys()}
    return {r: p for r, p in out.items() if p}, checked((1-probability)*na+probability*nb)


def gate(candidate, parent):
    return {'mean': candidate['mean'] >= parent['mean'],
            'risk': candidate['risk'] <= parent['risk'],
            'calls': candidate['calls'] <= parent['calls'],
            'strict_J': candidate['J'] > parent['J']}


def slack(candidate, parent):
    return (checked(candidate['mean']-parent['mean']),
            checked(parent['risk']-candidate['risk']),
            checked(parent['calls']-candidate['calls']),
            checked(candidate['J']-parent['J']))


def quantized_interval(x, bits=32):
    scale = 1 << bits
    q = checked(x)*scale
    return q.numerator//q.denominator, -((-q.numerator)//q.denominator)


def interval_gate(candidate, parent):
    """A sufficient Q32.32 enclosure diagnostic, not a native owner decision."""
    ci = {k: quantized_interval(candidate[k]) for k in METRICS}
    pi = {k: quantized_interval(parent[k]) for k in METRICS}
    scale = 1 << 32
    dm = ci['mean'][0]-pi['mean'][1]
    dr = ci['risk'][1]-pi['risk'][0]
    dn = ci['calls'][1]-pi['calls'][0]
    j = F(dm)-GAMMA*dr-COST*dn
    j_floor = j.numerator//j.denominator
    return {'scale': scale, 'candidate_intervals': ci, 'parent_intervals': pi,
            'delta_mean_lower_words': dm, 'delta_risk_upper_words': dr,
            'delta_calls_upper_words': dn, 'delta_J_lower_words': j_floor,
            'passes': dm >= 0 and dr <= 0 and dn <= 0 and j_floor > 0,
            'native_or_owner_authority': False,
            'scope': 'These fixed two law endpoints only; no all-theta quantized gate claim.'}


class PriorFamily:
    """Law zero is theta=1; law one is theta=0. Sorted rewards are worst first."""
    def __init__(self, endpoints):
        need(len(endpoints) == 2, 'TWO_LAWS')
        (p0, n0), (p1, n1) = endpoints
        self.rewards = tuple(sorted(p0.keys() | p1.keys()))
        need(1 <= len(self.rewards) <= 276, 'COMMON_REWARD_SUPPORT')
        self.probability, self.reward_sum = [], []
        for p in (p0, p1):
            mass, reward, masses, rewards = F(), F(), [], []
            for r in self.rewards:
                mass = checked(mass+p.get(r, F()))
                reward = checked(reward+r*p.get(r, F()))
                masses.append(mass)
                rewards.append(reward)
            need(mass == 1, 'PRIOR_ENDPOINT_MASS')
            self.probability.append(tuple(masses))
            self.reward_sum.append(tuple(rewards))
        self.calls = (n0, n1)

    @staticmethod
    def interpolate(first, second, theta):
        return checked(theta*first+(1-theta)*second)

    def cuts(self):
        out = set()
        for a, b in zip(self.probability[0][:-1], self.probability[1][:-1]):
            if a != b:
                t = checked((TAIL-b)/(a-b))
                if 0 < t < 1:
                    out.add(t)
        return out

    def statistics(self, theta):
        need(0 <= checked(theta) <= 1, 'PRIOR_WEIGHT')
        lo, hi = 0, len(self.rewards)-1
        while lo < hi:
            mid = (lo+hi)//2
            mass = self.interpolate(self.probability[0][mid], self.probability[1][mid], theta)
            if mass >= TAIL:
                hi = mid
            else:
                lo = mid+1
        j = lo
        previous_mass = F() if j == 0 else self.interpolate(
            self.probability[0][j-1], self.probability[1][j-1], theta)
        previous_reward = F() if j == 0 else self.interpolate(
            self.reward_sum[0][j-1], self.reward_sum[1][j-1], theta)
        risk = checked((-previous_reward-self.rewards[j]*(TAIL-previous_mass))/TAIL)
        mean = self.interpolate(self.reward_sum[0][-1], self.reward_sum[1][-1], theta)
        calls = self.interpolate(self.calls[0], self.calls[1], theta)
        return dict(mean=mean, risk=risk, calls=calls,
                    J=checked(mean-GAMMA*risk-COST*calls))


def all_prior(candidate_endpoints, parent_endpoints, safe_endpoints, consume, counts):
    candidate, parent, safe = map(PriorFamily,
                                  (candidate_endpoints, parent_endpoints, safe_endpoints))
    need(all(threshold(p, ETA)['valid'] for p, _ in safe_endpoints), 'SAFE_COMMON_ETA1')
    cuts = sorted({F(), F(1)} | candidate.cuts() | parent.cuts())
    need(len(cuts) <= 552, 'ALL_PRIOR_CUT_BOUND')
    minima, worst_j, worst_theta = None, None, None
    safe_delta_min, safe_delta_max = None, None
    common_candidate = all(threshold(p, ETA)['valid'] for p, _ in candidate_endpoints)
    parent_eta = statistics(*parent_endpoints[0])['risk']
    common_parent = all(threshold(p, parent_eta)['valid'] for p, _ in parent_endpoints)
    for i, theta in enumerate(cuts):
        c, p, s = candidate.statistics(theta), parent.statistics(theta), safe.statistics(theta)
        gaps = slack(c, p)
        minima = list(gaps) if minima is None else [min(a, b) for a, b in zip(minima, gaps)]
        if worst_j is None or c['J'] < worst_j:
            worst_j, worst_theta = c['J'], theta
        ds = checked(c['J']-s['J'])
        safe_delta_min = ds if safe_delta_min is None else min(ds, safe_delta_min)
        safe_delta_max = ds if safe_delta_max is None else max(ds, safe_delta_max)
        consume(i, theta, (c, p, s), gate(c, p))
        counts['prior_cut_points_completed'] += 1
        counts['prior_metric_sets_completed'] += 3
    passes = minima[0] >= 0 and minima[1] >= 0 and minima[2] >= 0 and minima[3] > 0
    return {'cut_count': len(cuts), 'minimum_budget_and_J_slacks': tuple(minima),
            'all_theta_four_gates': passes, 'worst_J': worst_j, 'worst_theta': worst_theta,
            'relative_safe_J_range': (safe_delta_min, safe_delta_max),
            'candidate_common_eta1': common_candidate,
            'parent_common_endpoint_risk_threshold': common_parent,
            'parent_threshold': parent_eta,
            'quantifier': 'This one fixed root probability and one fixed complete policy, all theta in [0,1].'}
