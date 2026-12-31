"""Explicit 459+7-state trellis. First-divergence envelope and tuple fallback."""
import numpy as np
from flight_load import need
from six_states import W,SIZES,BASE,SLOT
from six_viterbi import search
from voice_ops import word,fp
MICRO=9
G=MICRO*W
N=G+7
Z=N # previous source is this virtual node at t=0 only
def tuple_guard(candidate,lo,hi,w):
    """A tuple may be strict even when the best alignment is not."""
    b=np.stack([lo]+[hi]*6).reshape(7,len(lo),W,MICRO)
    for g,(j,n,y)in enumerate(zip(BASE,SIZES,candidate,strict=True)):
        b[0,:,j:j+y,:]=-np.inf;b[0,:,j+y+1:j+n,:]=-np.inf
        b[g+1,:,j+y,:]=-np.inf
    out,z=search(b,np.full(7,len(lo)),w['leave'],w['gaps'])
    need(out[0].tolist()==candidate and np.isfinite(z).all(),'tuple')
    return dict(lower=float(z[0]),alternative_upper=float(max(z[1:])),ok=bool(z[0]>max(z[1:])))
class Graph:
    def __init__(self,w):
        adv=np.log(w['leave']);stay=np.log1p(-w['leave'])
        yes,stop=np.log(w['gaps']);no,keep=np.log1p(-w['gaps'])
        def end(g):
            return [(Z,0.)]if not g else [(int(j)*MICRO+MICRO-1,adv[j])for j in np.where(SLOT==g-1)[0]]
        E=[]
        # Destinations contiguous, edges in stable tie order.
        for j in range(W):
            g=int(SLOT[j])
            for i in range(MICRO):
                d=j*MICRO+i
                E.append((d,d,stay[j],0.))
                if i>0:E.append((d-1,d,adv[j],0.))
                else:
                    for p,c in end(g):E.append((p,d,c,no[g]))
                    E.append((G+g,d,stop[g],0.))
        for g in range(7):
            d=G+g
            E.append((d,d,keep[g],0.))
            for p,c in end(g):E.append((p,d,c,yes[g]))
        self.edge={(p,d):(c,a) for p,d,c,a in E}
        need(len(self.edge)==len(E),'parallel edges')
        self.final={p:(c,no[6]) for p,c in end(6)}
        self.final[N-1]=(stop[6],0.)
        self.p,self.d,self.a,self.b=[np.array(v)for v in zip(*E)]
        self.begin=np.r_[0,1+np.flatnonzero(np.diff(self.d))]
        need(np.array_equal(self.d[self.begin],np.arange(N)),'destinations')
        self.ids=np.arange(len(E))
    def advance(self,u,e,pred=False):
        # Evaluate the two log transitions in order, then add emission once.
        x=(u[self.p]+self.a)+self.b
        v=np.full(N+1,-np.inf)
        v[:N]=np.maximum.reduceat(x,self.begin)
        back=None
        if pred:
            idx=np.minimum.reduceat(np.where(x==v[self.d],self.ids,len(x)),self.begin)
            back=self.p[idx]
        v[:G]+=e
        return v,back
    def finish(self,u):
        return max(
             (((u[j]+c)+d,j)for j,(c,d)in self.final.items()),key=lambda q:q[0])
    def best(self,scores,forbid=None):
        u=np.full(N+1,-np.inf);u[Z]=0.
        history=[]
        for step,row in enumerate(scores):
            u,b=self.advance(u,row,True)
            if forbid is not None and forbid[0]==step:u[forbid[1]]=-np.inf
            history.append(b)
        best,j=self.finish(u)
        if not np.isfinite(best):return [-1]*6,float(best),[]
        chain=[]
        for prev in reversed(history):
            chain.append(j);j=int(prev[j])
        need(j==Z,'path origin')
        chain.reverse()
        words=[]
        for j in chain:
            if j<G and (not words or j//MICRO!=words[-1]):
                words.append(j//MICRO)
        need(len(words)==6 and np.array_equal(SLOT[words],np.arange(6)),'six words')
        return (np.asarray(words)-BASE).tolist(),float(best),chain
    def strict(self,path,lo,hi):
        # alt never contains a path which is still identical to path.
        p=Z;u=v=0.;alt=np.full(N+1,-np.inf)
        for j,a,b in zip(path,lo,hi,strict=True):
            fixed=np.full(N+1,-np.inf);fixed[p]=v
            nxt,_=self.advance(alt,b)
            fresh,_=self.advance(fixed,b)
            c,d=self.edge[p,j]
            u=(u+c)+d
            if j<G:u+=a[j]
            v=fresh[j]
            fresh[j]=-np.inf
            alt=np.maximum(nxt,fresh)
            p=j
        c,d=self.final[p]
        low=(u+c)+d
        upper=self.finish(alt)[0]
        need(np.isfinite([low,upper]).all(),'path')
        return dict(lower=float(low),alternative_upper=float(upper),ok=bool(low>upper))
    def witness(self,path,values,raw):
        p=Z;calls=0
        def add(a,b):
            nonlocal calls
            if b==0.:return a
            calls+=1
            return raw(a,word(1.),word(b))
        score=word(0.)
        for j,value in zip(path,values,strict=True):
            c,d=self.edge[p,j]
            score=add(add(score,c),d)
            if j<G:score=add(score,value)
            p=j
        c,d=self.final[p]
        score=add(add(score,c),d)
        return fp(score),calls
