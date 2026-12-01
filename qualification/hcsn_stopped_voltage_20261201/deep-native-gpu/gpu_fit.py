"""Batched float64 estimate of two learned He-Xiong price stages on censored hits."""
import base64
import hashlib
import io
import itertools
import json
import sys
import time
from pathlib import Path
import numpy as np
import torch

FIXTURE = ""
SEEDS=(5503,5701,5869,6113)
METHODS=("direct","direct_fisher2","bp24","bp6")


class Study:
    def __init__(self,data,device):
        self.device=device
        self.T=lambda a:torch.as_tensor(a,dtype=torch.float64,device=device)
        self.c=self.T(data["cubic"]).permute(1,0,2).contiguous()
        self.base=self.T(data["base_loss"]); self.k=self.T(data["K"])
        self.bounds=self.T(data["bounds"]);self.starts=self.T(data["starts"])
        self.h=1.8/(len(data["grid"])-1)
        pat=self.T(list(itertools.product((-1,0,1),repeat=3)))
        self.free=(pat==0).double()
        self.fixed=torch.where(pat<0,self.bounds[2:,0],torch.where(pat>0,self.bounds[2:,1],0.))
        grid=np.array(list(itertools.product(np.linspace(.4,1.25,15),np.linspace(-.4,.35,21))))
        self.grid=self.T(grid); self.steps=self.T([.85/14,.75/20])
        self.stencil=self.T(list(itertools.product((-1.,0.,1.),repeat=2)))
        self.fractions=self.T([1,.5,.25,.125,.0625,.03125,0])
        self.ranges=self.bounds[:,1]-self.bounds[:,0]
        self.ix3=torch.arange(3,device=device)

    def prices(self,x,derivative=False):
        m=x.clamp(0,1.8); ix=(m/self.h).long().clamp(0,self.c.size(0)-1)
        coef=self.c[ix]
        # ix*self.h normally uses torch's default float32 when ix is integer.
        # Cast ix explicitly to double before multiplication, preserving table continuity.
        dx=(m-ix.double()*self.h).unsqueeze(-1)
        a,b,c,d=coef.unbind(-2)
        v=((a*dx+b)*dx+c)*dx+d
        act=x>0
        e=torch.where(act,v[...,0],0.); l=torch.where(act,v[...,1],self.base)
        if not derivative:return e,l
        der=(3*a*dx+2*b)*dx+c
        return e,l,torch.where(act,der[...,0],0.),torch.where(act,der[...,1],0.)

    def terminal(self,z,derivative=False):
        v=self.prices(z,derivative); d=z+.20*v[0]+.30*(self.base-v[1])
        return (d,1+.20*v[2]-.30*v[3]) if derivative else d

    def graph(self,pars,s,jac=False):
        a,t,b,we,wl=pars.reshape(-1,5).unsqueeze(-1).unbind(1)
        m=a*(s-t); v=self.prices(m,jac);e=v[0];l=v[1]-self.base
        sig=torch.sigmoid(b+we*e+wl*l);z=.04+.76*sig
        if not jac:return -self.terminal(z).unsqueeze(-1)*self.k
        d,slope=self.terminal(z,True);dh=we*v[2]+wl*v[3]
        cols=torch.stack([dh*(s-t),-a*dh,torch.ones_like(e),e,l],dim=-1)
        J=-((slope*.76*sig*(1-sig)).unsqueeze(-1)*cols).unsqueeze(-2)*self.k.reshape(1,1,2,1)
        return -d.unsqueeze(-1)*self.k,J

    def loss(self,lp,freq):
        return -(freq*lp+(1-freq)*torch.log(-torch.expm1(lp))).mean((-2,-1))

    def empirical(self,y,n):
        pp=(y+.5)/(n+1); prec=n*pp*self.k.square()/(1-pp)
        d=(-torch.log(pp)/self.k*prec).sum(-1)/prec.sum(-1)
        lo=torch.full_like(d,.0405);hi=torch.full_like(d,.7995)
        for _ in range(40):
            mid=(lo+hi)/2;below=self.terminal(mid)<d
            lo=torch.where(below,mid,lo);hi=torch.where(below,hi,mid)
        z=(lo+hi)/2; _,slope=self.terminal(z,True)
        weight=prec.sum(-1)*(slope*(z-.04)*(.8-z)/.76).square()
        return torch.log((z-.04)/(.80-z)),torch.sqrt(weight/weight.mean())

    def profiles(self,pairs,s,target,w):
        a,t=pairs.unsqueeze(-1).unbind(1)
        e,l=self.prices(a*(s-t));X=torch.stack([torch.ones_like(e),e,l-self.base],dim=-1)*w[:,None]
        Y=w*target
        A=X.transpose(-2,-1)@X
        q=(X.transpose(-2,-1)@Y).unsqueeze(1)
        free=self.free; fixed=self.fixed
        M=A[:,None,:,:]*free[None,:,:,None]*free[None,:,None,:]+torch.diag_embed(1-free)
        rhs=free*(q-(A@fixed.T).transpose(-2,-1))
        a,b,c=M[...,0,:].unbind(-1);d,e=M[...,1,1:].unbind(-1);f=M[...,2,2]
        d00=d*f-e*e;d01=c*e-b*f;d02=b*e-c*d;d11=a*f-c*c;d12=b*c-a*e;d22=a*d-b*b
        det=a*d00+b*d01+c*d02
        u,v,h=rhs.unbind(-1)
        coef=torch.stack([d00*u+d01*v+d02*h,d01*u+d11*v+d12*h,d02*u+d12*v+d22*h],dim=-1)/det.clamp_min(1e-18)[...,None]+fixed
        valid=(det>1e-17)&(coef>=self.bounds[2:,0]-1e-9).all(-1)&(coef<=self.bounds[2:,1]+1e-9).all(-1)
        cost=Y.square().sum()-2*(coef*q).sum(-1)+(coef*(coef@A)).sum(-1)
        cost=torch.where(valid,cost,torch.inf);idx=cost.argmin(-1)
        rows=torch.arange(len(pairs),device=self.device)
        return cost[rows,idx], torch.cat([pairs,coef[rows,idx]],dim=-1)

    def search(self,s,target,w):
        cost,coefs=self.profiles(self.grid,s,target,w)
        starts=[]
        for _ in range(3):
            i=cost.argmin().reshape(1); p=coefs.index_select(0,i)
            starts.append(p); close=(((self.grid-p[:,:2])/self.ranges[:2]).square().sum(-1)<=.01)
            cost=torch.where(close,torch.inf,cost)
        pars=torch.cat(starts)
        for level in range(1,8):
            pairs=(pars[:,None,:2]+self.stencil*self.steps/(2**level)).reshape(-1,2)
            pairs=pairs.clamp(self.bounds[:2,0],self.bounds[:2,1])
            cost,coefs=self.profiles(pairs,s,target,w)
            cost=cost.reshape(3,9);i=cost.argmin(-1)
            pars=coefs.reshape(3,9,5)[self.ix3,i]
        return pars.index_select(0,cost.min(-1).values.argmin().reshape(1))[0]

    def direct(self,s,y,n,rounds):
        target,w=self.empirical(y,n);par=self.search(s,target,w)
        for _ in range(rounds):
            a,t,b,we,wl=par; e,l=self.prices(a*(s-t));eta=b+we*e+wl*(l-self.base)
            sig=torch.sigmoid(eta); z=.04+.76*sig; d,slope=self.terminal(z,True)
            lp=-d[:,None]*self.k; p=torch.exp(lp);surv=-torch.expm1(lp)
            dl=-(.76*sig*(1-sig)*slope)[:,None]*self.k
            score=((y-n*p)*dl/surv).sum(-1);information=(n*p*dl.square()/surv).sum(-1)
            proposal=self.search(s,eta+score/information,torch.sqrt(information/information.mean()))
            candidates=par+self.fractions[:,None]*(proposal-par)
            obj=self.loss(self.graph(candidates,s),y/n)
            par=candidates.index_select(0,obj.argmin().reshape(1))[0]
        return par

    def bp(self,s,y,n,iterations):
        freq=y/n; pars=self.starts; damp=torch.full_like(pars[:,:1],1e-4)
        for _ in range(iterations):
            pars=pars.detach().requires_grad_(True)
            loss=self.loss(self.graph(pars,s),freq)
            g,=torch.autograd.grad(loss.sum(),pars)
            pars=pars.detach()
            lp,J=self.graph(pars,s,True)
            ratio=torch.exp(lp)/(-torch.expm1(lp))
            J=J.flatten(1,2)
            H=(J.transpose(1,2)@(ratio.flatten(1,2).unsqueeze(-1)*J))/J.shape[1]
            free=~(((pars<=self.bounds[:,0]+1e-10)&(g>0))|((pars>=self.bounds[:,1]-1e-10)&(g<0)))
            pre=H.diagonal(dim1=-2,dim2=-1).clamp_min(1e-7)
            M=H*free[:,:,None]*free[:,None,:]+torch.diag_embed((~free).double()+damp*pre+1e-10)
            step=torch.linalg.solve_ex(M,(g*free).unsqueeze(-1),check_errors=False).result.squeeze(-1)
            diag=g*free/pre
            dirs=torch.stack([step,diag],dim=1)
            cand=(pars[:,None,None,:]-dirs[:,:,None,:]*self.fractions[None,None,:,None]).clamp(self.bounds[:,0],self.bounds[:,1])
            vals=self.loss(self.graph(cand,s),freq).reshape(len(pars),-1)
            mi=vals.argmin(-1);pars=cand.reshape(len(pars),-1,5)[self.ix3,mi]
            improved=vals.amin(-1)<loss.detach()-1e-13
            damp=torch.where(improved[:,None],(damp*.5).clamp_min(1e-7),(damp*4).clamp_max(1))
        return pars.index_select(0,self.loss(self.graph(pars,s),freq).argmin().reshape(1))[0]

    def fit(self,method,s,y,n):
        if method.startswith("bp"):return self.bp(s,y,n,int(method[2:]))
        return self.direct(s,y,n,2 if method=="direct_fisher2" else 0)


