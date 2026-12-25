"""Fund only new delivery with private prefix innovations. The gain never changes an earlier trade."""
from origin_encoder import (Origin,torch,nn,np,SEEDS,DIGEST,PUBLIC_NUMBERS,require,CUTOFF,STAGES,PRICES,
                  time,data,attach,Finer,fingerprint,step,measures,check_paths,hashlib,json,wire,origin_solver)


STREAM_FITS=[(s,b,g,r) for s in SEEDS for b in ("leak","paired")
             for g in ("fixed","stream") for r in ("constant","recursive")]


def project(p,source,sl):
    wire(p,source,sl)
    raw=source[-1].flatten(1).double()
    y=source[4][:CUTOFF].double()
    center=y.mean(0)
    all_rows=[]
    check=[]
    for j in range(4):
        # Exclude motion at time two forever, not just before its order.
        columns=[h for h in range(3*j+3) if h!=8]
        x=raw[:,columns]
        m=x[:CUTOFF].mean(0)
        sd=x[:CUTOFF].std(0,unbiased=False)
        require((sd>0.).all(),"signal scale")
        a=(x-m)/sd
        train=a[:CUTOFF]
        gram=(train.T@train)/CUTOFF+.001*torch.eye(len(columns),dtype=a.dtype,device=a.device)
        rhs=(train.T@(y-center))/CUTOFF
        coefficient=torch.linalg.solve(gram,rhs)
        check.append(float(abs(gram@coefficient-rhs).max()))
        all_rows.append((center+a[sl]@coefficient).float())
    require(max(check)<1.e-10,"prefix ridge")
    p.ridge=torch.stack(all_rows,1)
    p.innovation=p.ridge[:,1:]-p.ridge[:,:1]
    p.residual=max(check)
    return p


class Stream(Origin):
    def __init__(self,panel,device):
        super().__init__(panel,device)
        self.gain=nn.Parameter(torch.full((self.size,3,3),.5,device=device).atanh())
        self.num=sum(p[0].numel() for p in self.parameters())
        self.erase=False

    def coefficient(self):
        return 2.*self.slope0.tanh()

    def gains(self):
        return torch.where((self.pick%4>=2)[:,None,None],2.*self.gain.tanh(),0.)

    def proposals(self,p,physical):
        start=self.initial(p)[:,:,None]
        base=start+(physical-p.start).index_select(1,p.tree.groups[-1])
        if self.erase:
            return base.clamp(0.,1.)
        late=base[:,:,1:]+self.gains()[:,None]*p.innovation
        return torch.cat((base[:,:,:1],late),2).clamp(0.,1.)

    def path(self,p,qty,physical):
        start=self.initial(p)[:,:,None]
        return start+(qty[...,1:]*(self.proposals(p,physical)-start)).cumsum(2)


@torch.no_grad()
def verify_stream(net,p):
    gap=check_paths(net,p)
    old=p.innovation
    inactive=net.pick%4<2
    passed=net.passes
    try:
        net.stored=net.coarse(p,True,"on")
        for hidden in (False,True):
            net.blind=hidden
            q,_,proposed=net.deliver(p,True,"on")
            qty=q.index_select(1,p.tree.groups[-1])
            level=net.path(p,qty,proposed)
            start=net.initial(p)[:,:,None]
            cash=1.-qty[...,1:].cumsum(2)
            other=cash*start+(qty[...,1:]*net.proposals(p,proposed)).cumsum(2)
            require(cash.min()>=0. and abs(other-level).max()<1.e-7 and
                    level.min()>=-2.e-7 and level.max()<=1.+2.e-7,"convex")
            for t in (1,2,3):
                p.innovation=old.clone()
                p.innovation[:,t-1:]=.25-old[:,t-1:]
                replacement=net.path(p,qty,proposed)
                require(torch.equal(level[:,:,:t],replacement[:,:,:t]) and
                        torch.equal(level[inactive],replacement[inactive]),"timing")
            p.innovation=old
            a=net.price(p,True,"on")
            net.erase=True
            b=net.price(p,True,"on")
            require(torch.equal(a[0][:,:,:1],b[0][:,:,:1]) and
                    torch.equal(a[0][inactive],b[0][inactive]) and
                    torch.equal(a[2],b[2]) and torch.equal(a[3],b[3]),"cost and origin")
            require(torch.equal(net.path(p,qty,proposed),Origin.path(net,p,qty,proposed)),"erased")
            net.erase=False
        require(net.passes==passed+1,"recurrent calls")
    finally:
        net.erase=net.blind=False
        net.stored=None
        p.innovation=old
    return gap


def study81(device,packed=PUBLIC_NUMBERS,steps=STAGES,limit=None,checkpoint=None):
    started=time.monotonic()
    gpu=device=="cuda"
    if gpu:
        require(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0),"T4")
        torch.backends.cuda.matmul.allow_tf32=False
    torch.set_num_threads(1)
    source,_=data(device,packed)
    sl=slice(0,CUTOFF if limit is None else limit)
    p=project(attach(Finer(source,sl,device)),source,sl)
    net=Stream(p,device)
    before=fingerprint(net)
    require(len(set(before))==3 and not p.tariff.opt.any(),"training design")
    solver=origin_solver(net)
    history=[]
    for j in range(1,steps+1):
        u=step(net,solver,p)
        if j in (1,8,32,96,steps):
            g=net.gain.grad
            require((g[net.pick%4<2]==0.).all() and u.isfinite().all(),"gradient")
            history.append(dict(step=j,losses=u.tolist(),signal=float(g.norm())))
            print(j,round(time.monotonic()-started,3),flush=True)
    require(net.passes==steps,"recurrent count")
    out=dict(fits=STREAM_FITS,device=torch.cuda.get_device_name(0) if gpu else "cpu",
             actual_cuda=net.drive.is_cuda,torch=str(torch.__version__),draw=DIGEST,
             passes=net.passes,steps=steps,params=net.num,trace=history,start=before,
             final=fingerprint(net),cuts=p.cuts,thresholds=p.thresholds,fees=PRICES,
             ridge_residual=p.residual,gains=net.gains().tolist(),scale=p.scale.tolist())
    if checkpoint is not None:
        with open(checkpoint,"xb") as f:
            torch.save({k:v.detach().cpu() for k,v in net.state_dict().items()},f)
        with open(checkpoint,"rb") as f:
            out["checkpoint"]=hashlib.sha256(f.read()).hexdigest()
    out["train"]=dict(n=len(p.y),nodes=p.tree.width,coarse=p.old.width,prefix=verify_stream(net,p),
                      soft=measures(net,p,False),hard=measures(net,p,True))
    out.update(seconds=time.monotonic()-started,peak=torch.cuda.max_memory_allocated() if gpu else None)
    return out


if __name__=="__main__":
    result=study81("cuda",checkpoint="weights.pt")
    with open("results.json","x")as f:
        json.dump(result,f,sort_keys=True,allow_nan=False)
