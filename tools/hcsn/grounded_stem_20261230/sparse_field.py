"""Two overlappable relation readouts beside the fourth-generation lexical and ACT slots."""
from hashlib import sha256
import json
import numpy as np
from . import alias_field as af, physical_actions as a, scale_replay as r
from .scale_visit_dense import dense_history
from .scale_replay import require

N=af.N
DOMAINS=("wordnet","county")
MODES=((1,-1,1,-1),(1,1,-1,-1))
OUT="blocks.0.out.weight"


def code(i):
    require(type(i)==int and i in (0,1),"unrecognized scope")
    return af.codes()*np.repeat(MODES[i],8)


def sites(i):
    require(type(i)==int and i in (0,1),"unrecognized scope")
    left=a.J+N*(i+1)
    return slice(left,left+N),slice(-left-N,-left)


def adj(edges):
    g=np.zeros((N,N),bool)
    for u,v in edges:
        require(type(u)==type(v)==int and 0<=u<v<N and not g[u,v],"invalid edge")
        g[u,v]=g[v,u]=True
    return g


def act_inputs():
    rows=[]
    for key in a.ROLES:
        n=len(a.WEIGHTS) if key=="android" else len(a.CELLS[key].w)
        for j in range(n+1):
            x=[0]*n
            if j<n:
                x[j]=1
            rows.append((key,tuple(x)))
    return rows


class Coupled:
    def __init__(self,root):
        info=json.loads((af.HERE/"alias_results.json").read_bytes())["training"][-1]
        f=af.Field(root)
        prior=f.install(info["weights"]["row_ids"])
        require(prior["full_sha256"]==info["exchange"]["full_sha256"],"not G4")
        self.f=f
        self.prior=prior["full_sha256"]
        self.w=f.w
        scale=np.sqrt(1/64+f.cfg.rms_eps)
        R=scale*np.linalg.solve(f.P.T@f.P,f.P.T)
        A=af.response(np.array([[af.GAIN]]))[0,0]
        self.unit=np.float32(1/(f.cfg.effective_residual_scale*6*(A-.375)))
        self.touched=0
        def assign(w,index,value):
            self.touched+=int((w[index]!=np.asarray(value,dtype=w.dtype)).sum())
            w[index]=value
        for i in (0,1):
            src,dst=sites(i)
            for site,gain,bias in (("drive",af.GAIN,0.),("gate",46.,-40.25),("time",0.,0.)):
                k=f"blocks.0.{site}."
                assign(f.w[k+"weight"],src,code(i)@R*gain if gain else 0.)
                assign(f.w[k+"bias"],src,bias)
            for layer in range(f.cfg.layers):
                k=f"blocks.{layer}.out."
                assign(f.w[k+"weight"],dst,0.)
                require(not f.w[k+"bias"][dst].any(),"residual bias")
        self.zero=self.digest()

    def digest(self):
        return a.digest(self.w,self.f.program)

    def bank(self,i):
        src,dst=sites(i)
        return self.w[OUT][dst,src]

    def install(self,i,edges,expected):
        # Build a complete transaction before touching the physical block.
        new=adj(edges).T*self.unit
        w=self.bank(i)
        before=self.digest()
        require(before==expected,"stale parent")
        old=w.copy()
        changed=int(np.count_nonzero(new!=old))
        try:
            w[:]=new
            edited=self.digest()
            w[:]=old
            require(before==self.digest(),"rollback")
            w[:]=new
            require(self.digest()==edited and np.array_equal(w,new),"replay")
        except BaseException:
            w[:]=old
            raise
        return dict(restored=before,full_sha256=edited,changed_f32=changed,bytes_changed=changed*4,
                    block_sha256=sha256(w.copy()).hexdigest())

    def forward(self,x):
        return np.vstack([dense_history(self.w,self.f.cfg,part[:,None])[:,0]
                         for part in np.array_split(x,2)])

    def check(self,groups):
        results={}
        masks=[]
        for i,name in enumerate(DOMAINS):
            x=code(i).astype("<f4")
            h=self.forward(x)
            _,dst=sites(i)
            raw=h.astype(float)-x.astype(float)@self.f.P.T
            scores=raw[:,dst]
            other=raw[:,sites(1-i)[1]]
            q=adj(groups[i])
            require(np.array_equal(scores>.5,q),"dense output")
            require(not (other>.5).any(),"other scope")
            masks.append(scores>.5)
            results[name]=dict(on=int(q.sum()),margin=float(np.min(abs(scores-.5))),
                      max_error=float(np.max(abs(scores-q))),other_scope_abs=float(abs(other).max()),
                      readout_sha256=sha256((scores>.5).tobytes()).hexdigest(),
                      hidden_sha256=sha256(h.tobytes()).hexdigest())
        legacy=self.f.dense()
        act=a.forward(self.w,self.f.heads,self.f.cfg,act_inputs())[1]
        require(not act["mismatch"],"ACT unit events")
        return dict(groups=results,checks_per_graph=N*N,old_lexical=legacy,action=act),masks
