"""Small exact policy LPs with frozen exponential costs; no model/exp/log calls."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from math import comb

def rational(x):
    if type(x) not in (int,F):raise TypeError('Exact rational input; no float coercion')
    x=F(x)
    if max(abs(x.numerator).bit_length(),x.denominator.bit_length())>256:raise ValueError('Input bit bound')
    return x

@dataclass(frozen=True)
class Constraint:
    name:str
    coefficients:tuple
    upper:F

@dataclass(frozen=True)
class Problem:
    weights:tuple
    costs:tuple
    constraints:tuple=()
    def admitted(self):
        if not 1<=len(self.weights)<=2:raise ValueError('One or two contexts')
        w=tuple(map(rational,self.weights))
        if any(x<=0 for x in w) or sum(w)!=1:raise ValueError('Positive normalized context law')
        c=tuple(tuple(map(rational,row)) for row in self.costs)
        if len(c)!=len(w) or not c or not 1<=len(c[0])<=5:raise ValueError('One to five actions')
        if any(len(row)!=len(c[0]) or any(x<=0 for x in row) for row in c):raise ValueError('Positive rectangular costs')
        n=len(w)*len(c[0]);seen=set();gs=[]
        if len(self.constraints)>4:raise ValueError('Four global inequality limit')
        for g in self.constraints:
            if type(g) is not Constraint or type(g.name) is not str or not g.name or g.name in seen:raise ValueError('Unique named constraints')
            seen.add(g.name);a=tuple(map(rational,g.coefficients));b=rational(g.upper)
            if len(a)!=n or any(x<0 for x in a) or b<0:raise ValueError('Nonnegative coefficients and thresholds')
            gs.append(Constraint(g.name,a,b))
        return Problem(w,c,tuple(gs))

def dot(a,b):return sum((x*y for x,y in zip(a,b)),F())

def linear_solve(matrix,rhs):
    n=len(rhs)
    if len(matrix)!=n or any(len(row)!=n for row in matrix):raise ValueError('Square system')
    a=[[F(x) for x in row]+[F(y)] for row,y in zip(matrix,rhs)]
    for j in range(n):
        k=next((k for k in range(j,n) if a[k][j]),None)
        if k is None:return None
        a[j],a[k]=a[k],a[j];pivot=a[j][j];a[j]=[x/pivot for x in a[j]]
        for k in range(n):
            if k!=j and a[k][j]:
                pivot=a[k][j];a[k]=[x-pivot*y for x,y in zip(a[k],a[j])]
    return tuple(row[-1] for row in a)

def solve(problem):
    p=problem.admitted();r=len(p.weights);k=len(p.costs[0]);n=r*k
    c=tuple(x for row in p.costs for x in row)
    eq=tuple(tuple(F(int(j//k==i)) for j in range(n)) for i in range(r))
    gs=list(p.constraints)+[Constraint('nonnegative_'+str(j),tuple(F(-int(i==j)) for i in range(n)),F()) for j in range(n)]
    count=comb(len(gs),n-r)
    if count>3003:raise ValueError('Complete basis-enumeration bound')
    best=best_x=dual=None;visited=nonsingular=feasible=0
    for active in combinations(range(len(gs)),n-r):
        visited+=1;matrix=eq+tuple(gs[i].coefficients for i in active);rhs=p.weights+tuple(gs[i].upper for i in active)
        x=linear_solve(matrix,rhs)
        if x is None:continue
        nonsingular+=1
        if any(dot(g.coefficients,x)>g.upper for g in gs):continue
        feasible+=1;v=dot(c,x)
        if best is None or (v,x)<(best,best_x):best,best_x=v,x
        m=linear_solve(tuple(zip(*matrix)),tuple(-v for v in c))
        if any(v<0 for v in m[r:]):continue
        lower=-dot(m,rhs)
        if lower!=v:raise ArithmeticError('Exact primal/dual equality')
        d={'x':x,'value':v,'active':active,'equality_multipliers':m[:r],'active_inequality_multipliers':m[r:],'lower_bound':lower}
        if dual is None or (v,x)<(dual['value'],dual['x']):dual=d
    stats={'bases':visited,'declared_bases':count,'nonsingular':nonsingular,'feasible_bases':feasible}
    if visited!=count:raise ArithmeticError('Complete enumeration')
    if best is None:return {'status':'INFEASIBLE','stats':stats,'scope':'Bounded supplied rational LP; all vertices exhausted'}
    if dual is None or dual['value']!=best:raise ArithmeticError('Missing exact global dual lower bound')
    x=dual['x'];pi=tuple(tuple(x[i*k+a]/p.weights[i] for a in range(k)) for i in range(r))
    if any(sum(row)!=1 or any(v<0 for v in row) for row in pi):raise ArithmeticError('Exact policy normalization')
    return {'status':'OPTIMAL','x':x,'policy':pi,'value':best,'dual':dual,'stats':stats,'scope':'Global optimum of supplied fixed-coefficient policy LP'}

def robust_bounds(weights,cost_lower,cost_upper,constraint_intervals):
    """Intervals: name, coefficient lower/upper, threshold lower/upper."""
    lo=Problem(weights,cost_lower).admitted();hi=Problem(weights,cost_upper).admitted()
    if len(lo.costs)!=len(hi.costs) or len(lo.costs[0])!=len(hi.costs[0]):raise ValueError('Same interval shape')
    if any(a>b for ar,br in zip(lo.costs,hi.costs) for a,b in zip(ar,br)):raise ValueError('Ordered cost intervals')
    relaxed=[];conservative=[]
    for name,al,au,bl,bu in constraint_intervals:
        al=tuple(map(rational,al));au=tuple(map(rational,au));bl=rational(bl);bu=rational(bu)
        if len(al)!=len(au) or any(a>b for a,b in zip(al,au)) or bl>bu:raise ValueError('Ordered constraint intervals')
        relaxed.append(Constraint(name,al,bu));conservative.append(Constraint(name,au,bl))
    lower=solve(Problem(lo.weights,lo.costs,tuple(relaxed)))
    if lower['status']=='INFEASIBLE':return {'status':'REAL_PROBLEM_INFEASIBLE_WITHIN_INPUT_INTERVALS','relaxed':lower}
    upper=solve(Problem(hi.weights,hi.costs,tuple(conservative)))
    if upper['status']=='INFEASIBLE':return {'status':'CONSERVATIVE_INFEASIBLE_REAL_FEASIBILITY_UNRESOLVED','relaxed':lower,'conservative':upper}
    L,U=lower['value'],upper['value']
    if not 0<L<=U:raise ArithmeticError('Positive ordered cost bracket')
    return {'status':'BOUNDED_FEASIBLE','cost_lower':L,'cost_upper':U,'gap_exponential_ratio':U/L,'feasible_policy':upper['policy'],
            'relaxed':lower,'conservative':upper,'utility_gap_bound':'log(gap_exponential_ratio)/eta; eta>0',
            'model_calls':0,'target_reads':0,'coefficient_evaluation_calls':0}
