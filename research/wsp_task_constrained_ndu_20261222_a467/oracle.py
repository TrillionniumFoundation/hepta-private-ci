"""Exact finite pooled mean/call/CVaR oracle; this does not optimize weights."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json

TERMINALS = (0, 4, 5)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def augment(law, posterior, state_cap=100000, atom_cap=100000):
    """Retain exact cumulative fees on all positive-mass legal paths."""
    n = law['n']
    costs = [set() for _ in range(n)]
    costs[0].add(F(0))
    running = 1
    for i in range(n):
        for fee0 in tuple(costs[i]):
            for a in (1, 2, 3):
                if not law['masks'][i][a]:
                    continue
                for p, child, fee in law['edges'][i][a]:
                    if p and fee0+fee not in costs[child]:
                        costs[child].add(fee0+fee)
                        running += 1
                        need(running <= state_cap, 'augmented state cap')
    nodes = [(i, z) for i in range(n) for z in sorted(costs[i])]
    index = {node:k for k,node in enumerate(nodes)}
    actions, knots = [], set()
    for k, (i,z) in enumerate(nodes):
        row = {}
        for a in range(6):
            if not law['masks'][i][a]:
                continue
            if a in TERMINALS:
                if a == 0:
                    atoms = [(F(1),-z)]
                else:
                    right = posterior[i] if a == 5 else 1-posterior[i]
                    atoms = [(p,r) for p,r in ((right,1-z),(1-right,-1-z)) if p]
                need(sum(p for p,_ in atoms) == 1, 'terminal normalization')
                row[a] = {'terminal':atoms}
                knots.update(-r for _,r in atoms)
            else:
                edges = [(p,index[(child,z+fee)]) for p,child,fee in law['edges'][i][a] if p]
                need(all(child > k for _,child in edges), 'augmented DAG')
                need(sum(p for p,_ in edges) == 1, 'edge normalization')
                row[a] = {'edges':edges}
        need(bool(row), 'nonempty action set')
        actions.append(row)
    need(len(knots) <= atom_cap, 'terminal support cap')
    return {'nodes':nodes,'actions':actions,'knots':sorted(knots),'base_states':n}


def fixed_eta(model, eta, kappa, call_cost, tail):
    need(kappa >= 0 and call_cost >= 0 and 0 < tail <= 1, 'objective domain')
    values = [F(0)]*len(model['nodes'])
    policy = [None]*len(values)
    for i in range(len(values)-1,-1,-1):
        for a,rule in model['actions'][i].items():
            if 'terminal' in rule:
                q = -call_cost + sum((p*(r-kappa/tail*max(-r-eta,F(0)))
                                     for p,r in rule['terminal']),F(0))
            else:
                q = -call_cost + sum((p*values[j] for p,j in rule['edges']),F(0))
            if policy[i] is None or q > values[i]:
                values[i],policy[i] = q,a
    return values[0],tuple(policy)


def distribution(model, policy):
    mass = [F(0)]*len(model['nodes'])
    mass[0] = F(1)
    pmf,calls = defaultdict(F),F(0)
    for i,p0 in enumerate(mass):
        need(policy[i] in model['actions'][i], 'legal complete policy')
        if not p0:
            continue
        calls += p0
        rule = model['actions'][i][policy[i]]
        if 'terminal' in rule:
            for p,r in rule['terminal']:
                pmf[r] += p0*p
        else:
            for p,j in rule['edges']:
                mass[j] += p0*p
    need(sum(pmf.values()) == 1, 'complete PMF')
    return dict(pmf),calls


def pooled(distributions, weights):
    need(len(distributions) == len(weights) and sum(weights) == 1, 'mixture normalization')
    pmf,calls = defaultdict(F),F(0)
    for (dist,count),w in zip(distributions,weights):
        need(w > 0, 'positive world weights')
        calls += w*count
        for r,p in dist.items():
            pmf[r] += w*p
    return dict(pmf),calls


def cvar(pmf, tail):
    left,total = tail,F(0)
    for r,p in sorted(pmf.items()):
        take = min(left,p)
        total -= take*r
        left -= take
        if not left:
            break
    need(left == 0, 'complete tail mass')
    return total/tail


def metrics(pmf, calls, kappa, call_cost, tail):
    mean = sum((r*p for r,p in pmf.items()),F(0))
    risk = cvar(pmf,tail)
    return {'mean':mean,'calls':calls,'pooled_loss_CVaR':risk,
            'NDU':mean-call_cost*calls-kappa*risk}


def optimize(models, weights, kappa, call_cost, tail, progress=None):
    """Enumerate union loss knots and solve exact DP with one shared eta."""
    knots = sorted(set().union(*(set(m['knots']) for m in models)))
    need(bool(knots), 'finite nonempty terminal support')
    if kappa == 0:
        knots = [F(0)]
    best = None
    for ordinal,eta in enumerate(knots):
        evaluated = [fixed_eta(m,eta,kappa,call_cost,tail) for m in models]
        value = sum((w*v for w,(v,_) in zip(weights,evaluated)),F(0))-kappa*eta
        if best is None or value > best['value']:
            best = {'value':value,'eta':eta,'policies':[p for _,p in evaluated]}
        if progress is not None:
            progress(ordinal+1,len(knots))
    pmf,calls = pooled([distribution(m,p) for m,p in zip(models,best['policies'])],weights)
    measured = metrics(pmf,calls,kappa,call_cost,tail)
    need(measured['NDU'] == best['value'], 'attained global NDU identity')
    if kappa:
        eta_form = best['eta'] + sum((p*max(-r-best['eta'],F(0)) for r,p in pmf.items()),F(0))/tail
        need(eta_form == measured['pooled_loss_CVaR'], 'winning eta minimizes pooled CVaR')
    best.update(metrics=measured,pmf=pmf,knots_evaluated=len(knots))
    return best


def policy_pin(policies):
    raw = json.dumps([list(x) for x in policies],separators=(',',':')).encode()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def exact_record(value):
    if isinstance(value,F):
        return {'exact':str(value),'display':float(value)}
    if isinstance(value,dict):
        return {str(k):exact_record(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [exact_record(v) for v in value]
    return value
