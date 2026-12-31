"""Exact elimination, with separate guards for facts and expressions being queried."""
from fractions import Fraction as F
from quantity_symbolic.exact import (need,B,O,X,Y,A,const,num,plus,minus,mul,power,
    checked,univar,unique_ratio,evaluate,gcd,remove,deriv,real_count,square_root,Outside)
from .kernel import degree
BASES=(X,Y,A)
KEYS=((1,0,0),(0,1,0),(0,0,1))

def sub(p,i,v,limit):
    if not any(k[i] for k in p):return p
    result={}
    for k,w in p.items():
        other=tuple(x if j!=i else 0 for j,x in enumerate(k))
        need(k[i].denominator==1 and k[i]>=0,"substitution")
        term=power(v,int(k[i])) if k[i] else O
        result=plus(result,mul({other:w},term))
        need(degree(result)<=limit,"degree")
    return result

def ident(t):
    return ";".join(",".join(map(str,k))+"="+str(v) for k,v in sorted(t.items()))

def admissible(kind,x):
    return {"real":True,"rational":True,"integer":x.denominator==1,
            "positive_integer":x>0 and x.denominator==1,"positive":x>0,
            "nonzero":bool(x),"negative":x<0}[kind]

def solve(equations,forbidden,goal,variables,kind,cfg):
    eq=list(equations)
    guards=list(forbidden)
    # Query-only holes cannot be used to remove inconvenient feasible roots.
    numerator,denominator=goal.n,goal.d
    for hook in goal.poles:
        numerator=mul(numerator,hook)
        denominator=mul(denominator,hook)
        need(max(degree(numerator),degree(denominator))<=2*cfg[6],"target_degree")
    names=list(variables)
    pivots=[]
    for _ in range(cfg[7]):
        candidates=[]
        for j,p in enumerate(eq):
            for i in range(len(names)):
                if KEYS[i] in p and all(not k[i] or k==KEYS[i] for k in p):
                    candidates.append((degree(p),len(p),j,i))
        if not candidates:break
        _,_,j,i=min(candidates)
        p=eq.pop(j)
        rest=plus(p,BASES[i],-p[KEYS[i]])
        v=mul(rest,const(-1/p[KEYS[i]]))
        pivots.append([i,ident(v)])
        def repl(f):return sub(f,i,v,cfg[6])
        eq=list(map(repl,eq))
        guards=list(map(repl,guards))
        numerator,denominator=repl(numerator),repl(denominator)
        names=list(map(repl,names))
    eq=[p for p in eq if p]
    need(all(set(p)-{B} for p in eq),"inconsistent")
    need(all(guards),"hole")
    need(denominator,"unassigned_target")
    support=[*eq,*guards,numerator,denominator]
    if kind!="real":support+=names
    free=sorted({i for p in support for key in p for i,n in enumerate(key) if n})
    info=dict(pivots=pivots,free=free,guards=len(guards),target_poles=len(goal.poles))
    if not free:
        need(not eq and all(admissible(kind,num(v)) for v in names if kind!="real"),"domain")
        return checked(num(numerator)/num(denominator)),info
    need(len(free)==1,"multiple_free_coordinates")
    def project(p):return univar(p,free[0])
    eq=list(map(project,eq));guards=list(map(project,guards))
    n,d=project(numerator),project(denominator)
    if kind=="real":
        # Q[x]: gcd of all polynomial equalities, remove forbidden roots, check
        # definedness for every feasible real solution and constant target.
        return unique_ratio(eq,guards,n,d),info
    g=()
    for p in eq:g=gcd(g,p)
    need(g,"non_real_unbounded")
    g=remove(g,deriv(g))
    for u in guards:g=remove(g,u)
    if len(g)==2:candidates=[-g[0]/g[1]]
    elif len(g)==3:
        c,b,a=g
        r=square_root(b*b-4*a*c)
        candidates=[(-b-r)/(2*a),(-b+r)/(2*a)]
    else:raise Outside("restricted_roots")
    answers=set()
    for t in candidates:
        if not all(admissible(kind,evaluate(project(v),t)) for v in names):continue
        need(evaluate(d,t),"partial_target")
        answers.add(checked(evaluate(n,t)/evaluate(d,t)))
    need(len(answers)==1,"not_unique")
    return answers.pop(),info
