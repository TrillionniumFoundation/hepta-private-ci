"""Bounded rational-expression evaluator. No source execution. No external packages."""
from fractions import Fraction as F
import re
import math

class Outside(ValueError):pass

def need(ok,why="operation"):
    if not ok:raise Outside(why)


def checked(x):
    x=F(x)
    need(max(x.numerator.bit_length(),x.denominator.bit_length())<=768,"coefficient_limit")
    return x


def poly(d):
    z={k:checked(v) for k,v in d.items() if v}
    need(len(z)<=360,"support_limit")
    need(all(-96<=i<=96 and i.denominator<=2 for key in z for i in key),"degree_limit")
    return z


def mono(x=0,y=0,a=0,w=1):
    return poly({(F(x),F(y),F(a)):w})


def const(x):return mono(w=x)
O=const(1)
X=mono(x=1)
Y=mono(y=1)
A=mono(a=1)
B=(0,0,0)

def plus(p,q,s=1):
    d=dict(p)
    for key,t in q.items():d[key]=d.get(key,0)+s*t
    return poly(d)


def minus(p):return {k:-v for k,v in p.items()}


def mul(p,q):
    if not p or not q:return {}
    need(len(p)*len(q)<=18000,"product_limit")
    z={}
    for (i,j,k),u in p.items():
        for (a,b,c),v in q.items():
            key=(i+a,j+b,k+c)
            z[key]=z.get(key,0)+u*v
    return poly(z)


def num(p):
    need(not set(p)-{B},"not_a_scalar")
    return p.get(B,F(0))


def power(p,n):
    need(-48<=n<=48,"power_limit")
    need(p or n>0,"zero_power")
    if n==0:return O
    if len(p)==1:
        (key,v),=p.items()
        need(abs(n)*max(v.denominator.bit_length(),v.numerator.bit_length())<=1024,"power_size")
        return poly({tuple(i*n for i in key):v**n})
    need(n>0,"non_monomial_divisor")
    z=O
    while n:
        if n%2:z=mul(z,p)
        n//=2
        if n:p=mul(p,p)
    return z


def square_root(v):
    need(v>=0,"not_positive")
    root=F(math.isqrt(v.numerator),math.isqrt(v.denominator))
    need(root**2==v,"not_rational")
    return root


def radical(p):
    if not p:return {}
    need(len(p)==1,"compound_root")
    (key,v),=p.items()
    need(key==B or key==(1,0,0),"formal_root")
    return poly({tuple(i/2 for i in key):square_root(v)})


LEX=re.compile(r"\\(?:frac|sqrt)|[0-9]+(?:\.[0-9]+)?|[a-zA-Z](?:_[0-9]+)?|[+*/^{}()\-]")

