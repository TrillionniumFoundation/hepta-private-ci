"""An exact necessary information restriction, not a shared-NN fitting claim."""
from fractions import Fraction as F
from exact_policy_lp import Problem,Constraint,rational
from ratio_lp import admitted

def problem_record(p):
    return {'weights':p.weights,'costs':p.costs,'constraints':tuple(
        {'name':g.name,'coefficients':g.coefficients,'upper':g.upper} for g in p.constraints)}

def problem_from_record(record):
    if type(record) is not dict or set(record)!={'weights','costs','constraints'}:
        raise ValueError('Exact problem record fields')
    return Problem(record['weights'],record['costs'],tuple(
        Constraint(g['name'],g['coefficients'],g['upper']) for g in record['constraints'])).admitted()

def collapse_identical_features(problem,ratios,features):
    p,ratios=admitted(problem,ratios);r,k=len(p.weights),len(p.costs[0])
    if type(features) is not tuple or len(features)!=r or any(type(row) is not tuple for row in features):
        raise ValueError('Exact finite visible feature rows')
    f=tuple(tuple(map(rational,row)) for row in features)
    if not f or not 1<=len(f[0])<=23 or any(len(row)!=len(f[0]) for row in f):
        raise ValueError('Common one-to-23 visible coordinates, including bias if supplied')
    keys=[];mapping=[]
    for row in f:
        if row not in keys:keys.append(row)
        mapping.append(keys.index(row))
    weights=tuple(sum((p.weights[i] for i in range(r) if mapping[i]==j),F()) for j in range(len(keys)))
    costs=tuple(tuple(sum((p.weights[i]*p.costs[i][a] for i in range(r) if mapping[i]==j),F())/weights[j]
        for a in range(k)) for j in range(len(keys)))
    constraints=[]
    for g in p.constraints:
        coefficients=tuple(sum((p.weights[i]*g.coefficients[i*k+a] for i in range(r) if mapping[i]==j),F())/weights[j]
            for j in range(len(keys)) for a in range(k))
        constraints.append(Constraint(g.name,coefficients,g.upper))
    caps=tuple(min(ratios[i] for i in range(r) if mapping[i]==j) for j in range(len(keys)))
    collapsed=Problem(weights,costs,tuple(constraints)).admitted()
    return {'problem':problem_record(collapsed),'ratios':caps,'original_weights':p.weights,
        'row_to_group':tuple(mapping),'feature_rows':f,'distinct_features':tuple(keys),
        'scope':'Exact identical supplied observations share one policy; no proof these are all real observations or that unequal rows are NN-realizable'}

def lift_policy(collapse,policy):
    p=problem_from_record(collapse['problem']);r,k=len(p.weights),len(p.costs[0])
    if type(policy) is not tuple or len(policy)!=r or any(type(row) is not tuple for row in policy):
        raise ValueError('Exact grouped policy')
    pi=tuple(tuple(map(rational,row)) for row in policy)
    if any(len(row)!=k or sum(row)!=1 or any(x<0 for x in row) for row in pi):
        raise ValueError('Grouped probability rows')
    mapping=collapse['row_to_group'];weights=tuple(map(rational,collapse['original_weights']))
    if len(mapping)!=len(weights) or any(type(j) is not int or not 0<=j<r for j in mapping):
        raise ValueError('Original context mapping')
    lifted=tuple(pi[j] for j in mapping)
    x=tuple(weights[i]*lifted[i][a] for i in range(len(weights)) for a in range(k))
    return {'policy':lifted,'x':x,'row_to_group':mapping,'scope':'Algebraic expansion only; original problem/source admission remains required'}
