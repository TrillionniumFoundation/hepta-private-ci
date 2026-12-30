"""Finite certificates and continuous weighted quadratic HJB on small examples."""
from fractions import Fraction as F
from itertools import combinations, product
import json
import math

import numpy as np
from scipy.integrate import solve_ivp

if __package__:
    from . import multi_coupling as mc
else:
    import multi_coupling as mc


def quartic_conflict():
    """Exact primal/dual certificates. Unit marginals first, then scale by 1/2."""
    w = (-7, -5, 6, 5, 1, 9)
    data = (
        ((2,), (6, 8, 16, 33), (-35, -25, 26, 25, 1, 39)),
        ((4,), (13, 16, 34), (-735, -495, 496, 495, 1, 751)),
        ((2, 4), (13, 16, 34), (-774, -522, 524, 522, 2, 794)),
    )
    checks = []
    for powers, partition, y in data:
        rates = tuple((m, F(1)) for m in partition)
        assert mc.marginals(6, rates) == (1,)*6

        def cost(m):
            delta = sum(mc.bit(m, i)*v for i, v in enumerate(w))
            return sum(delta**p for p in powers)

        optimum = sum(cost(m) for m in partition)
        assert sum(y) == optimum
        for m in range(1, 64):
            assert sum(mc.bit(m, i)*v for i, v in enumerate(y)) <= cost(m)
        checks.append(dict(powers=powers, partition_masks=partition, dual=y,
                           optimum_unit_rates=optimum, inequalities=63))
    gap = F(checks[2]['optimum_unit_rates'] - checks[0]['optimum_unit_rates']
            - checks[1]['optimum_unit_rates'], 2)
    assert gap == 1
    t = F(1, 10_000_000)
    cap = max(sum(x for x in w if x > 0), -sum(x for x in w if x < 0))
    # exp(-3t) >= 1-3t. Poisson(3t) tail after one event <= (3t)^2/2.
    bound = gap*(1-3*t)*t/5 - (cap**2 + cap**4)*(3*t)**2/2
    assert bound > 0
    return dict(weights=w, checks=checks, gap_rate_half=str(gap), T=str(t),
                normalized_loss_gap_at_least=str(bound), lower_float=float(bound))


def exact_cases():
    tri = ((0,1,-1), (1,2,-1), (0,2,-1))
    cycle = ((0,1,1), (1,2,1), (2,3,1), (3,0,-1))
    assert mc.balanced_signs(3, tri) is None
    assert mc.balanced_signs(4, cycle) is None
    examples = {}
    for name, roles in {
        'all_pair_sums': ((1,1,0), (1,0,1), (0,1,1)),
        'two_sums_one_difference': ((1,1,0), (1,0,-1), (0,1,1)),
        'total_alone': ((1,1,1),),
        'total_and_difference': ((1,1,1), (1,-1,0)),
        'sum_and_difference_same_pair': ((1,1), (1,-1))
    }.items():
        policy, layers = mc.viable(len(roles[0]), roles)
        examples[name] = dict(roles=roles, removed_layers=layers, viable=sorted(policy),
                              policy={str(a): [(m,str(r)) for m,r in row]
                                      for a,row in policy.items()})
    local = {}
    for name, q, goals in [('triangle', (1,1,1), tri),
                           ('cycle_equal', (1,1,1,1), cycle),
                           ('cycle_unequal', (1,3,1,3), cycle)]:
        local[name] = dict(q=q, goals=goals, states=[
            a for a in range(1 << len(q)) if mc.pair_action(a,q,goals) is not None])
    return dict(viability=examples, local_pairs=local, basic_action_counts=[
        len(mc.vertices((F(1,2),)*n)) for n in range(1,5)])


def exact_sign_check(n=4):
    """Exhaust all signed partial graphs and states for equal rates."""
    q = (1,)*n
    allowed = {}
    edges = tuple(combinations(range(n), 2))
    actions = mc.vertices(q)
    for i, j in edges:
        for orientation in (-1, 1):
            allowed[i,j,orientation] = sum(1 << k for k, row in enumerate(actions)
                if all(mc.pair_ok(0, m, q, ((i,j,orientation),)) for m,_ in row))
    balanced = 0
    for spec in product((-1, 0, 1), repeat=len(edges)):
        goals = tuple((i,j,d) for (i,j), d in zip(edges,spec) if d)
        tau = mc.balanced_signs(n, goals)
        all_feasible = True
        for a in range(1 << n):
            candidates = (1 << len(actions))-1
            for i,j,d in goals:
                factor = (1-2*mc.bit(a,i))*(1-2*mc.bit(a,j))
                candidates &= allowed[i,j,d*factor]
            if not candidates:
                all_feasible = False
        assert (tau is not None) == all_feasible
        balanced += int(all_feasible)
    return dict(n=n, signed_graphs=3**len(edges), states=1 << n, balanced=balanced)


