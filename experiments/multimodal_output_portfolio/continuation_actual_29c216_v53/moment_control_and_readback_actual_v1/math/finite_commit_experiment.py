"""Bounded exhaustive numerical study of finite-rank moment-NDU control.

Two states, two stochastic flow actions, true Stop and one rank-decreasing
instantaneous reset per state. All stationary deterministic policies are
enumerated. This diagnoses the proved real-arithmetic finite model; it does not
claim directed-rounding certification, neural training or a physical decoder.
"""
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time

START = time.monotonic()
DEADLINE = START + 240.0
TOL = 2e-13
POLICY_TOL = 2e-12
COUNTERS = {'backup_calls': 0, 'fixed_point_sweeps': 0, 'fixed_policies': 0}

def guard():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError('finite-commit numerical work exceeded 240 seconds')

def logcosh(y):
    a = abs(y)
    return a + math.log1p(math.exp(-2*a)) - math.log(2.0)

def backup(values, counts, reward, case):
    """Bracketed scalar inverse of the original moment backup, all mass retained."""
    COUNTERS['backup_calls'] += 1
    h, rho, lam, beta = (case[x] for x in ['h', 'rho', 'lambda', 'beta'])
    den = sum(counts)
    assert den > 0 and all(c >= 0 for c in counts)
    p = [c/den for c in counts]
    mean = sum(p[i]*values[i] for i in range(2))
    variance = sum(p[i]*(values[i]-mean)**2 for i in range(2))
    rhs = mean - beta*variance/(math.sqrt(1+variance/h)+1) + h*reward
    lo, hi = -case['M_max'], 0.0
    def fun(x):
        return (1+h*rho)*x + h*lam*logcosh(x) - rhs
    assert fun(lo) <= 1e-14 and fun(hi) >= -1e-14
    u = min(hi, max(lo, rhs/(1+h*rho)))
    for _ in range(32):
        f = fun(u)
        if abs(f) <= 2e-15:
            break
        if f > 0:
            hi = u
        else:
            lo = u
        candidate = u - f/(1+h*rho+h*lam*math.tanh(u))
        u = candidate if lo < candidate < hi else (lo+hi)/2
    else:
        raise AssertionError('root solve did not meet declared residual')
    assert -case['M_max']-1e-12 <= u <= 1e-12
    return u

def options(case, k, state, current, lower):
    vals = [case['stop'][state]]
    for action in range(2):
        vals.append(backup(current, case['counts'][state][action],
                           case['rewards'][state][action], case))
    if k:
        target = case['reset_to'][state]
        vals.append(lower[target] - case['fee'][state])
    return vals

def one_layer(case, k, lower, policy=None, tol=TOL):
    """Simultaneous Jacobi iteration; reset only reads the fixed lower rank."""
    bound = case['M0'] + k*case['C']
    current = [-bound, -bound]
    for iteration in range(3000):
        if iteration % 32 == 0:
            guard()
        nxt, choices = [], []
        for state in range(2):
            opts = options(case, k, state, current, lower)
            selected = max(range(len(opts)), key=lambda i: opts[i]) if policy is None else policy[state]
            nxt.append(opts[selected]); choices.append(selected)
        COUNTERS['fixed_point_sweeps'] += 1
        difference = max(abs(nxt[i]-current[i]) for i in range(2))
        assert min(nxt) >= -bound-1e-11 and max(nxt) <= 1e-11
        current = nxt
        if difference <= tol:
            return current, choices, iteration+1
    raise AssertionError('fixed point iteration cap reached')

def evaluate_all(case, optimal):
    """Every joint stationary policy; cache exact same lower-policy evaluations."""
    p0 = list(itertools.product(range(3), repeat=2))
    pk = list(itertools.product(range(4), repeat=2))
    paths = [((), None)]
    records = []
    for k in range(case['K']+1):
        policies = p0 if k == 0 else pk
        nxt = []
        maxima = [-math.inf]*2
        max_policy = [None]*2
        for history, lower in paths:
            for policy in policies:
                values, _, sweeps = one_layer(case, k, lower, policy, POLICY_TOL)
                COUNTERS['fixed_policies'] += 1
                full = history + (policy,)
                for state in range(2):
                    if values[state] > maxima[state]:
                        maxima[state] = values[state]; max_policy[state] = full
                nxt.append((full, values))
        error = max(abs(maxima[i]-optimal[k][i]) for i in range(2))
        assert error < 3e-10, ('enumeration discrepancy', k, error)
        records.append({'rank': k, 'joint_policies_at_rank': len(nxt),
                        'enumerated_maximum': maxima, 'witness_policies': max_policy,
                        'difference_from_bellman': error})
        paths = nxt
    return records

def finite_expansion(case, k, depth, state, memo):
    """Independent recursive finite flow-horizon expansion; no fixed-point loop."""
    key = (k, depth, state)
    if key in memo:
        return memo[key]
    candidate = [case['stop'][state]]
    if k:
        candidate.append(finite_expansion(case, k-1, depth, case['reset_to'][state], memo)
                         - case['fee'][state])
    if depth:
        children = [finite_expansion(case, k, depth-1, i, memo) for i in range(2)]
        for a in range(2):
            candidate.append(backup(children, case['counts'][state][a], case['rewards'][state][a], case))
    memo[key] = max(candidate)
    return memo[key]

