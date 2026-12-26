"""One append and one winner. Standard library only, all comparisons exact."""
from fractions import Fraction as F
from itertools import combinations, product
from math import comb
from random import Random
import json

if not __debug__:
    raise RuntimeError('run without -O')


class Design:
    def __init__(self, q, padding=0):
        self.q = q
        self.d = d = 13*q+3+padding
        self.p = d+1
        self.m = d.bit_length()
        self.R = 1 << (3*self.m)
        self.h = 8*q*q
        self.M = 512*q**4
        self.n = 2*self.M*self.R
        assert 2*self.p+8 <= self.n <= 16*d**7
        assert self.n >= 32
        gen = iter(range(d))
        self.gates = [next(gen) for _ in range(q)]
        self.ref = next(gen)

        def pairs(n):
            return [(next(gen), next(gen)) for _ in range(n)]
        self.b, self.c = pairs(q), pairs(q)
        self.anchors = {g: pairs(2) for g in (*self.gates, self.ref)}
        self.tuner = pairs(2*q-1)
        assert len(list(gen)) == padding
        self.coords = list(product(range(q), repeat=3))

    def history(self, data):
        assert len(data) == len(self.coords) and all(1 <= v <= self.q for v in data)
        terms = []
        for (a,j,k),v in zip(self.coords,data):
            terms.extend((a,b,c,v) for b,c in product(self.b[j], self.c[k]))
        for g,pairs in self.anchors.items():
            terms.extend((g,i,j,self.h) for i,j in pairs)
        terms.extend((self.ref,i,j,2) for i,j in self.tuner)
        assert len(terms) == len({tuple(sorted(t[:3])) for t in terms})
        assert sum(abs(t[-1]) for t in terms) < self.M
        return terms

    def append(self, target, threshold):
        a,j,k = self.coords[target]
        assert 1 <= threshold < self.q
        x = [1]*self.d
        for pairs,selected in [(self.b,j),(self.c,k)]:
            for t,(i,_) in enumerate(pairs):
                x[i] = 1 if t==selected else -1
        for g in (a,self.ref):
            for i,_ in self.anchors[g]:
                x[i] = -1
        for t,(i,_) in enumerate(self.tuner):
            x[i] = 1 if t < self.q+threshold else -1
        return x

    def score(self, terms, x):
        # Scaled changes in scores relative to the cubic-free history.
        # The baseline score for a common append is identical across gates.
        d,p,n,M = self.d,self.p,self.n,self.M
        w = [[0]*d for _ in range(d)]
        for i,j,k,t in terms:
            w[i][j]+=t*x[k]
            w[i][k]+=t*x[j]
            w[j][i]+=t*x[k]
            w[j][k]+=t*x[i]
            w[k][i]+=t*x[j]
            w[k][j]+=t*x[i]
        N=n+2+p
        H=n+32+p
        E=(n+4)**2+n*n
        L=E*((n+2)*(H-p)+2*n)-8*n*N
        assert 2*L>E*(n+2)*H
        multiplier=(n+32)*4*N*N*H*((n+2)*M)**2
        total=[]
        incident=[]
        for g,u in enumerate(w):
            delta=sum(v*y for v,y in zip(u,x))
            sq=sum(v*v for v in u)
            assert not delta%2 and 0<=H*sq-delta**2<=H*sq
            selector=any(g in pair for pair in (*self.b,*self.c))
            assert sq <= (3*self.q**5 if selector else 265*self.q**4)
            assert sq <= (M if g in (*self.gates,self.ref) else self.q*M)
            incident.append(x[g]*(delta//2))
            total.append(-2*n*M*L*x[g]*delta+n*n*E*(H*sq-delta**2))
        return total,incident,multiplier


def fields(m):
    # Concrete finite-field polynomials for these tests. The XOR check below
    # independently verifies the only design property used in the proof.
    poly={5:0b100101,6:0b1000011,7:0b10000011}[m]
    def multiply(a,b):
        v=0
        while b:
            if b&1:v^=a
            b>>=1
            a<<=1
            if a>>m:a^=poly
        return v
    def column(r):
        r2=multiply(r,r)
        r3=multiply(r2,r)
        r5=multiply(r2,r3)
        return (r5<<(2*m))|(r3<<m)|r
    return column


def check_columns(d):
    make=fields(d.m)
    columns=[make(i+1) for i in range(d.d)]
    sums=set()
    for s in range(4):
        for part in combinations(columns,s):
            code=0
            for t in part:code^=t
            assert code not in sums
            sums.add(code)
    assert len(sums)==sum(comb(d.d,i) for i in range(4))
    return columns,len(sums)


def rational_inverse(g,k):
    n=len(g)
    a=[[F(x+k*(i==j)) for j,x in enumerate(row)]+[F(i==j) for j in range(n)]
       for i,row in enumerate(g)]
    for i in range(n):
        pivot=a[i][i]
        assert pivot>0
        a[i]=[v/pivot for v in a[i]]
        for j in range(n):
            t=a[j][i]
            if i!=j and t:
                a[j]=[x-t*y for x,y in zip(a[j],a[i])]
    assert all(a[i][j]==(i==j) for i,j in product(range(n), repeat=2))
    return [r[n:] for r in a]


def mm(a,b):
    cols=tuple(zip(*b))
    return [[sum(x*y for x,y in zip(row,col) if x and y) for col in cols] for row in a]


def from_rows(d,columns,terms,x):
    """Independently sum the history and solve both original rational systems."""
    weights=[]
    for u in range(d.R):
        z=[1-2*((u&a).bit_count()%2) for a in columns]
        w=d.M+sum(t*z[i]*z[j]*z[k] for i,j,k,t in terms)
        assert w>0
        weights.append(w)
    assert 2*sum(weights)==d.n
    # Walsh transform gives all sign products of the observed weighted rows.
    stride=1
    while stride<len(weights):
        for start in range(0,len(weights),2*stride):
            for i in range(start,start+stride):
                u,v=weights[i],weights[i+stride]
                weights[i],weights[i+stride]=u+v,u-v
        stride*=2
    col=[0]+columns
    x=[1]+x
    indices=range(d.p)
    def moments(g):
        gram=[[2*weights[col[g]^col[i]^col[j]]+x[g]*x[i]*x[j] for j in indices]
              for i in indices]
        target=[[weights[col[g]^col[i]]+x[g]*x[i],weights[col[g]^col[i]]] for i in indices]
        return gram,target
    gram,target=moments(0)
    shared=mm(rational_inverse(gram,2),target)
    inverse=rational_inverse(gram,32)
    result=[]
    for g in range(1,d.p):
        T,U=moments(g)
        J=[[a-b for a,b in zip(uu,tw)] for uu,tw in zip(U,mm(T,shared))]
        V=mm(inverse,J)
        result.append(sum(a*b for u,v in zip(J,V) for a,b in zip(u,v)))
    return result


def audit(q,pad,options,seed):
    d=Design(q,pad)
    col,n_xors=check_columns(d)
    rng=Random(seed)
    count=checks=decoded=direct=0
    observed=set()
    min_scaled_gap=None
    if options is None:
        histories=product(range(1,q+1),repeat=q**3)
    else:
        histories=([rng.randrange(1,q+1) for _ in d.coords] for _ in range(options))
    for h,data in enumerate(histories):
        terms=d.history(data)
        response=[]
        for target,(gate,_,_) in enumerate(d.coords):
            answers={}
            for threshold in range(1,q):
                x=d.append(target,threshold)
                scores,energy,multiplier=d.score(terms,x)
                assert energy[gate]==-2*d.h+4*data[target]
                assert energy[d.ref]==-2*d.h+4*threshold+2
                assert all(e>=-d.h for i,e in enumerate(energy) if i not in (gate,d.ref))
                top,second=sorted(range(d.d),key=scores.__getitem__,reverse=True)[:2]
                assert {top,second}=={gate,d.ref}
                gap=scores[top]-scores[second]
                assert gap*18*d.M*d.n>multiplier
                if min_scaled_gap is None or gap<min_scaled_gap:min_scaled_gap=gap
                assert top==(gate if data[target]<=threshold else d.ref)
                answers[threshold]=int(top==d.ref)
                response.append(top)
                checks+=1
                if q==2 and h in (0,85,255) and target==h%8:
                    exact=from_rows(d,col,terms,x)
                    assert all((v-exact[0])*multiplier==s-scores[0] for v,s in zip(exact,scores))
                    direct+=len(scores)
            if not q&(q-1):
                # Test recovery given each possible high-bit prefix.
                value=data[target]-1
                prefix=0
                for i in range(q.bit_length()-2,-1,-1):
                    t=prefix+(1<<i)
                    assert answers[t]==((value>>i)&1)
                    prefix+=answers[t]<<i
                    decoded+=1
                assert value==prefix
        assert tuple(response) not in observed
        observed.add(tuple(response))
        count+=1
    assert count==(options or q**(q**3))
    return dict(d=d.d,q=q,design_size=d.R,rows=d.n,distinct_xors=n_xors,
                exhaustive=options is None,histories=count,bit_queries=decoded,
                winner_queries=checks,score_checks=checks*d.d,rational_comparisons=direct,
                gap_over_bound_floor=min_scaled_gap*18*d.M*d.n//multiplier)


if __name__=='__main__':
    print(json.dumps([audit(q,pad,k,131) for q,pad,k in
        ((2,0,None),(3,1,6),(4,0,5),(8,3,1))],sort_keys=True,indent=2))
