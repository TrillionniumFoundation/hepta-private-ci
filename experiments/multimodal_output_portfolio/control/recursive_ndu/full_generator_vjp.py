#!/usr/bin/env python3
"""Fixed-policy F64 differentiable replay and independent NumPy directions."""
import math
import numpy as np
import torch
from scipy.special import erfcx,log_ndtr,expit
from frozen_numpy_forward import FrozenForward,head_features,quality

def layout(model):
    rows=[]; begin=0
    for name,p in model.named_parameters():
        rows.append(dict(name=name,shape=list(p.shape),start=begin,stop=begin+p.numel()))
        begin+=p.numel()
    return rows

def flatten(model):
    return np.concatenate([p.detach().cpu().numpy().ravel() for p in model.parameters()])

def directions(rows):
    n=rows[-1]["stop"]; out=[]
    for row in rows:
        v=np.zeros(n); block=np.sin(np.arange(row["stop"]-row["start"])+1.)
        v[row["start"]:row["stop"]]=block/np.linalg.norm(block)
        out.append((row["name"],v))
    for name,v in (("dense_sin",np.sin(np.arange(n)+1.)),("dense_cos",np.cos(np.arange(n)+1.))):
        out.append((name,v/np.linalg.norm(v)))
    return out

def tables(theta,rows):
    state={}; adapter={"drive":{},"delta":{}}
    for r in rows:
        name=r["name"]; v=theta[r["start"]:r["stop"]].reshape(r["shape"])
        if name.startswith("base."): state[name[5:]]=v
        else:
            group,key=name.split(".",1); adapter[group][key]=v
    return state,adapter

def initial_train(model,xs):
    # New training semantics only: frozen file and old no_grad stay unchanged.
    z,s,y,c=model.base.initial(xs)
    return [v.clone() for v in z],[tuple(v.clone() for v in t) for t in s],y,c,[v.clone() for v in z]

def schedule(policies,children,depth):
    active=[set() for _ in depth]; terminal=[set() for _ in depth]
    def walk(n,r,p):
        active[n].add(r); a=int(p[n,r])
        if a<0 or depth[n]==2: terminal[n].add(r); return
        for child in children[n,a]: walk(int(child),r,p)
    for p in policies:
        for r in range(p.shape[1]): walk(0,r,p)
    return [np.asarray(sorted(v),dtype="int64") for v in active],[np.asarray(sorted(v),dtype="int64") for v in terminal]

class LinearLedger:
    def __init__(self,model):
        self.forward=self.backward=self.forward_calls=self.backward_calls=0
        self.handles=[]
        for m in model.modules():
            if isinstance(m,torch.nn.Linear):
                self.handles.extend((m.register_forward_hook(self.fwd),m.register_full_backward_hook(self.bwd)))
    def fwd(self,m,inputs,out):
        self.forward+=out.numel()//m.out_features*m.in_features*m.out_features
        self.forward_calls+=1
    def bwd(self,m,gin,gout):
        if gout[0] is None: return
        k=gout[0].numel()//m.out_features*m.in_features*m.out_features
        self.backward+=k*(int(gin[0] is not None)+int(m.weight.requires_grad))
        self.backward_calls+=1
    def snapshot(self):
        return dict(forward_linear_macs=self.forward,backward_linear_macs=self.backward,
                    forward_calls=self.forward_calls,backward_calls=self.backward_calls)
    def remove(self):
        for h in self.handles: h.remove()

