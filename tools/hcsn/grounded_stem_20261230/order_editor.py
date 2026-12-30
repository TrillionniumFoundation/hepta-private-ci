"""Update the query policy itself on completed tasks. No BP, no new weights from labels."""
from hashlib import sha256
import numpy as np
from . import sparse_field as f, graph_cert as cert, hia_action
from .scale_replay import require
from .scale_visit_dense import dense_history

POLICIES=("left","right","center","outer","exposed","unexposed","alternate","fixed_shuffle")
K=len(POLICIES)
CONTEXTS=4
SRC=slice(775,779)
DST=slice(-783,-775)
LIMIT=60160                     # 4 * 47 * 64 * 5
CAP=64


def context(degrees):
    require(0<len(degrees)<=CAP and all(type(x)==int and 0<=x<len(degrees) for x in degrees),
            "degree input")
    return min(3,max(0,sum(degrees)//len(degrees)-1))


def solve(degrees,measure,mode,rule="exact"):
    """Use a common minimum degree. Only the order of ties can change."""
    n=len(degrees)
    require(mode in POLICIES and rule in ("static","exact") and n<=CAP,"policy")
    left=set(range(1,n+1))
    found=[set() for _ in range(n+1)]
    asks=0
    touched=0
    transcript=[]
    while left:
        d={i:degrees[i-1]-len(found[i]) for i in left}
        high=len(left)-1
        require(0<=min(d.values())<=max(d.values())<=high,"residual degrees")
        forced=[i for i in left if d[i] in (0,high)]
        if forced:
            i=min(forced)
            new=sorted(left-{i}) if d[i] else []
        else:
            m=min(d.values())
            require(0<m<=5,"unresolved core")
            def key(i):
                center=abs(2*i-(n+1))
                seen=len(found[i])
                priorities=(i,-i,center,-center,-seen,seen,i if len(left)%2 else -i,(37*i+11)%67)
                return (priorities[POLICIES.index(mode)],i)
            i=min((u for u in left if d[u]==m),key=key)
            def read(k):
                nonlocal asks
                x=measure(i,k)
                require(type(x)==int and 0<=x<=degrees[i-1]*n**k,"observation")
                transcript.append((i,k,x))
                asks+=1
                return x-sum(v**k for v in found[i])
            new,_=cert._row(tuple(sorted(left-{i})),m,read,None,rule)
            touched+=1
        require(len(set(new))==d[i] and set(new)<=left-{i},"neighbors")
        for j in new:
            found[i].add(j)
            found[j].add(i)
        left.remove(i)
    require(all(len(found[i])==degrees[i-1] for i in range(1,n+1)) and
            all(sum(v**k for v in found[u])==x for u,k,x in transcript),"row audit")
    edges=frozenset((i,j) for i in range(1,n+1) for j in found[i] if i<j)
    require(asks<=min(n*5,len(edges)),"probe bound")
    return edges,asks,touched


def replay(n,edges):
    """Feedback restricted to what the just completed reconstruction contains."""
    g=np.zeros((n,n),dtype=np.int64)
    for i,j in edges:
        require(1<=i<j<=n,"replay")
        g[i-1,j-1]=g[j-1,i-1]=1
    features=g@(np.arange(1,n+1,dtype=np.int64)[:,None]**np.arange(6))
    deg=features[:,0].tolist()
    def query(i,k):
        return int(features[i-1,k])
    reports=[]
    for mode in (*POLICIES,"newton"):
        graph,cost,touches=solve(deg,query,"left" if mode=="newton" else mode,
                                "static" if mode=="newton" else "exact")
        require(graph==edges,"shadow recovery")
        reports.append((cost,touches))
    return np.array(reports,dtype=int)


def decision(values):
    require(len(values)==K and all(type(v)==int and 0<=v<=LIMIT for v in values),"loss domains")
    j,scores=hia_action.choose([[v,i] for i,v in enumerate(values)],[-8,-1],-8*LIMIT-7,1)
    require(j==min(range(K),key=lambda i:(values[i],i)),"selection mismatch")
    return j


def update(current,bin_id,losses):
    require(current.shape==(CONTEXTS,K) and current.dtype.kind in ("i","u") and
            (current>=0).all() and (current<=LIMIT).all(),"prior")
    require(type(bin_id)==int and 0<=bin_id<CONTEXTS,"context")
    require(len(losses)==K and all(type(v)==int and 0<=v<=5*CAP for v in losses),"losses")
    regret=np.asarray(losses,dtype=np.int64)-min(losses)
    proposal=current.astype(np.int64)+regret[None,:]
    proposal[bin_id]+=3*regret
    require((proposal<=LIMIT).all(),"horizon exceeded")
    return proposal


class Controller:
    """The 4x8 cumulative loss table lives in a protected physical output block."""
    def __init__(self,model):
        self.m=model
        self.w=model.w
        self.config=model.f.cfg
        require(self.config.width==1024 and self.config.layers==24,"wrong trunk")
        self.x=np.eye(32,dtype="<f4")[:4].copy()
        P=self.w["input_projection.weight"].astype(float)
        self.initial=self.x@P.T
        R=np.sqrt(1/64+self.config.rms_eps)*np.linalg.solve(P.T@P,P.T)
        self.touched=0
        def assign(k,index,new):
            w=self.w[k]
            self.touched+=int((w[index]!=np.asarray(new,dtype=w.dtype)).sum())
            w[index]=new
        for name,slope,bias in (("drive",.55,0.),("gate",46.,-40.25),("time",0.,0.)):
            key=f"blocks.0.{name}."
            assign(key+"weight",SRC,slope*(self.x@R) if slope else 0.)
            assign(key+"bias",SRC,bias)
        for layer in range(24):
            assign(f"blocks.{layer}.out.weight",DST,0.)
            require(not self.w[f"blocks.{layer}.out.bias"][DST].any(),"offset")
        self.table=self.w[f.OUT][DST,SRC].T
        b=f.af.response(np.array([[.55]]))[0,0]
        self.factor=self.config.effective_residual_scale*6*(b-.375)*f.r.sigmoid(5.75)
        self.digest=model.digest()

    def read(self):
        h=dense_history(self.w,self.config,self.x[:,None])[:,0]
        raw=(h[:,DST].astype(float)-self.initial[:,DST])/self.factor
        v=np.rint(raw).astype(np.int64)
        err=float(abs(raw-v).max())
        require(err<.25 and np.array_equal(v,self.table),"physical integer mismatch")
        return v,err

    def apply(self,proposal,expected):
        require(proposal.shape==(CONTEXTS,K) and proposal.dtype.kind in ("i","u")
                and (proposal>=0).all() and (proposal<=LIMIT).all(),"transaction")
        prior=self.table.copy()
        require(np.array_equal(prior,expected),"stale transaction")
        try:
            self.table[:]=proposal
            out,err=self.read()
            require(np.array_equal(out,proposal),"wrong policy")
        except BaseException:
            self.table[:]=prior
            raise
        return out,dict(maximum_error=err,changed=int((prior!=out).sum()),
                    table_sha256=sha256(self.table.copy()).hexdigest())
