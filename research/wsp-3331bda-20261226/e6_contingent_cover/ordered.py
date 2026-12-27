"""Compare the globally optimized thresholds at an exact target."""
from pool import F,np
from matrix import Constraints,integer,M,Kernel,WIDE
from copy import copy
from bisect import bisect_right

class Ordered:
    def __init__(self,S):
        self.s=S
        self.game=t=copy(S.g)
        t.T=1
        self.one=Kernel(t,WIDE)
        self.knots=np.array(S.knots,dtype=object)
        self.old=4*S.origin-self.knots[None,:,None]
        self.n=len(self.knots)

    def fixed(self,diff,want,scale=1):
        """diff is sum(weight * unnormalized z-difference), sum(weights)=scale."""
        s=self.s
        kappa=self.knots
        den=4*s.d*scale
        level=want*den
        score,flags=s.proc.worst(diff)
        potential=4*score
        lo=potential.min()
        if lo>=level:
            return True,dict(kind='shared',bound=str(F(lo,den)))
        proposal=self.old*scale+4*diff
        probes=0
        moves=[]
        def row(scenario,k):
            w,f=scenario
            y=s.g.signs[w]
            probs=integer(s.proc.masses(w,f))
            return proposal[y]@probs-scale*(self.old[y,k]@probs)
        def cut(line):
            ids=np.flatnonzero(line>=level)
            if len(ids)==0:
                return None
            i,j=int(ids[0]),int(ids[-1])
            assert j-i+1==len(ids)
            def root(l,r):
                slope=F(line[r]-line[l],kappa[r]-kappa[l])
                return F(kappa[l])+(level-line[l])/slope,slope
            a,rise=root(i-1,i) if i else (F(kappa[0]),None)
            b,fall=root(j,j+1) if j+1<self.n else (F(kappa[-1]),None)
            assert a<=b and (rise is None or rise>0) and (fall is None or fall<0)
            return a,b,rise,fall
        def oracle(t,k):
            j=min(self.n-2,bisect_right(kappa,t)-1)
            assert kappa[j]<=t<=kappa[j+1]
            l=(t-kappa[j])/(kappa[j+1]-kappa[j])
            x,y=l.numerator,l.denominator
            v=(y-x)*proposal[:,j:j+1]+x*proposal[:,j+1:j+2]-y*scale*self.old[:,k:k+1]
            worst,bits=self.one.worst(v)
            w=int(np.argmin(worst[:,0]))
            sc=w,int(bits[w,0])
            a=F(worst[w,0],y)
            vv=row(sc,k)
            assert a==(1-l)*vv[j]+l*vv[j+1]
            return a,sc
        for k in np.argsort(potential.min(axis=0),kind='stable').tolist():
            w=int(np.argmin(potential[:,k]))
            value=F(potential[w,k])
            if value>=level:
                continue
            sc=w,int(flags[w,k])
            a,b=F(kappa[0]),F(kappa[-1])
            left=right=None
            t=F(kappa[k])
            for _ in range(2048):
                line=row(sc,k)
                interval=cut(line)
                if interval is None:
                    assert max(line)<level
                    return False,dict(kind='one',k=k,scenario=sc,upper=str(F(max(line),den)),probes=probes)
                x,y,rise,fall=interval
                assert x>t or y<t
                if x>a:
                    a,left=x,(rise,sc)
                if y<b:
                    b,right=y,(fall,sc)
                if a>b:
                    u,s1=left
                    v,s2=right
                    weight=-v/(u-v)
                    mixed=weight.numerator*row(s1,k)+(weight.denominator-weight.numerator)*row(s2,k)
                    high=F(max(mixed),den*weight.denominator)
                    assert high<want and 0<weight<1
                    return False,dict(kind='two',k=k,left=s1,right=s2,weight=str(weight),
                                      upper=str(high),probes=probes)
                t=max(a,min(t,b))
                value,sc=oracle(t,k)
                probes+=1
                if value>=level:
                    moves.append([k,str(t)])
                    break
            else:
                raise ArithmeticError('separation did not terminate')
        return True,dict(kind='ordered',moves=moves,probes=probes)
