"""Closed arithmetic for explicit assignments in a bounded real square-root extension."""
from fractions import Fraction as F
from math import isqrt,factorial
from quantity_symbolic.exact import need,checked,Outside
from .kernel import root3
from .syntax import tokens,atom,name,stack,pratt,INFIX
import re

def exactroot(v):
    need(v>=0,"negative_root")
    z=F(isqrt(v.numerator),isqrt(v.denominator))
    return z if z*z==v else None

def reduce_terms(terms):
    # No factorisation. Two rational radicands represent the same class iff
    # their positive ratio is a rational square.
    out={}
    for k,w in terms:
        if not k or not w:continue
        need(k>0,"negative_root")
        root=exactroot(k)
        if root is not None:w*=root;k=F(1)
        for existing in out:
            r=exactroot(k/existing)
            if r is not None:w*=r;k=existing;break
        out[k]=checked(out.get(k,0)+w)
        if not out[k]:del out[k]
        need(len(out)<=8,"surd_width")
    return out

def number(v):return {F(1):checked(v)} if v else {}
def rational(x):
    need(not set(x)-{1},"irrational")
    return x.get(F(1),F(0))
def scale(x,t):return {k:checked(v*t) for k,v in x.items() if t}
def add(a,b):return reduce_terms(list(a.items())+list(b.items()))
def mul(a,b):return reduce_terms((checked(k*m),checked(u*v)) for k,u in a.items() for m,v in b.items())

def inverse(a):
    need(a,"pole")
    if len(a)==1:
        (k,u),=a.items()
        return {k:checked(1/(u*k))}
    need(len(a)==2,"conjugate_limit")
    (k,u),(l,v)=a.items()
    d=checked(u*u*k-v*v*l)
    need(d,"pole")
    return {k:checked(u/d),l:checked(-v/d)}

def sign(a):
    if not a:return 0
    for precision in (8,32,128,512):
        base=1<<precision
        lo=hi=F(0)
        for k,v in a.items():
            r=isqrt(k.numerator*base*base//k.denominator)
            x,y=v*r,v*(r+1)
            lo+=min(x,y);hi+=max(x,y)
        if lo>0:return 1
        if hi<0:return -1
    raise Outside("uncertain_sign")

def operate(op,a,b,page):
    if page is None:
        if op=="+":return add(a,b)
        if op=="-":return add(a,scale(b,-1))
        if op=="*":return mul(a,b)
        if op=="/":return mul(a,inverse(b))
        if op=="pos":return a
        if op=="neg":return scale(a,-1)
        if op=="%":return scale(a,F(1,100))
        mode={"^":2,"!":3,"abs":4,"sqrt":5,"cube_root":5}[op]
        lim={"^":96,"!":80,"sqrt":2,"cube_root":3}.get(op,0)
    else:
        q=page.ops[op];mode=q.mode;lim=q.limit
        if q.guard&1:need(b,"pole")
        if q.guard&8:need(sign(a)>=0,"negative_root")
        if mode==1:
            def mixed(c):
                out=number(c[0])
                if c[1]:out=add(out,scale(a,c[1]))
                if c[2]:out=add(out,scale(b,c[2]))
                if c[3]:out=add(out,scale(mul(a,b),c[3]))
                return out
            return mul(mixed(q.top),inverse(mixed(q.bottom)))
    if mode==2:
        k=rational(b)
        need(k.denominator==1 and abs(k)<=min(lim,24),"power")
        need(a or k>0,"power_zero")
        if k<0:a=inverse(a)
        out=number(1)
        for _ in range(int(abs(k))):out=mul(out,a)
        return out
    if mode==3:
        k=rational(a)
        need(k.denominator==1 and 0<=k<=min(lim,80),"factorial")
        return number(factorial(int(k)))
    if mode==4:return scale(a,sign(a))
    if mode==5 and lim==2:return reduce_terms([(rational(a),F(1))])
    if mode==5 and lim==3:return number(root3(rational(a)))
    raise Outside("disabled")

def assignments(frame,page,cfg):
    env={}
    log=[]
    def calc(s):
        lex=tokens(s,cfg)
        code=stack(lex) if page is None else pratt(lex,page)
        need(len(code)<=cfg[9],"nodes")
        vals=[]
        for t in code:
            if atom(t):
                if name(t):
                    need(t in env,"unbound_variable")
                    vals.append(env[t])
                else:vals.append(number(F(t)))
                continue
            binary=t in INFIX if page is None else page.ops[t].form==1
            need(len(vals)>int(binary),"arity")
            b=vals.pop() if binary else {}
            a=vals.pop()
            vals.append(operate(t,a,b,page))
        need(len(vals)==1)
        z=vals[0]
        log.append(dict(program=list(code),radicals=[[str(k),str(v)] for k,v in sorted(z.items())]))
        return z
    query=frame.left
    if frame.tag=="system":
        need(frame.right and frame.kind=="real","assignment_scope")
        items=re.split(r",?(?:并且|且满足|且|同时),?|,",frame.left)
        need(1<=len(items)<=cfg[4],"assignments")
        for term in items:
            need(term.count("=")==1)
            v,expr=term.split("=")
            need(name(v) and v not in env,"assignment")
            env[v]=calc(expr)
        query=frame.right
    value=rational(calc(query))
    need(abs(value)<=10**12 and value.denominator<=10**6,"output_limit")
    return dict(frame=frame.tag,domain=frame.kind,terms=log,detail={"extension":"real_radicals"},value=str(value))