class Quadratic:
    """State-only continuous HJB for deterministic initial B and A.

    h and v are rational for exact vertex enumeration, subsequent ODE operations
    use doubles. A row of W includes the square root of the objective weight.
    """
    def __init__(self, h, v, W):
        h = tuple(map(F, h))
        v = tuple(map(F, v))
        n = len(h)
        assert len(v) == n and all(0 <= x <= 1 for x in h) and min(v) > 0
        self.n = n
        self.k = .75 * np.array(v, float)
        self.nu = np.array([float(x*(F(1,2)+y)) for x,y in zip(v,h)])
        self.c = self.k * np.array(h, float) / 4
        self.W = np.atleast_2d(np.array(W, float))
        assert self.W.shape[1] == n
        count = 1 << n
        self.deltas = np.array([[[mc.jump(a,m,i) for i in range(n)]
                             for m in range(count)] for a in range(count)], float)
        self.hazards, actions = [], []
        for a in range(count):
            q = tuple(v[i]*(h[i] if mc.bit(a,i) else F(1,2)) for i in range(n))
            self.hazards.append(q)
            actions.append(mc.vertices(q))
        self.actions = actions
        max_len = max(map(len, actions))
        self.rates = np.zeros((count,max_len,count))
        for a, rows in enumerate(actions):
            for j in range(max_len):
                for m,r in rows[j % len(rows)]:
                    self.rates[a,j,m] = float(r)
        self.next = np.bitwise_xor.outer(np.arange(count), np.arange(count))

    def impulse(self, s):
        delta = self.nu - self.k
        core = np.full_like(delta,s)
        np.divide(-np.expm1(-delta*s), delta, out=core, where=(delta != 0))
        return self.c * np.exp(-self.k*s) * core

    def cost(self, s):
        gains = (self.deltas * self.impulse(s)) @ self.W.T
        return (gains*gains).sum(axis=-1)

    def fixed(self, policy):
        rows = np.zeros((1<<self.n,1<<self.n))
        for a, q in enumerate(self.hazards):
            action = policy(a, q)
            assert mc.marginals(self.n, action) == q
            for m,r in action:
                rows[a,m] += float(r)
        return rows

    def solve(self, horizon, mode="min", tol=1e-11):
        fixed = self.fixed(mode) if callable(mode) else None

        def rhs(s, value):
            immediate = self.cost(s)
            returns = immediate + value[self.next] - value[:, None]
            if fixed is not None:
                return (returns*fixed).sum(axis=1)
            scores = (returns[:,None,:]*self.rates).sum(axis=2)
            if mode == "min":
                return scores.min(axis=1)
            if mode == "max":
                return scores.max(axis=1)
            if mode == "greedy":
                myopic = (immediate[:,None,:]*self.rates).sum(axis=2)
                return scores[np.arange(len(scores)), myopic.argmin(axis=1)]
            raise ValueError("unknown optimization")
        steps = 16 if tol >= 1e-8 else 64
        result = solve_ivp(rhs,(0.,horizon),np.zeros(1 << self.n),method='DOP853',
                           atol=tol*1e-2,rtol=tol,max_step=horizon/steps)
        if not result.success:
            raise RuntimeError(result.message)
        return result.y[:,-1]


def symmetric(horizon):
    k = .75
    def integ(x):
        return -math.expm1(-x*horizon)/x
    v = .5 * (.09375/.25)**2 * (integ(1.5) - 2*integ(1.75) + integ(2))
    e = math.exp(-k*horizon)
    m = .125 * (integ(1) - e*integ(1-k))
    m2 = .125**2 * (integ(1) - 2*e*integ(1-k) + e**2*integ(1-2*k))
    pair_separate = m2 - m*m
    total = Quadratic([.5]*3,[1]*3,[(1,1,1)])
    combined = Quadratic([.5]*3,[1]*3,[(1,1,0),(1,0,1),(0,1,1)])
    minimum = total.solve(horizon)
    maximum = total.solve(horizon,"max")
    cancel = total.solve(horizon,lambda a,q:mc.cancel(a,q,(1,1,1)))
    aligned = total.solve(horizon,lambda a,q:mc.aligned(a,q,(1,1,1)))
    independent = total.solve(horizon,lambda a,q:mc.independent(q))
    shared = combined.solve(horizon)
    assert np.max(abs(cancel-minimum)) < 1e-10
    assert np.max(abs(aligned-maximum)) < 1e-10
    assert abs(v-minimum[1]) < 1e-10 and abs(4*v-shared[1]) < 1e-10
    assert pair_separate-3*v < 0
    return dict(T=horizon, initial_mask=1, single_closed=v,
                pair_losses_separately=pair_separate,
                impossible_pairwise_sum_variance=pair_separate-3*v,
                sum_min=float(minimum[1]), sum_independent=float(independent[1]),
                sum_max=float(maximum[1]), shared_pair_min=float(shared[1]),
                policy_error_max=float(max(abs(cancel-minimum).max(),abs(aligned-maximum).max())))


def heterogeneous(W, horizon=2.):
    h = [F(1,2),F(2,5),F(3,4)]
    v = [1,F(4,5),F(6,5)]
    model = Quadratic(h,v,W)
    opt = model.solve(horizon)
    coarse = model.solve(horizon,tol=1e-8)
    naive = model.solve(horizon,lambda a,q:mc.independent(q))
    greedy = model.solve(horizon,"greedy")
    assert np.all(opt <= greedy + 1e-8) and np.all(opt <= naive + 1e-8)
    assert np.max(greedy-opt) > 1e-4
    return dict(h=list(map(str,h)),v=list(map(str,v)),W=W,T=horizon,
                minimum=opt.tolist(),greedy=greedy.tolist(),independent=naive.tolist(),
                min_coarse_max_abs=float(abs(opt-coarse).max()))


def main():
    return dict(exact=exact_cases(), signed=exact_sign_check(), nonlinear=quartic_conflict(),
                symmetric=symmetric(2.),
                heterogeneous=heterogeneous([(-3,-2,0),(4,-4,-2)]),
                heterogeneous_single=heterogeneous([(-3,-4,3)]))


if __name__ == "__main__":
    print(json.dumps(main(), sort_keys=True, indent=2))
