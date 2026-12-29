"""Independent finite-policy enumeration; no native module or deployed oracle."""
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import product
import copy
import struct

SCALE = 10_000_000_000


def cases():
    result = []
    for nonlinear in (False, True):
        for seed in range(4):
            for beta in (0.0, 0.1):
                actions = []
                for state in range(3):
                    targets = [1, 2] if state == 0 else [3, 4, 5]
                    actions.append([(125_000_000*((seed+state+2*a) % 4),
                        [(1+(seed+state+a+i) % 4, target) for i, target in enumerate(targets)])
                        for a in range(2)])
                result.append(dict(name=f'{"nonlinear" if nonlinear else "linear"}_{seed}_b{int(beta>0)}',
                    profile=[1.0, 1.0+seed/4, 0.25 if nonlinear else 0.0, beta, 4.0, 0.5],
                    layers=[0, 1, 1, 2, 2, 2], actions=actions+[[], [], []],
                    terminal=[None]*3+[-(2_000_000_000+250_000_000*seed), -10_000_000_000, -19_600_000_000]))
    for beta in (0.0, 0.1):
        result.append(dict(name=f'risk_reversal_b{int(beta>0)}', profile=[1.0, 1.0, 0.25, beta, 4.0, 0.5],
            layers=[0, 1, 1, 1], actions=[[(0, [(1, 1)]), (0, [(1, 2), (1, 3)])], [], [], []],
            terminal=[None, -10_000_000_000, 0, -19_600_000_000]))
    for beta in (0.0, 0.1):
        result.append(dict(name=f'joint_correlation_b{int(beta>0)}', profile=[1.0, 1.0, 0.0, beta, 4.0, 0.5],
            layers=[0, 1, 1, 1], actions=[[(0, [(1, 1), (1, 3)]),
                (0, [(1, 1), (2, 2), (1, 3)]), (0, [(1, 2)])], [], [], []],
            terminal=[None, 0, -10_000_000_000, -20_000_000_000],
            action_labels=['positive', 'independent', 'negative'],
            declared_semantics='equal half-weight portfolio of two marginals {0,-2}; no model execution'))
    original = next(c for c in result if c['name'] == 'nonlinear_0_b1')
    for transformation in ('scaled', 'split', 'reversed', 'zero'):
        case = copy.deepcopy(original); case['name'] = 'law_'+transformation
        for state, actions in enumerate(case['actions']):
            for action, (fee, law) in enumerate(actions):
                if transformation == 'scaled':
                    transformed = [(7*count, target) for count, target in law]
                elif transformation == 'split':
                    transformed = [(part, target) for count, target in law for part in (1, count-1)]
                elif transformation == 'reversed':
                    transformed = list(reversed(law))
                else:
                    transformed = law+[(0, law[-1][1])]
                case['actions'][state][action] = (fee, transformed)
        result.append(case)
    result.append(dict(name='terminal_domain', profile=[1.0, 1.0, 0.0, 0.0, 4.0, 0.5],
        layers=[0, 0], actions=[[], []], terminal=[-40_000_000_000, 0]))
    result.append(dict(name='budget_feedback', profile=[1.0, 1.0, 0.25, 0.1, 4.0, 0.5],
        layers=[0, 1, 1, 2, 2, 2], budget=[2, 1, 0, 0, 1, 0],
        actions=[[(250_000_000, [(1, 1), (1, 2)]), (0, [(1, 1)])],
                 [(500_000_000, [(1, 3)]), (0, [(1, 4)])], [(0, [(1, 5)])], [], [], []],
        terminal=[None]*3+[-8_000_000_000, -12_000_000_000, -16_000_000_000]))
    return result


def words(case):
    return [struct.pack('>d', p).hex() for p in case['profile']]


def reference(case, selected):
    exact = case['profile'][2] == case['profile'][3] == 0.0
    with localcontext() as context:
        context.prec = 100
        number = Fraction if exact else Decimal
        parameters = [(Fraction if exact else Decimal).from_float(x) for x in case['profile']]
        delta, rho, lam, beta, bound, _ = parameters
        cache = {}

        def backup(values, fee, law):
            key = (tuple((count, values[target]) for count, target in law), fee)
            if key not in cache:
                total = sum(count for count, _ in law)
                mean = sum(number(count)*values[target] for count, target in law)/total
                variance = sum(number(count)*(values[target]-mean)**2 for count, target in law)/total
                rhs = mean-delta*number(fee)/number(SCALE)
                if beta:
                    rhs -= beta*delta*((1+variance/delta).sqrt()-1)
                if not lam:
                    root = rhs/(1+delta*rho)
                else:
                    low, high = -bound, number(0)
                    for _ in range(320):
                        midpoint = (low+high)/2
                        lhs = (1+delta*rho)*midpoint+delta*lam*((midpoint.exp()+(-midpoint).exp())/2).ln()
                        if lhs < rhs:
                            low = midpoint
                        else:
                            high = midpoint
                    root = (low+high)/2
                cache[key] = dict(root=root, mean=mean, variance=variance, rhs=rhs)
            return cache[key]['root']

        def evaluate(policy):
            values = [number(0)]*len(case['layers'])
            for state in reversed(range(len(values))):
                actions = case['actions'][state]
                if actions:
                    fee, law = actions[policy[state]]
                    values[state] = backup(values, fee, law)
                else:
                    values[state] = number(case['terminal'][state])/number(SCALE)
            return values

        policies = list(product(*(range(len(a)) if a else (0,) for a in case['actions'])))
        evaluated = [evaluate(policy) for policy in policies]
        optimal = [max(row[s] for row in evaluated) for s in range(len(case['layers']))]
        chosen = evaluate([0 if choice is None else choice for choice in selected])
        action_values = [[backup(optimal, fee, law) for fee, law in actions] for actions in case['actions']]
        detail = dict(arithmetic='Fraction exact' if exact else 'Decimal100 / bisection320',
            policy_count=len(policies), root_count=len(cache), policies=[list(p) for p in policies],
            optimal=list(map(str, optimal)), selected_value=list(map(str, chosen)),
            policy_values=[[str(value) for value in row] for row in evaluated],
            backups=[dict(fee=key[1], law=[[count, str(value)] for count, value in key[0]],
                          **{name: str(value) for name, value in item.items()}) for key, item in cache.items()])
        return optimal, chosen, action_values, detail
