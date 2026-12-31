"""Exact support pruning on an outward integer relaxation of the edit guard."""
from pathlib import Path
import sys,json,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
from r7_core import need
RATE=10**12
UNIT=10**6
def outward(M,b):
    U=np.array([[-((-x*RATE)//c.N)for x in row]for row in M],np.int64)
    v=np.array([(x*RATE)//c.N for x in b],np.int64)
    assert U.shape==(17,c.f.SIZE) and v.shape==(17,) and np.max(abs(U))<=4*RATE and np.max(abs(v))<=4*RATE
    return U,v
def bound(U,v,ids,k,y):
    # Inputs for A are upper rounded, RHS lower rounded.
    need(all(type(a)is int and a>=0 for a in y)and len(y)==17 and sum(y)<=UNIT,'weight')
    need(0<=k<=27 and np.max(abs(v))<=120*RATE,'magnitude')
    target=sum(int(x)*a for x,a in zip(v,y))
    # <=4e12 per matrix entry times <=1e6 total multiplier weight.
    s=np.asarray(y,dtype=np.int64)@U[:,ids]
    h=s if len(s)<=k+1 else np.partition(s,-(k+1))[-(k+1):]
    z=sorted([max(0,int(a))for a in h],reverse=True)+[0]*(k+1)
    spare=sum(z[:k])-target
    if spare<0:return None
    if k==0:return ids,np.array([],dtype=int)
    # To be selected, item plus k-1 best must suffice. To be excluded,
    # k best minus item plus next must still suffice.
    must=z[k]+spare;low=z[k-1]-spare
    force=ids[s>must] if must<=2**62 else np.array([],int)
    keep=ids[s>=low] if low>=-(2**62) else ids
    return (np.setdiff1d(keep,force,assume_unique=True)if len(force)else keep),force
def reduce(U,v,ids,k,y):
    q=bound(U,v,ids,k,y)
    if q is None:return None
    rest,must=q
    if len(must)>k:return None
    return v-U[:,must].sum(1),rest,k-len(must),list(map(int,must))
def mult(y):
    y=np.maximum(np.array(y,float),0)
    return np.floor(y*(UNIT/max(y.sum(),1.e-300))).astype(int).tolist()
def prove(U,v,ids,k,tree):
    # Each internal node partitions all remaining 0/1 assignments.
    state=reduce(U,v,ids,k,tree[0])
    if not state:
        need(len(tree)==1,'terminal');return 1
    t,I,m,_=state
    if len(tree)==2:return 1+prove(U,t,I,m,tree[1])
    need(len(tree)==4 and tree[1] in I and m>0,'branch')
    j=tree[1];K=I[I!=j]
    return 1+prove(U,t,K,m,tree[2])+prove(U,t-U[:,j],K,m-1,tree[3])
class Found(Exception):pass
class Search:
    def __init__(self,M,b,cap=50000):
        self.M,self.b=M,b
        self.U,self.v=outward(M,b)
        self.A=np.array(M,float)*(10**7/c.N)
        self.B=np.array(b,float)*(10**7/c.N)
        self.calls=0;self.cap=cap
    def solve(self,v,ids,k,yes,path,seed):
        from scipy.optimize import linprog
        self.calls+=1
        if self.calls>self.cap:raise RuntimeError('node limit')
        if self.calls%1000==0:print('nodes',self.calls,len(ids),k,len(path),flush=True)
        U=self.U
        if seed is not None:
            t=reduce(U,v,ids,k,seed)
            if t is None:return [seed]
            v0,J,m,h=t
            if len(h)>0 or len(J)<.5*len(ids):
                return [seed,self.solve(v0,J,m,yes+h,path+'r',None)]
        if k==0:
            x=max(range(17),key=lambda j:v[j])
            if v[x]>0:return [[int(i==x)for i in range(17)]]
            raise Found(yes)
        b=self.B-self.A[:,yes].sum(1)
        if not len(ids):raise RuntimeError('empty')
        T=self.A
        if len(ids)>800:
            u=T[:,ids]
            v0=np.max(abs(u),axis=0)
            if seed is not None:v0+=abs(np.array(seed)@u)
            active=ids[np.argpartition(v0,-500)[-500:]]
        else:active=ids
        for rep in range(24):
            C=np.c_[T[:,active],np.ones(17)]
            q=linprog(np.r_[np.ones(len(active)),1e4],A_ub=-C,b_ub=-b,
                 bounds=[(0,1)]*len(active)+[(0,None)],method='highs-ds')
            if not q.success:raise RuntimeError(q.message)
            y=mult(-q.ineqlin.marginals)
            reduced=reduce(U,v,ids,k,y)
            if reduced is None:return [y]
            t,J,m,h=reduced
            if len(h)>0 or len(J)<.5*len(ids):
                return [y,self.solve(t,J,m,yes+h,path+'r',None)]
            if len(active)==len(ids):break
            scores=(-q.ineqlin.marginals)@T
            extra=np.setdiff1d(ids[scores[ids]>1.0000001],active,assume_unique=True)
            if not len(extra):break
            top=extra[np.argsort(-scores[extra])[:300]]
            active=np.r_[active,top]
        pressure=q.x[:-1]
        if q.fun<=k+1.e-7:
            guess=yes+active[pressure>.5].tolist()
            if len(guess)<=len(yes)+k and all(sum(x[z]for z in guess)>=b0 for x,b0 in zip(self.M,self.b)):
                raise Found(guess)
        ranks=np.argsort(-np.minimum(pressure,1-pressure))
        i=next(int(active[idx])for idx in ranks if active[idx] in J)
        I=J[J!=i]
        add=self.solve(t-U[:,i],I,m-1,yes+[i],path+'1',y)
        no=self.solve(t,I,m,yes,path+'0',y)
        return [y,i,no,add]
    def run(self,w,k):
        ids=np.arange(self.U.shape[1])
        try:
            proof=self.solve(self.v,ids,k,[],'',mult(w))
            n=prove(self.U,self.v,ids,k,proof)
            print('proved',k,n,flush=True)
            return dict(k=k,proof=proof,n=n)
        except Found as a:
            ids=sorted(a.args[0])
            if not all(sum(x[z]for z in ids)>=b0 for x,b0 in zip(self.M,self.b)):
                raise RuntimeError('rounding gap')
            print('found',k,ids,flush=True)
            return dict(k=k,ids=ids)
def run(selected=(25,26,6,7)):
    case=c.Case();W=c.initial()
    for row in json.loads((HERE/'r7_pick.json').read_bytes()):
        if row['status']!='candidate':continue
        for k in range(row['dual']['lower_bound'],len(row['check']['flips'])):
            if k not in selected:continue
            print('start',k,flush=True)
            try:
                M,b=case.constraint(W,row['ppm'],row['slack'])
                s=Search(M,b)
                a=s.run(row['dual']['multipliers'],k)
                if 'ids'in a:
                    V=c.apply(W,a['ids'])
                    a['check']=case.validate(W,V,row['ppm'],row['slack'],(M,b))
                raw=(json.dumps(a,sort_keys=True,separators=(',',':'))+'\n').encode()
                name='r7_card%d.json'%k
                if (HERE/name).exists():
                    print('kept preexisting witness',flush=True)
                    continue
                (HERE/name).open('xb').write(raw)
                print(name,len(raw),c.sha(raw),flush=True)
            except Exception as ex:print('failure',k,type(ex).__name__,str(ex),flush=True)
        W=c.apply(W,row['check']['flips'])
if __name__=='__main__':run()
