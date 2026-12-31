"""Three-step obstruction with unrestricted intermediate policies and the R9 final observer."""
from pathlib import Path
import sys,json
from fractions import Fraction as F
from math import comb,floor,ceil
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_grade import a,c,j,f,edge,m,need,source,LOCK
from r9_limit import confidence
S=m.S
T=160**128
BETA=F(1,1000)
L=f.TRIALS[12]
H=f.TRIALS[13]
def values(law,blocks):
    need(law[1]==128,'length')
    ids=source()['picks'][-1]
    D,A,B,C,keys=j.refine(law,blocks,ids)
    old=edge(D,A,C)
    given=source()['results'][law[0]]['vs_r6']
    need(old['old']==given['old']and old['net']==given['net'],'seed')
    return F(old['old'][1],S),F(edge(D,C,C)['old'][1],S)
def bayes(p0):
    need(L[0]=='long55'and L[2:]==(11,0,()),'static')
    # Penalize a previous-correct loss by e, independently at every observation.
    # Valid for unrestricted binary previous and new classifiers.
    choices=[]
    for r in range(64,129):
        ratio=F(11,9)**(2*r-128)
        top=sum(comb(128,t)*(11**t*9**(128-t)-ratio*9**t*11**(128-t))for t in range(r+1,129))
        choices.append((ratio-1,top/20**128))
    peak=sum(comb(128,t)*11**t*9**(128-t)for t in range(65,129))
    peak=F(2*peak+comb(128,64)*11**64*9**64,2*20**128)
    P=[p0]
    for _ in range(2):
        K=BETA*sum(P)
        P.append(min(peak,p0+min(t*K+v for t,v in choices)))
    return P
def dynamic(p0):
    need(H[0]=='long_hazard','Markov')
    M=confidence(H)
    odds=M/(1-M)
    P=[p0]
    for _ in range(2):P.append(min(M,P[-1]*(1+BETA*(odds-1))))
    return P
def input_data():
    _,o,n=c.p.cases()[0]
    blocks=a.parts(o,n,16)
    _,stat=values(L,blocks)
    seed,mark=values(H,blocks)
    W,_,V=f.origin()
    seedbits=c.bits(W);oldbits=c.bits(V)
    hot=set(source()['picks'][-1])
    A={};B={}
    for i in range(49*17*208):
        u=f.lift(128,seedbits,i)
        v=f.lift(128,oldbits,i)^(i in hot)
        if u!=v:A[i]=u;B[i]=v
    picks=sorted(A)
    def known(law):
        rows=j.compute(law,blocks,picks)
        def correct(bit,i):
            z=rows[i]
            s=int(not bit)
            return z[s]+z[s+2]+z[s+4]
        return {i:(correct(A[i],i),correct(B[i],i))for i in picks}
    s=known(L);h=known(H)
    return seed,bayes(stat),dynamic(mark),[(s[i][1],h[i][1],h[i][0])for i in picks]
def evaluate(data,ws,wh,k):
    seed,p,q,rows=data
    need(min(ws,wh)>=0 and type(k)is int and 1<=k<=3,'dual')
    a=BETA*sum(p[:k]);b=BETA*sum(q[:k])
    # ws,wh may both be fractions, cast total explicitly for exact integer division.
    v=F(sum(min(ws*x+wh*y,z)for x,y,z in rows),T)
    lo=v-ws*a-wh*b
    return dict(steps=k,static_cap=ceil(S*a),hazard_cap=ceil(S*b),rhs=ceil(S*BETA*seed),
        floor=floor(lo*S),gap=floor((lo-BETA*seed)*S),seed_conditional_lower=floor(S*lo/seed),
        static_weight=[ws.numerator,ws.denominator],hazard_weight=[wh.numerator,wh.denominator])
def float_hint():
    from scipy.optimize import linprog
    import numpy as np
    data=input_data()
    seed,p,q,rows=data
    print([float(x)for x in p],[float(x)for x in q],len(rows))
    M=np.array([[float(F(y,T))*1e6 for y in r]for r in rows]).T
    for k in (1,2,3):
        cap=np.array([float(BETA*sum(t[:k]))*1e6 for t in (p,q)])
        fit=linprog(-M[2],A_ub=M[:2],b_ub=cap,bounds=(0,1),method='highs-ds')
        w=[F(round(-v*10**6),10**6)for v in fit.ineqlin.marginals]
        print(k,fit.success,w,evaluate(data,*w,k),flush=True)
if __name__=='__main__':float_hint()
