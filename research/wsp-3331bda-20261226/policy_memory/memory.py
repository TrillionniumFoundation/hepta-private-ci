"""Frozen reusable E6 bias heads, planned without future observations."""
from pathlib import Path
import os,sys,gzip,copy,itertools,time,math
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
HERE=Path(__file__).resolve().parent
sys.path.insert(1,str(HERE.parent/"actuation_e6"))
from policy import (BASE,CTX,MODEL,OWN,NONE,FAIL,LABELS,orbit,worlds,context,sha256,
                    np,codec,F,json,evidence,weight,inputs,likelihoods)
from certificate import interval,choose,possible,action
from sparse_action import descendants,scalar,MARGIN
from collections import Counter

TRAIN,TEST,BOOT=5741120031,5741120032,5741120033
R=.625*(1-2.**-36)
PIN="e8a8547acce0b11862dad2de51f99da9db8ad38060830a57e9b5874fd205abfd"
PUBLIC=gzip.compress(codec.canonical(MODEL),mtime=0)
ROOT_B=np.asarray(BASE.network["b2"]).copy()


def pressure(p,kind):
    if kind=="mixed":
        return dict(p,failure_probability=.3,read_price=[v*1.25 for v in p["read_price"]],
                    latency_price=.025,repair_price=.09)
    return next(orbit(p,kind=="stress"))


def request(p,pred,leaves,state):
    supported={y for path,y,fee in leaves if weight(p,path)>0}
    if len(supported)==1:
        return F(next(iter(supported))),True
    lo,hi=interval(p,state,leaves,Counter())
    return choose(lo,hi,pred["belief"]),False


def extragradient():
    # min -t over 0 <= x1 <= x2 <= x3 <= 1, t in [0,1].
    A=np.array([[2,0,1,0],[1,2,0,0],[1,-1,0,0],[0,1,-1,0],
                [-3,0,0,1],[0,0,-1,1],[-1,-1,0,1]],float)
    b=np.array([1.,1.,0.,0.,0.,0.,0.])
    c=np.array([0.,0.,0.,-1.])
    x=np.array([.18,.375,.55,.2])
    dual=np.zeros(len(A))
    eta=.75/np.linalg.norm(A,2)
    snapshots=[]
    for i in range(4096):
        u=np.clip(x-eta*(c+A.T@dual),0.,1.)
        v=np.maximum(0.,dual+eta*(A@x-b))
        x=np.clip(x-eta*(c+A.T@v),0.,1.)
        dual=np.maximum(0.,dual+eta*(A@u-b))
        if i+1 in (1,16,64,256,1024,4096):
            snapshots.append(dict(step=i+1,x=x.tolist(),violation=float(max(0.,max(A@x-b)))))
    a=x[:3]/max(1.,2*x[0]+x[2],x[0]+2*x[1])
    assert 0<a[0]<a[1]<a[2]<1
    return [0.,*a,1.],snapshots


def templates(grid):
    records=set()
    for a,b,c in itertools.product(range(5),repeat=3):
        if grid:
            v=a*a+b*b+c*c
            if v>16 or v+2*min(a,b,c)+1<=16:
                continue
        elif tuple(sorted((a,b,c))) not in ((0,0,4),(1,1,3),(1,2,2)):
            continue
        for sign in (-1,1):
            records.add((a,b,0,sign*c))
            records.add((a,0,b,sign*c))
    return sorted(records)


def coverage(values,templates):
    """Exact lower bound on the closed positive ball dominated by these levels."""
    # Reduce to the WR face and one sign, recovering the sorted shell.
    maximal={tuple((a,b,c)) for a,b,d,c in templates if not d and c>=0}
    minimal=[]
    covered=0
    for triple in itertools.product(range(6),repeat=3):
        if any(all(j<=k for j,k in zip(triple,y)) for y in maximal):
            covered+=1
            continue
        v=sum(values[max(j-1,0)]**2 for j in triple)
        minimal.append(v)
    return min(minimal),covered


def load_actor(values):
    model=codec.decode(PUBLIC)
    model["network"]["b2"]=list(map(float,values))
    blob=gzip.compress(codec.canonical(model),mtime=0)
    reread=codec.decode(blob)
    actor=CTX.deploy["NumpyPolicy"](reread)
    got=actor.network["b2"]
    assert np.array_equal(got.view("u8"),np.asarray(values).view("u8"))
    d=[F(y)-F(x) for x,y in zip(ROOT_B,got)]
    assert sum(x*x for x in d)<=F(25,64) and sum(bool(x) for x in d)<=3
    reread["network"]["b2"]=ROOT_B.tolist()
    restored=gzip.compress(codec.canonical(reread),mtime=0)
    assert restored==PUBLIC
    actor.network["b2"].flags.writeable=False
    return actor,sha256(blob).hexdigest(),sum(x*x for x in d)


