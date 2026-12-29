"""Exact finite fixed-table LP with row ratio caps and four global quality gates.

No exp/log, learned coefficients, sampler, generator, or candidate execution here.
The original small LP's rational admission and elimination are inherited unchanged.
"""
from fractions import Fraction as F
from itertools import combinations,product
from math import comb
from exact_policy_lp import Problem,Constraint,rational,dot,linear_solve
from ratio_faces import row_faces,ratios_admitted,face_record,MAX_PRIMAL_SYSTEMS,MAX_DUAL_SYSTEMS

def _exact_return_tree(value):
    stack=[value];nodes=0
    while stack:
        v=stack.pop();nodes+=1
        if nodes>20000:raise ValueError('Bounded exact result tree')
        if type(v) is F:
            if max(abs(v.numerator).bit_length(),v.denominator.bit_length())>32768:
                raise ValueError('Returned rational bit bound')
        elif type(v) is int:
            if abs(v).bit_length()>32768:raise ValueError('Returned integer bit bound')
        elif v is None or type(v) in (str,bool):pass
        elif type(v) in (tuple,list):stack.extend(v)
        elif type(v) is dict:
            if any(type(k) is not str for k in v):raise TypeError('String-keyed exact result')
            stack.extend(v.values())
        else:raise TypeError('Exact result only; no float coercion')

def admitted(problem,ratios):
    if type(problem) is not Problem:raise TypeError('Exact inherited Problem')
    p=problem.admitted()
    if any(len(g.name)>128 for g in p.constraints):raise ValueError('Bounded constraint names')
    return p,ratios_admitted(ratios,len(p.weights))

def feasible(p,ratios,x):
    r,k=len(p.weights),len(p.costs[0])
    if len(x)!=r*k or any(v<0 for v in x):return False
    for i in range(r):
        row=x[i*k:(i+1)*k]
        if sum(row)!=p.weights[i] or max(row)>ratios[i]*min(row):return False
    return all(dot(g.coefficients,x)<=g.upper for g in p.constraints)

def _product_affine(p,faces):
    k=len(p.costs[0]);n=len(p.weights)*k
    base=tuple(p.weights[i]*faces[i].base[a] for i in range(len(faces)) for a in range(k))
    directions=[]
    for i,face in enumerate(faces):
        for direction in face.directions:
            directions.append(tuple(p.weights[i]*direction[j-i*k] if i*k<=j<(i+1)*k else F() for j in range(n)))
    return base,tuple(directions)