class Boundaries:
    def __init__(self): self.rows=[]; self.diagnostic_linear_macs=0
    def add(self,d,mu,sigma,dt):
        d,mu,sigma=map(lambda x:np.asarray(x,dtype="float64"),(d,mu,sigma))
        safe=np.where(d>0,d,1.); scale=sigma*math.sqrt(dt)
        z,rz=(mu*dt-safe)/scale,(-mu*dt-safe)/scale
        ilog=np.where(rz<=0,-math.log(2.)-.5*z*z+np.log(erfcx(np.maximum(-rz/math.sqrt(2.),0.))),
                      2*mu*safe/(sigma*sigma)+log_ndtr(rz))
        raw=np.logaddexp(log_ndtr(z),ilog)
        self.rows.append((d.copy(),raw.copy(),rz.copy()))
    def summary(self):
        if not self.rows: return dict(calls=0,entries=0,genuine_boundary_entries=0)
        d,raw,rz=[np.concatenate([r[j].ravel() for r in self.rows]) for j in range(3)]
        return dict(calls=len(self.rows),entries=len(d),minimum_abs_d=float(np.abs(d).min()),
            minimum_abs_logcdf_before_clamp=float(np.abs(raw).min()),
            minimum_abs_rz=float(np.abs(rz).min()),nonpositive_d=int((d<=0).sum()),
            logcdf_clamped=int((raw>=0).sum()),rz_positive=int((rz>0).sum()),
            genuine_boundary_entries=int((d==0).sum()+(raw==0).sum()))
    def compare(self,other):
        if len(self.rows)!=len(other.rows): raise AssertionError("boundary call schedule changed")
        genuine=equivalent=0
        for a,b in zip(self.rows,other.rows):
            if any(x.shape!=y.shape for x,y in zip(a,b)): raise AssertionError("boundary shape changed")
            genuine+=int(np.count_nonzero((a[0]>0)!=(b[0]>0)))
            genuine+=int(np.count_nonzero((a[1]>=0)!=(b[1]>=0)))
            equivalent+=int(np.count_nonzero((a[2]<=0)!=(b[2]<=0)))
        return dict(genuine_branch_crossings=genuine,equivalent_rz_switch_crossings=equivalent)

class ObservedNumpy(FrozenForward):
    def __init__(self,state,adapter,mode,arm):
        super().__init__(state,adapter,mode,arm); self.boundaries=Boundaries()
    def core(self,x,state):
        if self.mode=="hepta":
            c,v,a,e=state; s=self.s; centered=x-x.mean(1,keepdims=True)
            signal=centered/np.sqrt((centered*centered).mean(1,keepdims=True)+1e-5)
            signal=signal*s["core.norm.weight"]+s["core.norm.bias"]
            affine=lambda xx,key:xx@s[key+".weight"].T+s.get(key+".bias",0.)
            recovery,regen=np.split(expit(affine(np.concatenate([signal,c],1),"core.gates")),2,1)
            sp=lambda key:np.logaddexp(0.,s["core."+key])
            mu=s["core.bias"]+np.tanh(affine(signal,"core.drift"))-sp("recovery")*recovery*v+sp("regeneration")*regen*e-a
            self.boundaries.add(sp("boundary")+1e-4-v,mu,sp("diffusion")+1e-4,.5)
            self.boundaries.diagnostic_linear_macs+=len(x)*(144+576)
        return super().core(x,state)

def torch_tree(model,base,residual,runner,data,nodes,active,terminal,train=False):
    xs=[torch.from_numpy(data[f"observation_{m}"].astype("float32").astype("float64")) for m in range(4)]
    target=[torch.from_numpy(data[f"templates_{m}"]) for m in range(4)]
    vectors=data["directions"].astype("float32"); states={}; utility={}
    observer=Boundaries(); original_passage=base.passage
    def monitored(d,mu,sig,dt):
        with torch.no_grad():
            safe=torch.where(d>0,d,torch.ones_like(d)); scale=sig*math.sqrt(dt)
            z,rz=(mu*dt-safe)/scale,(-mu*dt-safe)/scale
            mills=-math.log(2.)-.5*z.square()+torch.special.erfcx((-rz/math.sqrt(2.)).clamp_min(0)).log()
            direct=2*mu*safe/sig.square()+torch.special.log_ndtr(rz)
            raw=torch.logaddexp(torch.special.log_ndtr(z),torch.where(rz<=0,mills,direct))
            observer.rows.append(tuple(v.detach().cpu().numpy().copy() for v in (d,raw,rz)))
        return original_passage(d,mu,sig,dt)
    base.passage=monitored
    try:
        states[0]=initial_train(model,xs) if train else model.initial(xs)
        for node,row in enumerate(nodes):
            if not len(active[node]): continue
            if node:
                parent=row["parent"]; idx=torch.from_numpy(np.searchsorted(active[parent],active[node]))
                state=residual.take(states[parent],idx)
                noise=torch.from_numpy((np.float32(row["sign"]*.2)*vectors[row["action"]]).astype("float64"))
                states[node]=runner.transition(model,state,row["action"],noise)
            if len(terminal[node]):
                idx=torch.from_numpy(np.searchsorted(active[node],terminal[node]))
                pred=[v[idx] for v in states[node][2]]; n=len(idx); h=len(target[0])
                yy=[v.repeat_interleave(h,0) for v in pred]; tt=[v.repeat(n,1) for v in target]
                utility[node]=base.utility(yy,tt).reshape(n,h)
    finally: base.passage=original_passage
    return states,utility,observer

