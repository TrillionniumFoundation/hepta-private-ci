"""Independent directed interval check of four mandatory decisions.

Input to this check is the binary64 parent cache H, Z, S, w and parent scores.
Interval arithmetic is applied to the comparisons, not the archive reconstruction.
"""
from circuit import Path,sys,load,json
from fractions import Fraction as Q
from mpmath import iv
iv.dps=45

def interval(x):
    y=Q(x)
    return iv.mpf(y.numerator)/y.denominator

def distances(a):
    # Gram data, accumulated as integers without rounding.
    terms=[[float(t).as_integer_ratio() for t in row] for row in a]
    den=max(q for row in terms for p,q in row)
    grid=[[p*(den//q) for p,q in row] for row in terms]
    return [[Q(sum((x-y)**2 for x,y in zip(u,v)),den**2) for v in grid] for u in grid]

def row(a,d,slot,b,pick,radius):
    i=d['Y_ix'].tolist().index(slot)
    I=range(7)
    J=range(4)
    scores=[iv.exp(interval(float(y))) for y in a.zp[i]]
    p=[x/sum(scores) for x in scores]
    V=[Q(15,16)*Q(float(v)) for v in d['V'][slot%4]]
    posts=[Q(float(v)) for v in d['beta']]
    alpha=Q(float(d['alpha']))
    C={0:[V[b]]*7}
    cost=Q(float(d['Y_cost'][i])+0.1)
    for sign in (1,-1):
        reward=[min(4,max(-4,sign*Q(float(m))-cost+V[b-1])) for m in d['M']]
        prior=sum(x*y for x,y in zip(reward,posts))
        C[sign]=[prior+alpha*y for y in reward]
    zr=distances(a.Z[i])
    zn=[sum(Q(float(x))**2 for x in z) for z in a.Z[i]]
    D=distances(a.H[i])
    S=[[Q(float(s)) for s in row] for row in a.S[i]]
    wr=[interval(float(x)) for x in a.w[:4]]
    R=interval(radius)
    def compare(opposite):
        u=[(interval(C[pick][j]-C[opposite][j])*p[j]) for j in I]
        checks=[]
        for k in I:
            L=[];eps=[]
            for j in I:
                z=interval('1.13')*iv.sqrt(interval(zr[j][k]))
                v=interval('.798')*iv.sqrt(interval(min(zn[j],zn[k])))
                r=[z+v*interval(abs(S[j][h]-S[k][h])) for h in J]
                L.append(r)
                eps.append(interval('.000002')+
                     R*iv.sqrt(interval(D[j][k])+sum((r[h]*wr[h])**2 for h in J))+
                     R**2*max(t.b for t in r)/2)
            W=[sum(abs(u[j])*L[j][h] for j in I) for h in J]
            h2=sum(u[j]*u[l]*interval((D[j][k]+D[l][k]-D[j][l])/2) for j in I for l in I)
            lin=R*iv.sqrt(h2+sum((W[h]*wr[h])**2 for h in J))+R**2*max(t.b for t in W)/2
            total=sum(u)-lin-interval('.000002')*sum(abs(t) for t in u)
            total-=sum(-u[j]*(iv.exp(eps[j])-1-eps[j]) for j in I if C[pick][j]<C[opposite][j])
            denom=sum(p[j]*iv.exp(eps[j]) for j in I)
            if total.a>0:checks.append((total/denom).a)
        assert checks
        best=max(checks)
        units=int(float(best)*1e11)-1
        assert interval(Q(units,10**11))<best and units>0
        return units
    return min(compare(opposite) for opposite in C if opposite!=pick)

def check(root):
    a,d=load(root)
    assert all(d['Y_pay'][i,1,0]!=d['Y_pay'][i,1,0] for i in (286,340))
    assert 284%4==0 and 340%4==0
    hist=[]
    for slot,b,s in [(284,2,-1),(285,1,0),(286,1,-1),(340,2,-1)]:
        hist.append(row(a,d,slot,b,s,'.109' if slot!=340 else '.122'))
    return dict(decimals=iv.dps,scale='1e-11',prefix_first_three=hist[:3],prefix_later=hist[3])
if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(check(Path(sys.argv[1])),indent=1))