class Reader:
    def __init__(self,expr,names,raise_to=power):
        self.raise_to=raise_to
        self.tok=LEX.findall(expr)
        need(0<len(self.tok)<=140 and "".join(self.tok)==expr,"token")
        self.i=0
        self.names=names
        self.divisors=[]
    def at(self):
        return self.tok[self.i] if self.i<len(self.tok) else ""
    def read(self):
        t=self.at()
        need(t,"missing_operand")
        self.i+=1
        return t
    def group(self):
        opening=self.read()
        need(opening in ("{","("),"opening")
        p=self.expr()
        need(self.read()==("}" if opening=="{" else ")"),"closing")
        return p
    def atom(self):
        t=self.at()
        if t in ("{","("):p=self.group()
        elif t==r"\frac":
            self.read()
            p=self.group()
            d=self.group()
            self.divisors.append(d)
            p=mul(p,power(d,-1))
        elif t==r"\sqrt":
            self.read()
            p=radical(self.group())
        else:
            self.read()
            if t[0].isdigit():
                need(len(t)<=18,"literal_limit")
                p=const(F(t))
            else:
                need(t in self.names,"unbound_variable")
                p=self.names[t]
        if self.at()=="^":
            self.read()
            g=self.at() in ("{","(")
            op=self.read() if g else ""
            s=-1 if self.at()=="-" and self.read() else 1
            t=self.read()
            need(t.isdigit() and len(t)<=2,"exponent")
            if g:need(self.read()==("}" if op=="{" else ")"),"exponent_end")
            n=s*int(t)
            if n<=0:self.divisors.append(p)
            p=self.raise_to(p,n)
        return p
    def signed(self):
        if self.at() in ("+","-"):
            op=self.read()
            p=self.atom()
            return p if op=="+" else minus(p)
        return self.atom()
    def product(self):
        p=self.signed()
        while self.at() not in ("","+","-",")","}"):
            op=self.at()
            if op in ("*","/"):
                self.read()
                q=self.signed()
                if op=="/":
                    # Do not assign a precedence to ambiguous forms like a/bc.
                    need(self.at() in ("","+","-",")","}","/","*"),"ambiguous_slash")
                    self.divisors.append(q)
                    q=power(q,-1)
            else:
                need(not op[0].isdigit(),"implicit_number")
                q=self.atom()
            p=mul(p,q)
        return p
    def expr(self):
        p=self.product()
        while self.at() in ("+","-"):
            sign=self.read()
            p=plus(p,self.product(),1 if sign=="+" else -1)
        return p
    def parse(self):
        p=self.expr()
        need(not self.at(),"leftover")
        return p


def parse(s,names=None,guards=None,raise_to=power):
    t=Reader(s,{"x":X,"y":Y,"a":A} if names is None else names,raise_to)
    p=t.parse()
    if guards is not None:guards.extend(t.divisors)
    return p


# Univariate polynomials over Q, ascending degree. Empty tuple is the zero polynomial.
def trim(p):
    l=list(map(checked,p))
    while l and not l[-1]:l.pop()
    need(len(l)<=105,"elimination_limit")
    return tuple(l)

def add(p,q,s=1):
    z=list(p)+[0]*max(0,len(q)-len(p))
    for i,x in enumerate(q):z[i]+=s*x
    return trim(z)
def prod(p,q):
    if not p or not q:return ()
    z=[0]*(len(p)+len(q)-1)
    for i,a in enumerate(p):
        for j,b in enumerate(q):z[i+j]+=a*b
    return trim(z)
def pow1(p,n):
    t=(1,)
    need(0<=n<=96)
    for _ in range(n):t=prod(t,p)
    return t
def divmod1(p,q):
    need(q,"zero_divisor")
    z=[0]*max(0,len(p)-len(q)+1)
    while len(p)>=len(q):
        n=len(p)-len(q)
        c=F(p[-1])/q[-1]
        z[n]=c
        p=add(p,(0,)*n+q,-c)
    return trim(z),p
def unit(p):
    return trim(F(t)/p[-1] for t in p)
def gcd(p,q):
    while q:
        p,q=q,divmod1(p,q)[1]
    return unit(p)
def remove(p,q):
    g=gcd(p,q)
    if not g:return ()
    d,r=divmod1(p,g)
    need(not r)
    return d
def deriv(p):return trim(i*p[i] for i in range(1,len(p)))
def changes(values):
    t=[u>0 for u in values if u]
    return sum(a!=b for a,b in zip(t,t[1:]))
def real_count(p):
    if len(p)<2:return 0
    seq=[p,deriv(p)]
    while seq[-1]:
        _,r=divmod1(*seq[-2:])
        if not r:break
        seq.append(tuple(-v for v in r))
    return changes(v[-1]*(-1)**(len(v)-1) for v in seq)-changes(v[-1] for v in seq)


def divisors(k):
    need(1<=k<=10**8,"factoring_limit")
    for i in range(1,math.isqrt(k)+1):
        if k%i==0:
            yield i
            if i*i!=k:yield k//i


def evaluate(p,x):
    z=F(0)
    for t in reversed(p):z=checked(z*x+t)
    return z


