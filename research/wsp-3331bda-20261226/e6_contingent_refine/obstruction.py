"""An exact separating-vector proof for fixed E6 hidden features and real readouts."""
from prior import (np,F,BASE_WORDS,CTX,BASE,inputs,check,HERE,json,tag,RADIUS)
from study import panels,record
from joint import build,retime,direct_bound,Game,WIDE,singleton
from scipy.linalg import solve_triangular
from scipy.optimize import nnls
from functools import lru_cache

GRID=64
UNIT=1<<32
BASIS=tuple(tuple(int(i==j) for i in range(4)) for j in range(4))


@lru_cache(maxsize=256)
def bottom(u):
    """Certified floor for tanh(u/2) at nonnegative dyadic u."""
    assert u>=0
    p=F(1)
    s=p
    for k in range(1,41):
        p=p*u/k
        s+=p
    bound=(s-1)/(s+1)
    return F(int((bound*UNIT)//1),UNIT)


def dot(x,y):
    return sum(z*w for z,w in zip(x,y,strict=True))


class Necessary:
    """Rows (h,vector,c) mean vector @ ((W+D) h) >= c."""
    def __init__(self,p,tree):
        states,actions,labels=check(p,tree)
        actions.update({h:4+int(q) for h,q in labels.items()})
        self.act=[actions[k] for k in states]
        self.comp=[[j-1 for j in (1,2,3) if CTX.legal(p,s)[j]] for s in states.values()]
        self.H=np.stack([inputs(p,s,BASE.predict(p,s)) for s in states.values()])
        self.h=[tuple(map(F,row)) for row in self.H]
        self.W=[tuple(map(F,row)) for row in BASE_WORDS]
        self.initial=[]
        for a in self.h:
            center=dot(self.W[3],a)
            r2=RADIUS**2*dot(a,a)
            width=np.sqrt(float(r2))
            lo=int(np.floor(4*(float(center)-width)))*(GRID//4)
            hi=int(np.ceil(4*(float(center)+width)))*(GRID//4)
            assert F(lo,GRID)<=center<=F(hi,GRID)
            assert min((F(lo,GRID)-center)**2,(F(hi,GRID)-center)**2)>=r2
            self.initial.append((lo,hi))

    def rows(self,box):
        out=[]
        for j,y in enumerate(self.act):
            def add(v,c=0):
                out.append((j,v,F(c)))
            if y>3:
                s=2*y-9
                add((0,0,0,s))
                for m in self.comp[j]:
                    neg=tuple(-v for v in BASIS[m][:3])
                    add(neg+(F(s,2),))
                    add(neg+(0,),-1)
                continue
            e=BASIS[y-1]
            for m in self.comp[j]:
                if m!=y-1:
                    add(tuple(v-u for v,u in zip(e,BASIS[m])))
            add(e)
            a,b=box[j]
            if a>self.initial[j][0]:
                add((0,0,0,1),F(a,GRID))
            if b<self.initial[j][1]:
                add((0,0,0,-1),F(-b,GRID))
            for sign,l,u in ((-1,-b,-a),(1,a,b)):
                if u<=0:
                    continue
                left=F(max(0,l),GRID)
                right=F(u,GRID)
                slope=(bottom(right)-bottom(left))/(right-left)
                add(e[:3]+(-sign*slope,),bottom(left)-slope*left)
        return out

    def propose(self,rows):
        a=np.array([np.outer(np.asarray(v,dtype=float),self.H[j]).ravel() for j,v,c in rows])
        b=np.array([float(c) for j,v,c in rows])-a@BASE_WORDS.ravel()
        scale=np.linalg.norm(a,axis=1)
        a/=scale[:,None]
        b/=scale
        L=np.linalg.cholesky(a@a.T+np.eye(len(b))*1.e-8)
        u=nnls(L.T,solve_triangular(L,b,lower=True),maxiter=2048)[0]
        d=a.T@u
        support=[(int(j),round(float(u[j]/scale[j])*UNIT)) for j in np.flatnonzero(u)]
        head=self.H@(BASE_WORDS+d.reshape(4,49)).T
        return support,head

    def exact(self,rows,support):
        # Any nonnegative row combination is valid. Its magnitude cancels.
        weights=[[F(0)]*49 for _ in range(4)]
        rhs=F(0)
        for k,m in support:
            assert type(m) is int and m>=0 and 0<=k<len(rows)
            j,v,c=rows[k]
            rhs+=m*c
            for z,alpha in enumerate(v):
                if alpha:
                    weights[z]=[a+(m*alpha)*b for a,b in zip(weights[z],self.h[j])]
        rhs-=sum(dot(a,b) for a,b in zip(weights,self.W))
        norm=sum(dot(a,a) for a in weights)
        if rhs>0 and rhs**2>RADIUS**2*norm:
            return F(rhs**2,norm) if norm else F(10**9)
        return F(0)

    def generate(self,box):
        rows=self.rows(box)
        u,y=self.propose(rows)
        if self.exact(rows,u):
            return dict(weights=u)
        violations=[abs(np.tanh(y[j,3]/2))-y[j,m-1] if m<=3 else -np.inf
                    for j,m in enumerate(self.act)]
        k=int(np.argmax(violations))
        l,r=box[k]
        assert r-l>=2
        mid=max(l+1,min(r-1,round(y[k,3]*4)*(GRID//4)))
        return dict(node=k,mid=mid,left=self.generate(box[:k]+[(l,mid)]+box[k+1:]),
                    right=self.generate(box[:k]+[(mid,r)]+box[k+1:]))

    def verify(self,proof,box):
        if 'weights' in proof:
            bound=self.exact(self.rows(box),proof['weights'])
            assert bound>RADIUS**2
            return 1,bound
        k=proof['node']
        mid=proof['mid']
        assert type(k) is int and 0<=k<len(self.act) and self.act[k]<=3
        l,r=box[k]
        assert type(mid) is int and l<mid<r
        n,a=self.verify(proof['left'],box[:k]+[(l,mid)]+box[k+1:])
        m,b=self.verify(proof['right'],box[:k]+[(mid,r)]+box[k+1:])
        return n+m,min(a,b)


def run():
    base=json.loads((HERE/'incident.json').read_text())
    assert base['i']==59
    p=panels(False)['iid'][59]
    old,plans,scores,origin=build(p)
    assert str(scores['chosen'])==base['required']
    target=plans['chosen']
    out={}
    for i in (5,6):
        solver=Necessary(p,target[i][1])
        path=HERE/f'proof{i}.json'
        if path.exists():
            proof=json.loads(path.read_text())
        else:
            proof=solver.generate(solver.initial)
        n,b=solver.verify(proof,solver.initial)
        h=record(path.name,proof,'verify' if path.exists() else 'run')
        out[i]=dict(index=i,leaves=n,certificate=h,
                    min_bound_squared=str(b),support_mass=str(target[i][0]))
        print(i,n,float(b),h,flush=True)
    path=HERE/'obstruction.json'
    print(record(path.name,dict(incident=tag(base),proofs=list(out.values())),
                 'verify' if path.exists() else 'run'))


if __name__=='__main__':
    run()