def residual_study(case, optimal):
    gamma = 1/(1+case['h']*(case['rho']-case['lambda']))
    rows = []
    for scale in [1e-5, .002, .03]:
        candidates = []
        for k, vec in enumerate(optimal):
            bound = case['M0']+k*case['C']
            candidates.append([min(0., max(-bound, vec[s]+scale*(1 if (s+k)%2 else -1))) for s in range(2)])
        errors, residuals, bounds = [], [], []
        selected_policies, selected_values, policy_loss, policy_bounds = [], [], [], []
        selected_lower = None
        lower_bound = 0.0
        lower_policy_bound = 0.0
        for k, v in enumerate(candidates):
            lower = candidates[k-1] if k else None
            all_opts = [options(case, k, s, v, lower) for s in range(2)]
            greedy = [max(range(len(o)), key=lambda a: o[a]) for o in all_opts]
            residual = max(abs(v[s]-max(all_opts[s])) for s in range(2))
            err = max(abs(v[s]-optimal[k][s]) for s in range(2))
            bound = residual/(1-gamma) if not k else max(lower_bound+residual, residual/(1-gamma))
            selected, _, _ = one_layer(case, k, selected_lower, greedy)
            selected_lower = selected
            # Greedy selection is exact up to floats in this study: eta=0.
            polbound = residual/(1-gamma) if not k else max(lower_policy_bound+residual, residual/(1-gamma))
            loss = max(optimal[k][s]-selected[s] for s in range(2))
            assert err <= bound+2e-10 and loss <= bound+polbound+2e-10
            assert min(optimal[k][s]-selected[s] for s in range(2)) >= -2e-10
            errors.append(err); residuals.append(residual); bounds.append(bound)
            selected_policies.append(greedy); selected_values.append(selected)
            policy_loss.append(loss); policy_bounds.append(bound+polbound)
            lower_bound = bound; lower_policy_bound = polbound
        rows.append({'perturbation': scale, 'candidate_values': candidates,
                     'global_two_state_residuals': residuals, 'observed_value_errors': errors,
                     'rank_recursive_value_bounds': bounds, 'greedy_policies': selected_policies,
                     'evaluated_greedy_policy_values': selected_values,
                     'greedy_policy_loss': policy_loss, 'value_plus_policy_bounds': policy_bounds})
    return rows

def cases():
    base = {'rho': 1.25, 'lambda': .25, 'beta': .4, 'h': .5, 'M0': 1.0,
            'K': 2, 'C': .1, 'stop': [-.9, -.45],
            'counts': [[[9,1],[2,8]], [[1,9],[5,5]]],
            'rewards': [[-.8,-.5],[-.15,-.35]],
            'reset_to': [1,0], 'fee': [.05,.1]}
    out = []
    for name, edits in [
        ('stochastic_reset', {}),
        ('stop_is_final', {'stop': [-.1,-.15], 'rewards': [[-.8,-.7],[-.6,-.9]], 'h': .75}),
        ('risk_free_flow', {'beta': 0., 'lambda': 0., 'rewards': [[-.1,-.2],[-.2,-.05]],
                            'stop': [-.8,-.9], 'fee': [.1,.1], 'h': .4}),
        ('strong_legal_risk', {'beta': .8, 'stop': [-.85,-.2],
                              'rewards': [[-.6,-.4],[-.4,-.3]], 'h': 1.25})]:
        c = dict(base);c.update(edits);c['name'] = name
        c['M_max'] = c['M0']+c['K']*c['C']
        assert c['rho'] > c['lambda'] >= 0 and c['beta']*c['M_max'] <= 1
        assert max(-r for row in c['rewards'] for r in row) <= (c['rho']-c['lambda'])*c['M0']
        assert 0 <= min(c['fee']) <= max(c['fee']) <= c['C']
        out.append(c)
    return out

def main():
    reports = []
    for case in cases():
        guard();optimal=[];policies=[];sweeps=[];lower=None
        for k in range(case['K']+1):
            v, p, n = one_layer(case, k, lower)
            optimal.append(v);policies.append(p);sweeps.append(n);lower=v
        enumeration = evaluate_all(case, optimal)
        expansion = []
        gamma = 1/(1+case['h']*(case['rho']-case['lambda']))
        for depth in [0,1,4,16,48]:
            memo={};v=[finite_expansion(case,case['K'],depth,s,memo) for s in range(2)]
            gap=max(abs(v[s]-optimal[-1][s]) for s in range(2))
            assert gap <= gamma**depth*case['M_max']+2e-10
            expansion.append({'flow_depth':depth,'value':v,'difference_from_infinite':gap,
                              'contraction_tail_bound':gamma**depth*case['M_max']})
        reports.append({'parameters':case,'optimal_values':optimal,'optimal_policy_indices':policies,
                        'action_index':{'0':'true_stop','1':'flow_0','2':'flow_1','3':'reset_to_rank_k_minus_1'},
                        'bellman_sweeps':sweeps,'gamma':gamma,'enumeration':enumeration,
                        'finite_expansion':expansion,'residual_study':residual_study(case,optimal)})
    all_actions={i for r in reports for p in r['optimal_policy_indices'] for i in p}
    assert {0,1,2,3} <= all_actions, ('scenario coverage missing', all_actions)
    report={'schema':'ndu.finite-rank.exhaustive-numerical.v1','passed':True,
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'cases':reports,'counters':COUNTERS,'python':sys.version,
            'max_rank':2,'states':2,'flow_actions':2,'work_budget_seconds':240,
            'wall_seconds':time.monotonic()-START,
            'machine_error_bound_proved':False,'shared_neural_policy_optimality':None,
            'actual_model_training':None,'ordinary_B_comparison':None,'HIA_execution':None}
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    out=Path('FINITE_COMMIT_ACTUAL.json')
    with out.open('xb') as f:f.write(raw)
    print(json.dumps({'passed':True,'artifact':{'path':str(out),'bytes':len(raw),
                     'sha256':hashlib.sha256(raw).hexdigest()},'cases':len(reports),
                     'counters':COUNTERS,'wall_seconds':report['wall_seconds']},sort_keys=True))

if __name__ == '__main__':
    main()
