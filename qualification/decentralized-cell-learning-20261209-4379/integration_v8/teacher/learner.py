"""A fixed encoder and additive user-cell normal equations. No network calls."""
import os
for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[key]='1'
from traces import *
import numpy as np
import scipy.linalg as la
import scipy.optimize as opt
from sklearn.feature_extraction import FeatureHasher
from scipy.sparse import hstack
from time import perf_counter
from functools import lru_cache
from collections import Counter
@lru_cache(maxsize=40000)
def tok(s):
    s=re.sub(r'[\w.+-]+@[\w.-]+',' EMAILTOKEN ',s)
    s=re.sub(r'\b[\w-]*\d[\w-]*\b',' NUMTOKEN ',s)
    return re.findall(r'[a-z]+',s.lower())
def structural(px):
    b,v,l,seen,u,n=px
    us=tok(u[-1]) if u else ()
    prior=[s for s in seen if s!='reply']
    last=prior[-1] if prior else 'empty'
    h=Counter({'_':2.,'back:'+b:1.5,'prev:'+v:1.8,'last:'+last:1.0,'result:'+l:1.,
        'two:'+'|'.join(seen[-2:]):1.1,'stage:'+str(min(len(seen),7)):0.75,
        't:'+str(min(n,4)):0.9,'nu:'+str(min(len(u),6)):0.75,'size:'+str(min(len(us)//6,6)):0.8,
        'join:'+b+last+l:0.8})
    for a,k in Counter(prior).items():
        h['history:'+a]=0.6
        h['freq:'+a+str(min(k,3))]=0.4
    return h
def words(px):
    _,_,_,_,u,_=px
    h=Counter()
    if u:
        for name,x,q in [('now:',tok(u[-1]),2.),('context:',[t for s in u[:-1] for t in tok(s)],1.5)]:
            for t in set(x):h[name+t]=q/math.sqrt(max(1,len(set(x))))
    return h
def design(data):
    out=[]
    for f,n in ((structural,192),(words,576)):
        out.append(FeatureHasher(n_features=n,input_type='dict').transform(f(x[4]) for x in data))
    return hstack(out,format='csr')
def episode_weight(ep):
    sizes=Counter(ep);counts=Counter((e[0],e[1])for e in sizes)
    w=np.array([1/(sizes[e]*counts[e[:2]])for e in ep])
    # Fixed 100 units per profile, equal teacher mass.
    return w*(100*len({e[0] for e in sizes})/w.sum())
def mass(X,Y,w):
    A=X.multiply(w[:,None])
    return (X.T@A).toarray(),X.T@(w[:,None]*Y)
def direct(G,H,ridge):
    G=G.copy();G.flat[::len(G)+1]+=ridge
    return la.solve(G,H,assume_a='pos',check_finite=False)
def empirical(X,Y,w,ridge,kind='ridge',tol=1.0e-7,niter=500):
    shape=(X.shape[1],Y.shape[1]);hist=[]
    def loss(t):
        W=t.reshape(shape)
        y=X@W
        if kind=='logistic':
            y-=y.max(axis=1)[:,None]
            e=np.exp(y);n=e.sum(axis=1)
            obj=w@(np.log(n)-(Y*y).sum(axis=1))
            r=e/n[:,None]-Y
        else:
            r=y-Y;obj=.5*(w@(r*r).sum(axis=1))
        grad=X.T@(r*w[:,None])+ridge*W
        hist.append(float(np.linalg.norm(grad)))
        return obj+ridge/2*(t@t),grad.ravel()
    out=opt.minimize(loss,np.zeros(np.prod(shape)),method='L-BFGS-B',jac=True,options={'gtol':tol,'ftol':1e-14,'maxiter':niter})
    return out.x.reshape(shape),dict(converged=bool(out.success),nit=out.nit,rel_grad=hist[-1]/hist[0])

def mask(indices,x):
    return np.fromiter((i in indices for i in x),bool)
def summarize(data,y,pred,reply):
    ep=defaultdict(list);cl=defaultdict(list);perteacher={};groups=defaultdict(lambda:defaultdict(list))
    for i,r in enumerate(data):
        ep[r[2]].append(i)
        if y[i]!=reply:cl[y[i]].append(i)
    hit=(y==pred);first=[];exact=[];prefix=[];nfirst=0
    for e,idx in ep.items():
        v=hit[idx];groups[e[0]][e[1]].append(float(v.mean()))
        if (y[idx]!=reply).any():
            first.append(hit[idx[np.flatnonzero(y[idx]!=reply)[0]]])
        exact.append(v.all());prefix.append(v.cumprod().sum()/len(v))
    by={p:float(np.mean([np.mean(h)for h in g.values()])) for p,g in groups.items()}
    for t in 'gs':perteacher[t]=float(np.mean([np.mean(g[t])for g in groups.values()]))
    return dict(score=float(np.mean(list(by.values()))),teacher=perteacher,
            decisions=len(hit),tool_n=int((y!=reply).sum()),micro=float(hit.mean()),
            tools=float(hit[y!=reply].mean()),firsttool=float(np.mean(first)),
            macrotool=float(np.mean([hit[idx].mean() for idx in cl.values()])),
            exact=float(np.mean(exact)),prefix=float(np.mean(prefix)),by=by)
def paired(A,B):
    keys=sorted(A)
    diff=np.array([A[p]-B[p] for p in keys])
    rng=np.random.default_rng(4379)
    boot=rng.choice(diff,(10000,len(keys)),replace=True).mean(1)
    return dict(delta=float(diff.mean()),wins=int((diff>1.e-12).sum()),losses=int((diff< -1.e-12).sum()),interval=np.quantile(boot,[.025,.975]).tolist())
class Sets:
    def __init__(self,dom,records,profile):
        self.dm=dom;self.acts=roster_cache[dom];self.full=profile
        self.rows=[r for r in records if r[1]==dom]
        self.keys=[r[2] for r in self.rows]
        self.y=np.array([self.acts.index(r[5])for r in self.rows])
        self.Y=np.eye(len(self.acts))[self.y]
        self.X=design(self.rows)
    def train(self,src="gs",frac=1.,full=False):
        keys=self.full[:max(1,math.ceil(frac*len(self.full)))]
        return np.array([j for j,(p,t,k,z) in enumerate(self.keys)
                     if p in keys and t in src and (z<4 or full)])
    def batch(self,ids):
        ep=[self.keys[i] for i in ids];w=episode_weight(ep)
        return self.X[ids],self.Y[ids],w
    def judge(self,split):
        ids=np.array([i for i,x in enumerate(self.rows)if x[0]==split])
        return ids,self.X[ids],lambda pred:summarize([self.rows[i]for i in ids],self.y[ids],pred,self.acts.index('reply'))
    def trie(self,train,ids):
        counts=defaultdict(Counter)
        def path(px):
            b,v,l,seen,u,n=px
            return [(),(b,),(b,v),(b,v,l),(b,v,l,tuple(seen[-2:]))]
        for i in train:
            for k in path(self.rows[i][4]):counts[k][self.y[i]]+=1
        out=[]
        for i in ids:
            c=next(counts[a]for a in reversed(path(self.rows[i][4])) if sum(counts[a].values())>=8)
            out.append(c.most_common(1)[0][0])
        return np.array(out)
def dataset(phase):
    assert sha((D/'manifest.json').read_bytes())=='1630572806c6fb82a803bd24c4a7dad9f830e046aae11e196e8f843133ed7489'
    meta=json.loads((D/'manifest.json').read_text())
    z,audit=records(['train',phase])
    return {dm:Sets(dm,z,g['train'])for dm,g in meta['ids'].items()},audit
