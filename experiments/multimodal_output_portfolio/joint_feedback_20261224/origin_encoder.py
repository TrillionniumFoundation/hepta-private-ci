"""An initial output encoder separate from the trading filtration."""
from late import (Late,torch,nn,np,SEEDS,DIGEST,PUBLIC_NUMBERS,require,CUTOFF,STAGES,PRICES,
                  time,data,attach,Finer,fingerprint,step,measures,check_paths,hashlib,json)

ORIGIN_FITS = [(s,b,x,r) for s in SEEDS for b in ("leak","paired")
               for x in ("learned","equivariant") for r in ("constant","recursive")]


def wire(panel,source,sl):
    x=source[-1][:CUTOFF,0].double()
    y=source[4][:CUTOFF].double()
    mean=x.mean(0)
    a=x-mean
    cov=(a*(y-y.mean(0))).sum(0)
    var=a.square().sum(0)
    require((var>0).all(),"encoder variance")
    panel.encoder=source[-1][sl,0].contiguous()
    panel.origin_mean=mean.float()
    panel.ols=(cov/var).float()
    return panel


class Origin(Late):
    def __init__(self,panel,device):
        super().__init__(panel,device)
        self.bias0=nn.Parameter(torch.zeros(self.size,3,device=device))
        initial=(.5*panel.ols.clamp(-1.99,1.99)).atanh()
        self.slope0=nn.Parameter(initial.repeat(self.size,1))
        self.num=sum(p[0].numel() for p in self.parameters())
        self.bypass=False

    def protect(self):
        return self.pick<0

    def coefficient(self):
        return torch.where((self.pick%4<2)[:,None],2.*self.slope0.tanh(),1.)

    def initial(self,panel):
        m=panel.start
        if self.bypass:
            return m.expand(self.size,len(panel.encoder),3)
        a=self.bias0.tanh()*self.scale[1:].sqrt()
        raw=panel.encoder-panel.origin_mean
        return (m+a[:,None]+self.coefficient()[:,None]*raw[None]).clamp(0.,1.)

    def path(self,panel,qty,physical):
        # Shift proposals by the encoder displacement. The inventory remains in the old book.
        start=self.initial(panel)[:,:,None]
        offset=physical-panel.start
        proposal=physical.index_select(1,panel.tree.groups[-1]) if self.bypass else (start+offset.index_select(1,panel.tree.groups[-1])).clamp(0.,1.)
        return start+(qty[...,1:]*(proposal-start)).cumsum(2)

    def price(self,panel,rounded=False,control="on"):
        buy,z,physical=self.deliver(panel,rounded,control)
        idx=panel.tree.groups[-1]
        label=panel.labels
        color=z[...,:4].unsqueeze(2)
        offer=color.masked_fill(panel.command[None,:,:,None]==0.,-torch.inf).softmax(-1)
        mass=(offer.index_select(1,idx)*label[None,:,None,None,:4]).sum(-1)
        for l,r in ((4,8),(8,33),(33,43)):
            prob=(z[...,l:r].softmax(-1).index_select(1,idx)*label[None,:,None,l:r]).sum(-1)
            mass=mass*prob.unsqueeze(-2)
        qty=buy.index_select(1,idx)
        text=panel.base+(63./64.)*((mass-panel.base[None,:,:,None])*qty[...,0].unsqueeze(2)*self.tri).sum(-1)
        path=self.path(panel,qty,physical)
        err=torch.cat((-text.log().unsqueeze(-1),(path-panel.y[None,:,None]).square()),-1)/self.scale
        fee=((qty*self.prices).sum(-1).cumsum(-1)/16.+self.fee)/256.
        out=1.-err.sum(-1)/8.-err.amax(-1)/2.-fee
        return out,err,fee,qty


@torch.no_grad()
def origin_check(net,p):
    z=net.initial(p)
    require(z.shape==(net.size,len(p.y),3) and z.min()>=0 and z.max()<=1.,"initial")
    err=check_paths(net,p)
    for action in ("on","off"):
        bought,_,physical=net.deliver(p,True,action)
        qty=bought.index_select(1,p.tree.groups[-1])
        actual=net.path(p,qty,physical)
        require(actual.min()>=-2.e-7 and actual.max()<=1.+2.e-7,"feasible")
        x=p.encoder
        try:
            p.encoder=1.-x
            other=net.deliver(p,True,action)
            require(torch.equal(other[0],bought) and torch.equal(physical,other[2]),"controller blind")
        finally:
            p.encoder=x
    return err


def origin_solver(net):
    return torch.optim.AdamW([{"params":[p for k,p in net.named_parameters() if k not in ("actor","plan")],
                               "lr":.005},{"params":[net.plan,net.actor],"lr":.012}],foreach=False)


def study77(device,packed=PUBLIC_NUMBERS,steps=STAGES,limit=None,checkpoint=None):
    start=time.monotonic()
    gpu=device=="cuda"
    if gpu:
        require(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0),"T4")
        torch.backends.cuda.matmul.allow_tf32=False
    torch.set_num_threads(1)
    source,_=data(device,packed)
    sl=slice(None,CUTOFF if limit is None else limit)
    p=wire(attach(Finer(source,sl,device)),source,sl)
    net=Origin(p,device)
    before=fingerprint(net)
    require(len(set(before))==3 and not p.tariff.opt.any(),"design")
    solver=origin_solver(net)
    history=[]
    for j in range(1,steps+1):
        u=step(net,solver,p)
        if j in (1,8,32,96,steps):
            g=net.slope0.grad
            require((g[net.pick%4>=2]==0.).all() and u.isfinite().all(),"gradient mask")
            history.append(dict(step=j,losses=u.tolist(),signal=float(g.norm())))
    require(net.passes==steps,"one pass")
    out=dict(fits=ORIGIN_FITS,device=torch.cuda.get_device_name(0) if gpu else "cpu",
             actual_cuda=net.drive.is_cuda,torch=str(torch.__version__),draw=DIGEST,
             passes=net.passes,steps=steps,params=net.num,trace=history,start=before,
             final=fingerprint(net),cuts=p.cuts,thresholds=p.thresholds,fees=PRICES,
             encoder_mean=p.origin_mean.tolist(),ols=p.ols.tolist(),scale=p.scale.tolist(),
             slope=net.coefficient().tolist(),bias=net.bias0.tanh().tolist())
    if checkpoint is not None:
        with open(checkpoint,"xb") as f:
            torch.save({k:v.detach().cpu() for k,v in net.state_dict().items()},f)
        with open(checkpoint,"rb") as f:
            out["checkpoint"]=hashlib.sha256(f.read()).hexdigest()
    out["train"]=dict(n=len(p.y),nodes=p.tree.width,coarse=p.old.width,prefix=origin_check(net,p),
                      soft=measures(net,p,False),hard=measures(net,p,True))
    out.update(seconds=time.monotonic()-start,peak=torch.cuda.max_memory_allocated() if gpu else None)
    return out


if __name__=="__main__":
    result=study77("cuda",checkpoint="weights.pt")
    with open("results.json","x")as f:
        json.dump(result,f,sort_keys=True,allow_nan=False)