def _dual_structure(p,ratios,x):
    r,k=len(p.weights),len(p.costs[0]);n=r*k
    variable_rows=tuple(i for i in range(r) if ratios[i]>1 and k>1)
    columns=tuple(i*k+a for i in variable_rows for a in range(k))
    fixed_columns=tuple(j for j in range(n) if j not in columns)
    c=tuple(v for row in p.costs for v in row)
    fixed_cost=sum((c[j]*x[j] for j in fixed_columns),F())
    eq=tuple(tuple(F(int(j//k==i)) for j in columns) for i in variable_rows)
    rhs=tuple(p.weights[i] for i in variable_rows)
    active=[]
    for index,g in enumerate(p.constraints):
        if dot(g.coefficients,x)==g.upper:
            active.append({'kind':'quality','index':index,
                'coefficients':tuple(g.coefficients[j] for j in columns),
                'upper':g.upper-sum((g.coefficients[j]*x[j] for j in fixed_columns),F())})
    for i in variable_rows:
        for a in range(k):
            for b in range(k):
                if a!=b and x[i*k+a]==ratios[i]*x[i*k+b]:
                    active.append({'kind':'ratio','row':i,'high':a,'low':b,
                        'coefficients':tuple(F(int(j==i*k+a))-ratios[i]*int(j==i*k+b) for j in columns),
                        'upper':F()})
    return {'variable_rows':variable_rows,'columns':columns,'fixed_columns':fixed_columns,
        'fixed_cost':fixed_cost,'eq':eq,'rhs':rhs,'active':tuple(active),
        'costs':tuple(c[j] for j in columns)}

def _global_dual(p,ratios,x,value):
    q=_dual_structure(p,ratios,x)
    if not q['columns']:
        if q['fixed_cost']!=value:raise ArithmeticError('Unique-point cost')
        return {'kind':'all_rows_fixed','lower_bound':value,'bases_visited':0,
            'declared_bases':0,'fixed_columns':q['fixed_columns']}
    need=len(q['columns'])-len(q['variable_rows'])
    declared=comb(len(q['active']),need) if len(q['active'])>=need else 0
    if declared>MAX_DUAL_SYSTEMS:raise ValueError('Predeclared active dual-basis bound')
    visited=0
    for choice in combinations(range(len(q['active'])),need):
        visited+=1;selected=tuple(q['active'][j] for j in choice)
        matrix=q['eq']+tuple(g['coefficients'] for g in selected)
        rhs=q['rhs']+tuple(g['upper'] for g in selected)
        m=linear_solve(tuple(zip(*matrix)),tuple(-v for v in q['costs']))
        if m is None or any(v<0 for v in m[len(q['variable_rows']):]):continue
        lower=q['fixed_cost']-dot(m,rhs)
        if lower!=value:raise ArithmeticError('Exact ratio LP primal/dual equality')
        return {'kind':'active_original_inequalities','variable_rows':q['variable_rows'],
            'columns':q['columns'],'fixed_columns':q['fixed_columns'],'fixed_cost':q['fixed_cost'],
            'active_indices':choice,'selected':selected,'multipliers':m,'lower_bound':lower,
            'bases_visited':visited,'declared_bases':declared}
    raise ArithmeticError('Missing exact global dual lower bound after complete active search')

def solve_ratio(problem,ratios):
    p,ratios=admitted(problem,ratios)
    r,k=len(p.weights),len(p.costs[0]);g=len(p.constraints)
    c=tuple(v for row in p.costs for v in row)
    families=tuple(row_faces(k,v) for v in ratios)
    declared=sum(comb(g,sum(len(f.directions) for f in faces))
        for faces in product(*families) if sum(len(f.directions) for f in faces)<=g)
    if declared>MAX_PRIMAL_SYSTEMS:raise ValueError('Predeclared complete face-intersection bound')
    best=best_x=chosen=None;visited=nonsingular=valid=0
    for faces in product(*families):
        dimension=sum(len(f.directions) for f in faces)
        if dimension>g:continue
        base,directions=_product_affine(p,faces)
        for selected in combinations(range(g),dimension):
            visited+=1
            matrix=tuple(tuple(dot(p.constraints[j].coefficients,d) for d in directions) for j in selected)
            rhs=tuple(p.constraints[j].upper-dot(p.constraints[j].coefficients,base) for j in selected)
            y=linear_solve(matrix,rhs)
            if y is None:continue
            nonsingular+=1
            x=tuple(base[j]+sum((y[t]*directions[t][j] for t in range(dimension)),F()) for j in range(r*k))
            if not feasible(p,ratios,x):continue
            valid+=1;v=dot(c,x)
            if best is None or (v,x)<(best,best_x):
                best,best_x=v,x
                chosen={'row_faces':tuple(face_record(f) for f in faces),
                    'dimension':dimension,'selected_quality':selected,'coordinates':y}
    if visited!=declared:raise ArithmeticError('Incomplete face-intersection enumeration')
    stats={'systems':visited,'declared_systems':declared,'nonsingular':nonsingular,
        'feasible_systems':valid,'row_faces':tuple(len(f) for f in families),
        'primal_system_bound':MAX_PRIMAL_SYSTEMS,'dual_system_bound':MAX_DUAL_SYSTEMS}
    if best is None:
        return {'status':'INFEASIBLE','stats':stats,'scope':'Complete exact vertices of the admitted compact ratio polytope cut by at most four global gates'}
    pi=tuple(tuple(best_x[i*k+a]/p.weights[i] for a in range(k)) for i in range(r))
    dual=_global_dual(p,ratios,best_x,best)
    result={'status':'OPTIMAL','x':best_x,'policy':pi,'value':best,'ratios':ratios,
        'dual':dual,'vertex_witness':chosen,'stats':stats,
        'scope':'Fixed rational costs/laws/fees, free per-row probabilities under ratio and quality constraints; no shared-neural realization claim'}
    verify_solution(p,ratios,result)
    return result

def verify_solution(problem,ratios,result):
    """No optimization rerun: check one returned primal and complete dual witness."""
    p,ratios=admitted(problem,ratios);r,k=len(p.weights),len(p.costs[0])
    _exact_return_tree(result)
    if type(result) is not dict or result.get('status')!='OPTIMAL':raise ValueError('Optimal result required')
    x=tuple(result['x']);c=tuple(v for row in p.costs for v in row)
    if not feasible(p,ratios,x) or dot(c,x)!=result['value']:raise ValueError('Original primal gate')
    pi=tuple(tuple(x[i*k+a]/p.weights[i] for a in range(k)) for i in range(r))
    if result['policy']!=pi or result['ratios']!=ratios:raise ValueError('Normalized returned policy')
    q=_dual_structure(p,ratios,x);d=result['dual']
    if not q['columns']:
        if d['kind']!='all_rows_fixed' or d['lower_bound']!=q['fixed_cost'] or d['fixed_columns']!=q['fixed_columns']:
            raise ValueError('Unique fixed-row dual')
    else:
        choice=d['active_indices'];need=len(q['columns'])-len(q['variable_rows'])
        if len(choice)!=need or len(set(choice))!=need or any(type(j) is not int or not 0<=j<len(q['active']) for j in choice):
            raise ValueError('Original active-row indices')
        selected=tuple(q['active'][j] for j in choice)
        if d['kind']!='active_original_inequalities' or d['selected']!=selected:
            raise ValueError('Exact original inequality reconstruction')
        for key in ('variable_rows','columns','fixed_columns','fixed_cost'):
            if d[key]!=q[key]:raise ValueError('Original reduced row binding')
        matrix=q['eq']+tuple(a['coefficients'] for a in selected)
        rhs=q['rhs']+tuple(a['upper'] for a in selected);m=d['multipliers']
        if len(m)!=len(matrix) or any(v<0 for v in m[len(q['variable_rows']):]):
            raise ValueError('Dual multiplier signs')
        if any(dot(m,col)!=-cost for col,cost in zip(zip(*matrix),q['costs'])):
            raise ValueError('Exact dual stationarity')
        if d['lower_bound']!=q['fixed_cost']-dot(m,rhs):raise ValueError('Exact dual lower bound')
    if d['lower_bound']!=result['value']:raise ValueError('Exact primal-dual equality')
    return {'passed':True,'primal_value':result['value'],'dual_lower':d['lower_bound'],
        'scope':'Exact supplied rational ratio LP; no enumeration rerun, no actual actor realization'}

def robust_ratio_bounds(weights,cost_lower,cost_upper,ratio_lower,ratio_upper,constraint_intervals):
    lo=Problem(weights,cost_lower).admitted();hi=Problem(weights,cost_upper).admitted()
    rl=ratios_admitted(ratio_lower,len(lo.weights));ru=ratios_admitted(ratio_upper,len(lo.weights))
    if len(lo.costs)!=len(hi.costs) or len(lo.costs[0])!=len(hi.costs[0]) or any(a>b for a,b in zip(rl,ru)):
        raise ValueError('Ordered equal-shape ratio/cost intervals')
    if any(a>b for ar,br in zip(lo.costs,hi.costs) for a,b in zip(ar,br)):
        raise ValueError('Ordered cost intervals')
    relaxed=[];conservative=[]
    for name,al,au,bl,bu in constraint_intervals:
        al=tuple(map(rational,al));au=tuple(map(rational,au));bl=rational(bl);bu=rational(bu)
        if len(al)!=len(au) or any(a>b for a,b in zip(al,au)) or bl>bu:
            raise ValueError('Ordered quality intervals')
        relaxed.append(Constraint(name,al,bu));conservative.append(Constraint(name,au,bl))
    lower=solve_ratio(Problem(lo.weights,lo.costs,tuple(relaxed)),ru)
    if lower['status']=='INFEASIBLE':
        return {'status':'REAL_PROBLEM_INFEASIBLE_WITHIN_INPUT_INTERVALS','relaxed':lower}
    upper=solve_ratio(Problem(hi.weights,hi.costs,tuple(conservative)),rl)
    if upper['status']=='INFEASIBLE':
        return {'status':'CONSERVATIVE_INFEASIBLE_REAL_FEASIBILITY_UNRESOLVED','relaxed':lower,'conservative':upper}
    L,U=lower['value'],upper['value']
    if not 0<L<=U:raise ArithmeticError('Positive ordered bounded-ratio cost bracket')
    return {'status':'BOUNDED_FEASIBLE','cost_lower':L,'cost_upper':U,'gap_exponential_ratio':U/L,
        'feasible_policy':upper['policy'],'relaxed':lower,'conservative':upper,
        'utility_gap_bound':'log(gap_exponential_ratio)/eta for the same fixed eta > 0',
        'scope':'Rational input enclosures are caller obligations; no exp/log or shared-neural realization supplied'}