def rational_witness(g):
    if not g[0]:return F(0)
    den=math.lcm(*(v.denominator for v in g))
    a,b=abs(int(g[0]*den)),abs(int(g[-1]*den))
    # Candidates come from the equation, never from answer choices.
    steps=0
    for i in divisors(a):
        for j in divisors(b):
            if math.gcd(i,j)!=1:continue
            steps+=1
            need(steps<=2048,"witness_limit")
            for v in [F(i,j),F(-i,j)]:
                if evaluate(g,v)==0:return v
    raise Outside("no_simple_witness")


def unique_ratio(equations,forbidden,n,d):
    """Certify one constant rational target on every admissible real solution."""
    g=()
    for eq in equations:
        g=gcd(g,eq)
        need(len(g)!=1,"inconsistent")
    if g:g=remove(g,deriv(g))
    for f in forbidden:
        need(f,"guard_always_zero")
        if g:
            g=remove(g,f)
            need(len(g)>1,"no_admissible_solution")
    if g:
        need(real_count(g)>0,"no_real_solution")
        need(real_count(gcd(g,d))==0,"undefined_target")
        n=divmod1(n,g)[1]
        d=divmod1(d,g)[1]
    else:
        need(d,"undefined_target")
        remaining=remove(d,deriv(d))
        for f in forbidden:remaining=remove(remaining,f)
        need(real_count(remaining)==0,"unknown_divisor")
    need(d,"undefined_target")
    c=F(n[-1])/d[-1] if n else F(0)
    if add(n,d,-c):
        need(g,"not_identified")
        root=rational_witness(g)
        c=evaluate(n,root)/evaluate(d,root)
        # The remaining complex factors may withhold a modular identity.
        # Check exact vanishing on all real solutions by a second Sturm count.
        need(real_count(gcd(g,add(n,d,-c)))==real_count(g),"not_identified")
    return checked(c)


def univar(p,index=2):
    z=()
    for key,w in p.items():
        i=key[index]
        need(all(v==0 for j,v in enumerate(key) if j!=index) and i.denominator==1 and i>=0,
             "not_univariate")
        z=add(z,(0,)*int(i)+(w,))
    return z


def axis(p,i):
    return univar({k:v for k,v in p.items() if k[0]==i},1) if i==0 else univar(
        {(0,b,c):v for (a,b,c),v in p.items() if a==i},1)


def lift(p,u,v,k):
    z=()
    for (a,b,c),w in p.items():
        need(c==0 and min(a,b)>=0 and max(a.denominator,b.denominator)==1,"illegal_relation")
        z=add(z,(0,)*int(b)+prod(pow1(u,int(a)),pow1(v,k-int(a))),w)
    return z


def degree(p):return max((int(k[0]) for k in p),default=0)


def project(equations,nonzero,n,d,geometric=False):
    """Eliminate first term x. Any solution forces x=u(y)/v(y) with v nonzero."""
    equations=[p for p in equations if p]
    need(equations,"no_constraints")
    guard=list(nonzero)
    if geometric:guard.extend((X,Y))
    pair=None
    for eq in equations:
        if degree(eq)!=1:continue
        v=axis(eq,1)
        u=axis(minus(eq),0)
        # A nonzero constant rhs, or constant leading coefficient, rules out v=0.
        if len(v)==1 or len(u)==1:
            pair=u,v
            break
    if pair is None:
        # A scale-free problem permits x=1. A free arithmetic x may also be absent.
        def pure(p):
            return len({i for i,j,k in p})<=1
        independent=all(not degree(p) for p in equations+guard+[n,d])
        invariant=(geometric and all(pure(p) for p in equations+guard+[n,d])
                   and (not n or degree(n)==degree(d)))
        need(independent or invariant,"pivot")
        pair=(F(1),),(F(1),)
    u,v=pair
    k=max(degree(n),degree(d))
    return unique_ratio([lift(p,u,v,degree(p)) for p in equations],
                        [v]+[lift(p,u,v,degree(p)) for p in guard],
                        lift(n,u,v,k),lift(d,u,v,k))