class Bank:
    def __init__(self,name):
        t=time.process_time()
        hist=None
        if name=="uniform":
            x=[(i/4)**2 for i in range(5)]
        elif name=="gradient":
            x,hist=extragradient()
        else:
            x=[0.,.2,.4,.6,1.]
        solve=time.process_time()-t
        table=templates(name=="uniform")
        if name=="legacy":
            table=[(1,1,1,0)]
        self.name=name
        self.templates=table
        self.actors=[]
        self.words={}
        self.budget=[]
        source=[]
        low=[F(0)]+[F(1)]*4
        for row in table:
            params=ROOT_B.copy()
            for j,k in enumerate(row):
                if k:
                    step=R*math.sqrt(x[abs(k)])
                    if name=="legacy":
                        step=23/64
                    param=float(ROOT_B[j]+(step if j==3 and k>0 else -step))
                    low[abs(k)]=min(low[abs(k)],abs(F(param)-F(ROOT_B[j])))
                    params[j]=self.words.setdefault((j,k),param)
                    assert params[j]==param
            actor,pin,r2=load_actor(params)
            self.budget.append(r2)
            self.actors.append(actor)
            source.append(pin)
        assert len(self.words)<=20
        self.delta=np.asarray([a.network["b2"]-ROOT_B for a in self.actors])
        self.delta.flags.writeable=False
        self.audit=dict(solve_seconds=solve,compile_seconds=time.process_time()-t-solve,
            squared_levels=list(map(float,x)) if name!="legacy" else None,
            experts=len(table),stored_words=len(self.words),
            materialized_edits=sum(sum(i!=0 for i in row) for row in table),
            max_saved_square=str(max(self.budget)),sha=sha256(codec.canonical(source)).hexdigest())
        if name!="legacy":
            v,n=coverage(low,table)
            self.audit.update(radius_lower=math.sqrt(float(v)),radius_squared=str(v),covered_corners=n)
        if hist:
            self.audit["gradient_trace"]=hist

    def choose(self,p,state,pred,q,only=None):
        """Vector prefilter, verify every selected branch using the reloaded actor."""
        ids=self.delta if only is None else self.delta[only:only+1]
        valid=CTX.legal(p,state)
        scores=np.asarray(pred["q"][1:4])[None,:]+ids[:,:3]
        peak=np.maximum(0.,np.max(np.where(np.array(valid[1:4]),scores,-np.inf),axis=1))
        raw=np.tanh((pred["logit"]+ids[:,3])/2)
        picked=[]
        for y in possible(q):
            candidates=np.flatnonzero((2*y-1)*raw-peak>=MARGIN/2+1.e-13)
            if not len(candidates):
                return
            i=int(candidates[0]) if only is None else only
            out=self.actors[i].predict(p,state)
            margin=out["q"][4+y]-max(x for x,enabled in zip(out["q"][:4],valid[:4]) if enabled)
            assert margin>=MARGIN/2 and action(p,state,out)==4+y
            picked.append(i)
        return tuple(picked)


def flexible(p,state,pred,q):
    # The optimal continuous solution under the same single-bias-per-row constraint.
    legal=CTX.legal(p,state)
    counts=tuple(int(k) for k in legal[1:4])+(1,)
    qs=tuple(v if valid else -1. for v,valid in zip(pred["q"][1:4],legal[1:4]))
    for y in possible(q):
        sign=2*y-1
        trial=scalar(sign*pred["logit"],qs,counts,[0.,1.],"direct")
        if trial is None or trial[0]>R*R:
            return False
        gaps=trial[2]
        a=copy.copy(BASE)
        params=ROOT_B+np.array([-gaps[0],-gaps[1],-gaps[2],sign*gaps[3]])
        a.network=dict(BASE.network,b2=np.asarray(json.loads(codec.canonical(params.tolist()))))
        assert sum((F(x)-F(y))**2 for x,y in zip(a.network["b2"],ROOT_B))<=F(25,64)
        post=a.predict(p,state)
        assert action(p,state,post)==4+y
    return True


def roots(smoke=False):
    samples=worlds.sample(105396 if smoke else TRAIN,12 if smoke else 512,"policy_memory_fit")
    for i,base in enumerate(samples):
        for name in ("iid","stress"):
            public=pressure(base,name)
            s=CTX.initial(public)
            pred=BASE.predict(public,s)
            prior=action(public,s,pred)
            target=prior
            q=None
            if prior not in LABELS:
                leaves=descendants(public,s,(),None,[])
                q,_=request(public,pred,leaves,s)
                if q is not None:
                    target=4+int(q) if q in (0,1) else -1
            yield dict(idx=i,kind=name,p=public,s=s,pred=pred,prior=prior,target=target,q=q)


def fit(bank,smoke=False):
    hits=np.zeros(len(bank.actors),dtype=int)
    counts=Counter()
    for d in roots(smoke):
        target=d["target"]
        if target<0:
            counts["random_excluded"]+=1
            continue
        counts["deterministic"]+=1
        counts["base_match"]+=int(target==d["prior"])
        p,state=d["p"],d["s"]
        hidden=np.array(d["pred"]["q"][1:4])
        q=hidden+bank.delta[:,:3]
        a=np.tanh((d["pred"]["logit"]+bank.delta[:,3])/2)
        scores=np.column_stack((a*0,q,-a,a))
        choices=np.argmax(np.where(CTX.legal(p,state),scores,-np.inf),axis=1)
        hits+=choices==target
    winner=int(np.argmax(hits))
    return winner,dict(counts=counts,hits=hits.tolist(),winner=winner,
                       template=bank.templates[winner])
