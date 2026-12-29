"""Independent exhaustive finite policies: exact rationals or Decimal bisection."""
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import product
import math
import struct

SCALE = 10_000_000_000


def cases():
    result = []
    for nonlinear in (False, True):
        for seed in range(4):
            for beta in (0.0, 0.1):
                p = [1.0, 0.02 if nonlinear else 0.5 + 0.5*(seed % 2),
                     0.005 if nonlinear else 0.0, beta, 4.0, 0.02]
                actions = [[(12_500_000*((seed+2*s+3*a) % 5),
                             ([1, 2] if s == 0 else [3, 4] if s < 3 else [5, 6])[a])
                            for a in range(2)] for s in range(5)] + [[], []]
                terminal = [None]*5 + [-(5_000_000_000+50_000_000*seed),
                                      -(5_000_000_000+50_000_000*seed+25_000_000*(seed % 3-1))]
                result.append(dict(name=f'{"nonlinear" if nonlinear else "linear"}_{seed}_{int(beta>0)}',
                                   profile=p, layers=[0, 1, 1, 2, 2, 3, 3], actions=actions, terminal=terminal))
    for steps in (-3, -1, 1, 3):
        rho = 1.0
        for _ in range(abs(steps)):
            rho = math.nextafter(rho, 0.0 if steps < 0 else math.inf)
        result.append(dict(name=f'near_tie_{steps}', profile=[1.0, rho, 0.0, 0.1, 4.0, 0.25],
                           layers=[0, 1, 1, 2, 2, 3, 3], terminal=[None]*5+[0, -5_000_000_000],
                           actions=[[(0, 1)], [(1_250_000_000, 3), (0, 4)], [(0, 3)],
                                    [(2_500_000_000, 5)], [(0, 6)], [], []]))
    return result


def words(case):
    return [struct.pack('>d', p).hex() for p in case['profile']]


def reference(case, selected):
    linear = case['profile'][2] == 0.0
    with localcontext() as context:
        context.prec = 100
        number = Fraction if linear else Decimal
        p = [Fraction.from_float(x) if linear else Decimal.from_float(x) for x in case['profile']]
        delta, rho, lam, _, bound, _ = p
        cache = {}

        def root(value, fee):
            key = (value, fee)
            if key not in cache:
                target = value - delta*number(fee)/number(SCALE)
                if linear:
                    answer = target/(1+delta*rho)
                else:
                    low, high = -bound, number(0)
                    for _ in range(280):
                        mid = (low+high)/2
                        residual = (1+delta*rho)*mid + delta*lam*((mid.exp()+(-mid).exp())/2).ln()-target
                        if residual < 0:
                            low = mid
                        else:
                            high = mid
                    answer = (low+high)/2
                cache[key] = answer
            return cache[key]

        def policy_value(policy):
            value = [number(0)]*len(case['layers'])
            for state in reversed(range(len(value))):
                edges = case['actions'][state]
                if not edges:
                    value[state] = number(case['terminal'][state])/number(SCALE)
                else:
                    fee, target = edges[policy[state]]
                    value[state] = root(value[target], fee)
            return value

        policies = list(product(*(range(len(a)) if a else (0,) for a in case['actions'])))
        evaluated = [policy_value(pi) for pi in policies]
        optimal = [max(v[s] for v in evaluated) for s in range(len(case['layers']))]
        chosen = policy_value([0 if a is None else a for a in selected])
        action_values = [[root(optimal[target], fee) for fee, target in edges] for edges in case['actions']]
        detail = dict(arithmetic='Fraction exact' if linear else 'Decimal100/bisection280',
                      policy_count=len(policies), root_count=len(cache), optimal=list(map(str, optimal)),
                      selected_value=list(map(str, chosen)), policy_values=[[str(x) for x in v] for v in evaluated],
                      roots=[dict(value=str(v), fee=f, root=str(r)) for (v, f), r in cache.items()])
        return optimal, chosen, action_values, detail
