"""Independent rational robust certificate for explicit finite-dimensional joint features.
No neural network, sampling, input fitting or dependency outside Python's standard library.
All reported upper/lower endpoints are Fractions. Floating point proposes a dual tilt only.
"""
from fractions import Fraction as F
from functools import lru_cache
from math import exp, isqrt

if not __debug__:
    raise RuntimeError("Run without Python optimization: exact input assertions are required.")

ONE = F(1)
S = 1 << 112


def low(x):
    return F((x * S).__floor__(), S)


def high(x):
    return F((x * S).__ceil__(), S)


def zseries(t):
    # ln((1+t)/(1-t)) = 2 sum t^(2n+1)/(2n+1); 0<=t<=1/3.
    assert 0 <= t <= F(1, 3)
    a, b = low(t), high(t)
    t2lo, t2hi = low(t * t), high(t * t)
    u = v = F(0)
    for i in range(48):
        u += low(a / (2*i+1))
        v += high(b / (2*i+1))
        a, b = low(a*t2lo), high(b*t2hi)
    return low(2*u), high(2*(v+b/(97*(1-t*t))))


@lru_cache(None)
def logbox(x):
    assert x > 0
    if x == 1:
        return F(0), F(0)
    if x < 1:
        a,b = logbox(1/x)
        return -b,-a
    n = x.numerator.bit_length() - x.denominator.bit_length()
    if (1 << n) > x:
        n -= 1
    y = x / (1 << n)
    a,b = zseries((y-1)/(y+1))
    c,d = zseries(F(1,3))
    return low(a+n*c),high(b+n*d)


def norm_up(v):
    t = dot(v,v)
    k = isqrt((t.numerator*S*S)//t.denominator)
    return F(k if k*k*t.denominator == t.numerator*S*S else k+1,S)


def dot(a,b):
    assert len(a) == len(b)
    return sum(x*y for x,y in zip(a,b))


def minus(a,b):
    assert len(a)==len(b)
    return tuple(x-y for x,y in zip(a,b))


def mix(ps,vs):
    assert len(ps)==len(vs) and len({len(v) for v in vs})==1
    return tuple(sum(p*v[i] for p,v in zip(ps,vs)) for i in range(len(vs[0])))


def dist2(a,b):
    v=minus(a,b)
    return dot(v,v)


@lru_cache(None)
def klbounds(pi,ref):
    out=[F(0),F(0)]
    for a,b in zip(pi,ref):
        if a:
            l,u=logbox(a/b)
            out[0]+=a*l
            out[1]+=a*u
    return max(F(0),out[0]),max(F(0),out[1])


def softlower(Q,r,tau):
    # Any strictly positive dyadic y is admissible by KL(a||y)>=0;
    # using floating exp affects tightness, never coverage or validity.
    # Reference weights may underflow to zero in float. If every proposed weight
    # vanishes, a uniform positive tilt is still mathematically admissible.
    if tau==0 or len(Q)==1:
        return min(Q)
    baseline=min(Q)
    v=[float(b)*exp(max(-60.,-min(60.,float(min(F(60),(q-baseline)/tau))))) for q,b in zip(Q,r)]
    scale=1 << max(36,(len(r)-1).bit_length())
    if not any(v):
        v=[1.0]*len(r)
    counts=[1+int((scale-len(r))*u/sum(v)) for u in v]
    counts[counts.index(max(counts))]+=scale-sum(counts)
    y=[F(c,scale) for c in counts]
    assert all(z>0 for z in y) and sum(y)==1
    return min(q+tau*logbox(z/b)[0] for q,z,b in zip(Q,y,r))


def certify(nodes,root,pi,ref,q,f,B,eq,lam,tau,init):
    """Each node maps to actions; ('stop',cost,mean,radius) or
    ('go',cost,left,right,phat,lo,hi). Strict finite tree, full support ref,
    all pi rows are actual 48-bit tables, any fixed rational common f.
    The model contract ensures all true terminal means have norm <=B.
    """
    assert B>=0 and eq>=0 and lam>=0 and tau>=0 and init>=0
    assert len(q)==len(f)>0 and set(nodes)==set(pi)==set(ref)
    def exact(x):
        return type(x) is F or type(x) is int
    assert all(exact(x) for x in (*q,*f,B,eq,lam,tau,init))
    for h,acts in nodes.items():
        assert all(type(z) is F for z in (*pi[h],*ref[h]))
        for action in acts:
            assert exact(action[1])
            if action[0]=="stop":
                assert all(exact(z) for z in (*action[2],action[3]))
            elif action[0]=="go":
                assert all(exact(z) for z in action[4:])
    used=set(); terminals=[]; rows={}; fn=norm_up(f)
    def run(h):
        assert h not in used
        used.add(h)
        acts=nodes[h]; pp=pi[h]; rr=ref[h]
        assert len(acts)==len(pp)==len(rr)>0 and all(x>=0 and (x*(1<<48)).denominator==1 for x in pp)
        assert sum(pp)==sum(rr)==1 and all(x>0 for x in rr)
        A=[]; D=[]; C=[]; K=[]; L=[]
        for action in acts:
            kind,c,*data=action
            assert c>=0
            if kind=="stop":
                m,e=data
                assert len(m)==len(q) and dot(m,m)<=B*B and e>=0
                terminals.append((m,e))
                A.append(m);D.append(min(2*B,e));C.append(c);K.append(F(0))
                L.append(lam*c+2*dot(f,m)-2*fn*min(e,2*B))
            else:
                assert kind=="go"
                left,right,phat,l,u=data
                assert 0<=l<=phat<=u<=1
                g0,d0,c0,k0,t0=run(left)
                g1,d1,c1,k1,t1=run(right)
                span=norm_up(minus(g1,g0))
                A.append(mix((1-phat,phat),(g0,g1)))
                D.append(max((1-p)*d0+p*d1+abs(p-phat)*span for p in (l,u)))
                C.append(c+max((1-p)*c0+p*c1 for p in (l,u)))
                K.append(max((1-p)*k0+p*k1 for p in (l,u)))
                L.append(lam*c+min((1-p)*t0+p*t1 for p in (l,u)))
        g=mix(pp,A);d=min(2*B,dot(pp,D));cost=dot(pp,C)
        entropy=klbounds(tuple(pp),tuple(rr))[1]+dot(pp,K)
        dual=softlower(L,rr,tau)
        rows[h]=(g,d,cost,entropy,dual)
        return rows[h]
    g,d,c,k,v=run(root)
    assert used==set(nodes)
    risk=dist2(g,q)+2*d*norm_up(minus(g,q))+d*d
    U=risk+lam*(c+init)+tau*k
    L=lam*init+v-2*dot(f,q)-dot(f,f)
    R=min(2*B,d+max(norm_up(minus(g,m))+e for m,e in terminals))
    assert U>=L
    return dict(U=U,L=L,gap=U-L,target_gap=U-L+2*eq*R,mean=g,d=d,cost=c+init,
                entropy=k,radius=R,rows=rows)
