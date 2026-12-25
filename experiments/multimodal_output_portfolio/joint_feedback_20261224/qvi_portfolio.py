"""The HCSNQ001 state evolution and scalar recurrent control share the complete output contract."""
from origin_encoder import (Origin,torch,nn,np,SEEDS,DIGEST,PUBLIC_NUMBERS,require,CUTOFF,STAGES,PRICES,
                  time,data,attach,Finer,fingerprint,step,measures,check_paths,hashlib,json,wire,origin_solver)
from qvi_tensor import Law

QVI_FITS=[(s,b,a,r)for s in SEEDS for b in ("scalar","law")
          for a in ("default","input") for r in ("constant","recursive")]


def scalar_law(p,x,a):
    # Same parameter slices, only the two phase observations use scalar responses.
    u=torch.cat((x[:,:,0],torch.ones_like(x[:,:,0,:1])),2)
    b=-.45+.4*(p[:,None,68:76]+u@a.reshape(-1,8,6).transpose(1,2)).sigmoid()
    gain=torch.logaddexp(p[:,28:44],torch.zeros_like(p[:,28:44])).reshape(-1,1,8,2)
    rows=[]
    total=0.
    for t,v in enumerate(x.unbind(2)):
        for _ in range(4):
            s=5.*(b+.45)-1.
            d=p[:,None,20:28]-(-s).sigmoid()*gain[...,0]+s.sigmoid()*gain[...,1]+s*p[:,None,44:52]
            d=d+torch.cat((v@p[:,:20].reshape(-1,4,5).transpose(1,2),
                       s[:,:,:4]@p[:,52:68].reshape(-1,4,4).transpose(1,2)),-1)
            b=b+.0125*(1.5*(-.45+.4*d.sigmoid()-b))
            f=5.*(b[:,:,4:]+.45)-1.
            total=total+f
        rows.append(torch.cat((total/(4*(t+1)),f),-1))
    return torch.stack(rows,2)


class Population(Origin):
    def __init__(self,panel,device):
        super().__init__(panel,device)
        for name in ("mix","bias","rate"):
            delattr(self,name)
        self.drive=nn.Parameter(self.drive[:,:,:5].detach().clone())
        self.read=nn.Parameter(self.read[:,:8].detach().clone())
        par=np.stack([g.normal(0.,.35,size=76)for g in self.rng]).repeat(8,0)
        self.body=nn.Parameter(torch.tensor(par,device=device,dtype=torch.float64))
        self.adapter=nn.Parameter(self.body.new_zeros((24,48)))
        self.num=sum(q[0].numel()for q in self.parameters())
        self.disable=False
        old=panel.old.raw[-1][panel.tree.first]
        _,first,back=np.unique(old,return_index=True,return_inverse=True)
        self.positions=torch.as_tensor(first,device=device)
        self.expand=torch.as_tensor(back,device=device)
        self.split=None

    def coefficient(self):
        return 2.*self.slope0.tanh()

    def indices(self):
        if self.split is None:
            full=(self.pick%8)>=4
            self.split=[torch.nonzero(flag,as_tuple=True)[0] for flag in (~full,full)]
        return self.split

    def initialize(self,x):
        x=x.index_select(1,self.positions).clone()
        x[:,:,2,12:14]=0.
        raw=torch.bmm(x.flatten(1,2),self.drive).reshape(self.size,-1,4,5)
        weight=(self.pick%4>=2)[:,None]
        a=self.adapter*(weight if not self.disable else torch.zeros_like(weight))
        return raw.tanh().double(),a

    def encode(self,x):
        self.passes+=1
        x,a=self.initialize(x)
        current=[]
        for law,i in enumerate(self.indices()):
            if not len(i):
                continue
            p,u,v=[t.index_select(0,i)for t in (self.body,x,a)]
            current.append(Law(p).solve(u,v) if law else scalar_law(p,u,v))
        mixed=torch.cat(current,0)
        order=torch.argsort(torch.cat(self.indices()))
        return mixed.index_select(0,order).float().index_select(1,self.expand)


@torch.no_grad()
def check_population(net,p):
    gap=check_paths(net,p)
    x=p.features[None].expand(net.size,-1,-1,-1)
    z,a=net.initialize(x)
    altered=x.clone()
    altered[:,:,2,12:14]*=-1.
    require(torch.equal(net.initialize(altered)[0],z),"coarse filtration")
    before=net.deliver(p,True,"on")
    raw=p.encoder
    try:
        p.encoder=1.-raw
        after=net.deliver(p,True,"on")
        require(all(torch.equal(x,y) for x,y in zip(before,after)),"hidden initial values")
    finally:
        p.encoder=raw
    selected=net.pick%4<2
    require(not a[selected].count_nonzero(),"boundary control")
    try:
        net.disable=True
        after=net.deliver(p,True,"on")
        require(all(torch.equal(x[selected],y[selected])for x,y in zip(before,after)),"ablation")
    finally:
        net.disable=False
    return gap


def study82(device,packed=PUBLIC_NUMBERS,steps=STAGES,limit=None,checkpoint=None):
    t=time.monotonic()
    gpu=device=="cuda"
    if gpu:
        require(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0),"T4")
        torch.backends.cuda.matmul.allow_tf32=False
    torch.set_num_threads(1)
    source,_=data(device,packed)
    sl=slice(0,CUTOFF if limit is None else limit)
    p=wire(attach(Finer(source,sl,device)),source,sl)
    net=Population(p,device)
    solver=origin_solver(net)
    history=[]
    initial=fingerprint(net)
    require(len(set(initial))==3 and not p.tariff.opt.any(),"design")
    for j in range(1,steps+1):
        u=step(net,solver,p)
        if j in (1,8,32,96,steps):
            v=net.adapter.grad
            require(u.isfinite().all() and not v[net.pick%4<2].count_nonzero() and
                    v[net.pick%4>=2].norm(dim=1).min()>0.,"gradient")
            history.append(dict(step=j,losses=u.tolist(),signal=float(v.norm())))
            print(j,round(time.monotonic()-t,3),flush=True)
    require(net.passes==steps,"shared pass")
    result=dict(fits=QVI_FITS,device=torch.cuda.get_device_name(0)if gpu else "cpu",
            actual_cuda=net.body.is_cuda,torch=str(torch.__version__),draw=DIGEST,trace=history,
            steps=steps,params=net.num,passes=net.passes,start=initial,final=fingerprint(net),scale=p.scale.tolist(),
            thresholds=p.thresholds,cuts=p.cuts,fees=PRICES,adapter=net.adapter.detach().norm(dim=1).tolist())
    if checkpoint is not None:
        with open(checkpoint,"xb")as f:
            torch.save({k:v.detach().cpu()for k,v in net.state_dict().items()},f)
        with open(checkpoint,"rb")as f:
            result["checkpoint"]=hashlib.sha256(f.read()).hexdigest()
    result["train"]=dict(n=len(p.y),nodes=p.tree.width,coarse=p.old.width,prefix=check_population(net,p),
                         soft=measures(net,p,False),hard=measures(net,p,True))
    result.update(seconds=time.monotonic()-t,peak=torch.cuda.max_memory_allocated() if gpu else None)
    return result


if __name__=="__main__":
    result=study82("cuda",checkpoint="weights.pt")
    with open("results.json","x")as f:
        json.dump(result,f,sort_keys=True,allow_nan=False)