def numpy_tree(theta,rows,mode,arm,data,nodes,active,terminal,split):
    state,adapter=tables(theta,rows); model=ObservedNumpy(state,adapter,mode,arm)
    xs=[data[f"observation_{m}"].astype("float32").astype("float64") for m in range(4)]
    target=[data[f"templates_{m}"] for m in range(4)]
    vectors=data["directions"].astype("float32"); states={0:model.initial(xs)}
    u=np.zeros((len(nodes),len(xs[0]),len(target[0])))
    head_theta=np.concatenate([state[f"heads.{m}.2."+kind].ravel() for m in range(4) for kind in ("weight","bias")])
    head_macs=0
    for node,row in enumerate(nodes):
        if not len(active[node]): continue
        if node:
            parent=row["parent"]; idx=np.searchsorted(active[parent],active[node]); old=states[parent]
            sub=([x[idx] for x in old[0]],[tuple(x[idx] for x in c) for c in old[1]],[x[idx] for x in old[2]])
            noise=(np.float32(row["sign"]*.2)*vectors[row["action"]]).astype("float64")
            states[node]=model.advance(sub,row["action"],noise)
        if len(terminal[node]):
            idx=np.searchsorted(active[node],terminal[node])
            z=np.stack([x[idx] for x in states[node][0]],1)
            uu,_,_=quality(head_features(z,state),head_theta,target,split)
            u[node,terminal[node]]=uu; head_macs+=len(idx)*6144
    return u,states,model.boundaries,dict(latent_linear_macs=model.linear_macs,
        terminal_head_linear_macs=head_macs,diagnostic_linear_macs=model.boundaries.diagnostic_linear_macs)

def torch_ce(x,eta,p=None):
    if p is None: p=torch.full_like(x,1/x.numel())
    if eta==0: return (x*p).sum()
    # Stable and differentiable: scalar logsumexp has no min/max policy operator.
    return -torch.logsumexp(torch.log(p)-eta*x,dim=0)/eta

def torch_roots(utility,terminal,policy,etas,posterior,children,depth,initial,costs,price):
    maps=[{int(r):i for i,r in enumerate(ids)} for ids in terminal]
    def walk(node,request):
        a=int(policy[node,request])
        if a<0 or int(depth[node])==2:
            return torch_ce(utility[node][maps[node][request]],etas[-1],torch.from_numpy(posterior[request]))
        return torch_ce(torch.stack([walk(int(c),request) for c in children[node,a]]),etas[int(depth[node])])-price*costs[a]
    return torch.stack([walk(0,r)-price*initial for r in range(len(posterior))])

def gradient(scalar,model,retain=True):
    values=torch.autograd.grad(scalar,tuple(model.parameters()),retain_graph=retain,allow_unused=True)
    flat=np.concatenate([np.zeros(p.numel()) if g is None else g.detach().cpu().numpy().ravel()
                         for p,g in zip(model.parameters(),values)])
    return flat,[name for (name,_),g in zip(model.named_parameters(),values) if g is None]

def softplus_boundary(theta,rows):
    names=("diffusion","recovery","regeneration","adaptation","decay","rate","boundary")
    x=np.concatenate([theta[r["start"]:r["stop"]] for r in rows if r["name"].split(".")[-1] in names and r["name"].startswith("base.core.")])
    return dict(minimum_threshold_distance=float(np.abs(x-20.).min()),threshold_or_above=int((x>=20.).sum()))
