"""Bounded sparse rational functions in at most three variables. Preserve all poles."""
from fractions import Fraction as F
from dataclasses import dataclass
from math import factorial
from quantity_symbolic.exact import (B,O,need,num,const,plus,mul,minus,power,checked,
                                      Outside,mono,square_root)
from .syntax import atom,name,UNARY,AFTER,INFIX

@dataclass
class Term:
    n:dict
    d:dict
    poles:tuple

def scalar(t):
    return num(t.n)/num(t.d)

def element(z):return Term(const(z),O,())

def degree(p):return max((sum(k) for k in p),default=0)

def make(n,d,poles,cfg):
    need(d,"zero_divisor")
    if not set(d)-{B}:
        n=mul(n,const(1/num(d)))
        d=O
    need(max(degree(n),degree(d))<=cfg[6],"degree")
    need(len(poles)<=cfg[9],"pole_budget")
    return Term(n,d,poles)

def restrict(x):
    need(x,"zero_divisor")
    return (x,) if set(x)-{B} else ()

def root3(a):
    def cube(u):
        sign=1 if u>=0 else -1
        u=abs(u)
        lo,hi=0,1<<((u.bit_length()+2)//3)
        while lo+1<hi:
            m=(lo+hi)//2
            if m**3<=u:lo=m
            else:hi=m
        need(lo**3==u,"irrational")
        return sign*lo
    return F(cube(a.numerator),cube(a.denominator))

def raised(a,n,poles,cfg):
    need(n.denominator==1 and abs(n)<=96,"power")
    k=int(abs(n))
    n0,d0=(a.d,a.n) if n<0 else (a.n,a.d)
    if n<=0:poles+=restrict(a.n)
    if not ((set(n0)|set(d0))-{B}):
        return make(const(checked((num(n0)/num(d0))**k)),O,poles,cfg)
    need(k*max(degree(n0),degree(d0))<=cfg[6],"degree")
    return make(power(n0,k),power(d0,k),poles,cfg)

def weighted(rule,a,b,cfg):
    poles=a.poles+b.poles
    if rule.guard&1:need(b.n,"zero_divisor")
    if rule.guard&2:
        n=scalar(b)
        need(n.denominator==1 and abs(n)<=rule.limit,"power")
    if rule.guard&4:
        w=scalar(a)
        need(w.denominator==1 and 0<=w<=rule.limit,"factorial")
    if rule.guard&8:need(scalar(a)>=0,"negative_root")
    if rule.mode==1:
        def combine(coeff):
            out={}
            for weight,(u,v) in zip(coeff,((a.d,b.d),(a.n,b.d),(a.d,b.n),(a.n,b.n))):
                if weight:out=plus(out,mul(u,v),weight)
            return out
        n=combine(rule.top)
        d=combine(rule.bottom)
        if rule.guard&1:poles+=restrict(b.n)
        return make(n,d,poles,cfg)
    if rule.mode==2:return raised(a,scalar(b),poles,cfg)
    x=scalar(a)
    if rule.mode==3:
        need(x.denominator==1 and 0<=x<=80,"factorial")
        y=F(factorial(int(x)))
    elif rule.mode==4:y=abs(x)
    elif rule.mode==5:
        need(rule.limit in (2,3),"radical")
        y=square_root(x) if rule.limit==2 else root3(x)
    else:raise Outside("disabled")
    return make(const(y),O,poles,cfg)

def formula(symbol,a,b,cfg):
    guards=a.poles+b.poles
    if symbol in ("+","-"):
        return make(plus(mul(a.n,b.d),mul(b.n,a.d),1 if symbol=="+" else -1),mul(a.d,b.d),guards,cfg)
    if symbol=="*":return make(mul(a.n,b.n),mul(a.d,b.d),guards,cfg)
    if symbol=="/":return make(mul(a.n,b.d),mul(a.d,b.n),guards+restrict(b.n),cfg)
    if symbol=="^":return raised(a,scalar(b),guards,cfg)
    if symbol in ("neg","pos"):return make(minus(a.n) if symbol=="neg" else a.n,a.d,guards,cfg)
    if symbol=="%":return make(a.n,mul(a.d,const(100)),guards,cfg)
    x=scalar(a)
    if symbol=="!":
        need(x.denominator==1 and 0<=x<=80,"factorial")
        z=F(1)
        for k in range(2,int(x)+1):z*=k
    elif symbol=="abs":z=abs(x)
    elif symbol=="sqrt":z=square_root(x)
    elif symbol=="cube_root":z=root3(x)
    else:raise Outside("operator")
    return make(const(z),O,guards,cfg)

def run(code,variables,page,cfg):
    stack=[]
    for word in code:
        if atom(word):
            stack.append(Term(variables[word],O,()) if name(word) else element(F(word)))
            continue
        if page is None:arity=2 if word in INFIX else 1
        else:arity=2 if page.ops[word].form==1 else 1
        need(len(stack)>=arity,"arity")
        b=stack.pop() if arity==2 else element(0)
        a=stack.pop()
        result=(formula(word,a,b,cfg) if page is None else weighted(page.ops[word],a,b,cfg))
        stack.append(result)
    need(len(stack)==1,"stack")
    return stack[0]