def execute(device,data):
    sync=torch.cuda.synchronize if device=="cuda" else lambda:None
    sync(); begin=time.perf_counter(); study=Study(data,device);sync()
    common=time.perf_counter()-begin
    def array(x):return x.detach().cpu().numpy()
    vals=study.prices(study.T(data["probe"]),True); exact=np.array(data["probe_truth"])
    errors=np.max(np.abs(np.stack([array(v) for v in vals],axis=-1)-exact),axis=0)
    gauge=study.T(np.arange(128.).reshape(8,16));sentinel=float(array((gauge@gauge.T).sum()))
    assert sentinel==4150784 and np.all(errors<[5e-7,5e-7,5e-5,5e-5])
    warm={}
    for method in METHODS:
        sync();start=time.perf_counter()
        array(study.fit(method,study.T(data["S"]),study.T(np.full((49,2),14.)),32))
        sync();warm[method]=time.perf_counter()-start
    results={}
    for si,seed in enumerate(SEEDS):
        for ni,n in enumerate((32,2048)):
            key=f"{seed}_{n}"; y=data[key+"_y"];out={};order=list(METHODS)
            shift=(si+2*ni)%len(order);order=order[shift:]+order[:shift]
            for method in order:
                sync();start=time.perf_counter()
                pars=array(study.fit(method,study.T(data["S"]),study.T(y),n))
                sync();elapsed=time.perf_counter()-start
                start=time.perf_counter()
                lp=array(study.graph(study.T(pars),study.T(data[key+"_test"])))[0]
                lp0=data[key+"_lph"];q=np.exp(lp0); held=data[key+"_held"]/256
                def ce(q):return float(-np.mean(q*lp+(1-q)*np.log(-np.expm1(lp))))
                out[method]=dict(theta=pars.tolist(),fit_seconds=elapsed,held_ce=ce(q),held_nll=ce(held),prob_rmse=float(np.sqrt(np.mean((q-np.exp(lp))**2))),held_scoring_seconds=time.perf_counter()-start)
            results[key]=dict(order=order,methods=out,train_sha=hashlib.sha256(y.astype("<i8").tobytes()).hexdigest(),held_sha=hashlib.sha256(data[key+"_held"].astype("<i8").tobytes()).hexdigest())
    return dict(methods=list(METHODS),common_device_table_seconds=common,independent_warm_seconds=warm,compile_seconds=0,maximum_absolute_native_price_derivative_errors=errors.tolist(),sentinel=sentinel,rows=results)


if __name__=="__main__":
    local="--local-output" in sys.argv
    device="cpu" if "--cpu" in sys.argv else "cuda"
    if device=="cpu":torch.set_num_threads(1)
    before=time.perf_counter()
    if device=="cuda":
        assert torch.cuda.is_available()
        torch.ones(1,device=device);torch.cuda.synchronize()
        name=torch.cuda.get_device_name(0)
        if not local:assert "T4" in name,name
    else:name="CPU numerical preflight"
    init=time.perf_counter()-before
    packed=base64.b85decode(FIXTURE) if FIXTURE else Path(__file__).with_name("fixture.npz").read_bytes()
    fixture=np.load(io.BytesIO(packed))
    result=execute(device,fixture);result.update(device=name,torch=str(torch.__version__),cuda=torch.version.cuda,hip=torch.version.hip,cold_device_seconds=init,fixture_sha256=hashlib.sha256(packed).hexdigest(),dtype="float64")
    out=Path(sys.argv[sys.argv.index("--local-output")+1]) if local else Path("result.json")
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(result=str(out),device=name,rows=len(result["rows"]),sha=hashlib.sha256(out.read_bytes()).hexdigest())))
