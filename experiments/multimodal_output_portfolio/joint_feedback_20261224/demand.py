"""Backward solution of the paid observation problem within each neural parameter update."""
from tree_risk import (torch,np,time,nn,json,hashlib,SEEDS,DIGEST,PUBLIC_NUMBERS,require,
                       CUTOFF,Program,STAGES,data,step,fingerprint,transform,inverse,parity)
from motion_bits import Finer

DEMAND_FITS=[(s,b,l,r)for s in SEEDS for b in ("leak","paired")
             for l in ("balanced","optimal")for r in ("constant","recursive")]
PRICES=(0,1,4,16,64,256)


class Tariff:
    def __init__(self,panel,dev):
        self.g=panel.old
        self.r=panel.tree
        c=self.g.raw[2]
        f=self.r.raw[2]
        seen=np.unique(f,return_index=True)[1]
        par=c[seen]
        require(np.array_equal(par[f],c),"gate")
        a=np.zeros((len(par),self.g.width[2]),np.float64)
        a[np.arange(len(par)),par]=self.r.count[2]/self.g.count[2][par]
        self.pool=torch.as_tensor(a,device=dev)
        self.fee=torch.tensor(PRICES,dtype=torch.float32,device=dev)[:,None,None]/256.
        j=torch.arange(len(DEMAND_FITS),device=dev)
        self.opt=(j%4>=2)[:,None]
        self.rec=(j%2==1)[:,None]

    def b(self,x):
        return torch.where(self.rec,x,.45)

    def tail(self,g,y,fees):
        b=self.b(g.level[:,3])
        z=transform(y[...,3]-fees,b)@g.reduce[3].to(y)
        v=inverse(z,self.b(g.coeff[3]))
        u=transform(y[...,2]-fees,self.b(g.level[:,2]))@g.reduce[2].to(y)
        # Each child has a single parent. Transform before averaging at that parent's rate.
        return .5*(u+transform(v,self.b(g.predecessor[2]))@g.prob[2].to(y))

    def head(self,y,j):
        g=self.g
        v=inverse(j,self.b(g.coeff[2]))
        for t in (1,0):
            z=transform(y[...,t],self.b(g.level[:,t]))@g.reduce[t].to(y)
            term=transform(v,self.b(g.predecessor[t]))@g.prob[t].to(y)
            v=inverse((z+(3.-t)*term)/(4.-t),self.b(g.coeff[t]))
        outer=transform(v,.45)@g.root.to(y)
        return inverse(outer.mean(0),.45),inverse(outer,.45)

    def evaluate(self,blank,fine):
        blank,fine=blank.double(),fine.double()
        no=self.tail(self.g,blank,0.)
        mask,pass_on=self.tail(self.r,torch.stack((blank,fine))[:,None],self.fee.to(fine))
        send=pass_on>=mask
        bought=torch.where(send,pass_on,mask)@self.pool.to(fine)
        pay=bought>no+1.e-13
        endogenous=torch.where(pay,bought,no)
        lottery=.5*(no+pass_on@self.pool.to(fine))
        optimal,by_fee=self.head(blank,torch.where(self.opt,endogenous,lottery))
        return optimal,by_fee,pay,send


def attach(panel):
    device=panel.features.device
    for g in (panel.old,panel.tree):
        # Keep the original neural precision, rebuild every empirical price at 64 bits.
        g.root=torch.as_tensor(g.count[0]/len(g.raw[0]),device=device)
        g.coeff=[.15+.6*b.double()for b in g.bits]
        g.level=torch.stack([a[j]for a,j in zip(g.coeff,g.groups)],1)
        for t,h in enumerate(g.raw):
            a=np.zeros((len(h),g.width[t]))
            a[np.arange(len(h)),h]=1./g.count[t][h]
            g.reduce[t]=torch.as_tensor(a,device=device)
            if t<3:
                ix=g.raw[t+1]
                b=np.zeros((g.width[t+1],g.width[t]))
                b[ix,h]=g.count[t+1][ix]/g.count[t][h]
                g.prob[t]=torch.as_tensor(b,device=device)
        g.predecessor=[]
        for t in range(3):
            loc=np.unique(g.raw[t+1],return_index=True)[1]
            g.predecessor.append(g.level[torch.as_tensor(loc,device=device),t])
    panel.tariff=Tariff(panel,device)
    return panel


class Buyer(Program):
    def __init__(self,panel,device):
        super().__init__(panel,device)
        self.blind=False

    def encode(self,x):
        if self.blind:
            x=x.clone()
            x[:,:,2,12:14]=0.
        return super().encode(x)

    def both(self,panel,rounded):
        self.blind=True
        a=self.price(panel,rounded,"on")
        self.blind=False
        b=self.price(panel,rounded,"on")
        return a,b

    def assess(self,panel):
        a,b=self.both(panel,False)
        z=panel.tariff.evaluate(a[0],b[0])
        return -z[0],z


@torch.no_grad()
def measures(net,panel,hard):
    a,b=net.both(panel,hard)
    if hard:
        require(torch.equal(a[2],b[2]) and torch.equal(a[3].sum(2),b[3].sum(2)) and
                torch.equal(a[0][:,:,:2],b[0][:,:,:2]),"prefix and production")
    score,price,pay,send=panel.tariff.evaluate(a[0].double(),b[0].double())
    require(torch.isfinite(price).all() and torch.isfinite(score).all(),"objective")
    return dict(objective=score.tolist(),price=price.tolist(),
                pay=pay.sum(-1).tolist(),send=send.sum(-1).tolist())


@torch.no_grad()
def check_paths(net,panel):
    err=parity(net,panel)
    visible=net.deliver(panel,True,"on")
    net.blind=True
    hidden=net.deliver(panel,True,"on")
    net.blind=False
    for x,y in zip(visible,hidden):
        require(torch.equal(x[:,:,:2],y[:,:,:2]),"past")
        for t in (2,3):
            g=panel.old.raw[t][panel.tree.first]
            _,ix,inv=np.unique(g,return_index=True,return_inverse=True)
            require(torch.equal(y[:,:,t],y[:,torch.as_tensor(ix[inv],device=y.device),t]),"hidden")
    return err


def study71(device,packed=PUBLIC_NUMBERS,steps=STAGES,limit=None,checkpoint=None):
    start=time.monotonic()
    cuda=device=="cuda"
    if cuda:
        require(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0),"T4")
        torch.backends.cuda.matmul.allow_tf32=False
    torch.set_num_threads(1)
    source,_=data(device,packed)
    panel=attach(Finer(source,slice(None,CUTOFF if limit is None else limit),device))
    net=Buyer(panel,device)
    before=fingerprint(net)
    require(len(set(before))==3,"starts")
    solver=torch.optim.AdamW([{"params":[x for k,x in net.named_parameters() if k not in ("actor","plan")],
                               "lr":.005},{"params":[net.plan,net.actor],"lr":.012}],foreach=False)
    history=[]
    for j in range(1,steps+1):
        x=step(net,solver,panel)
        if j in (1,8,32,96,steps):
            require(torch.isfinite(x).all(),"optimization")
            history.append(dict(step=j,losses=x.tolist(),seconds=time.monotonic()-start))
            print(j,history[-1]["seconds"],flush=True)
    final=fingerprint(net)
    out=dict(device=torch.cuda.get_device_name(0)if cuda else "cpu",actual_cuda=net.drive.is_cuda,
             torch=str(torch.__version__),steps=steps,draw=DIGEST,fits=DEMAND_FITS,trace=history,
             start=before,final=final,params=net.num,fees=PRICES,thresholds=panel.thresholds,cuts=panel.cuts)
    if checkpoint is not None:
        with open(checkpoint,"xb") as f:
            torch.save({k:v.detach().cpu() for k,v in net.state_dict().items()},f)
        with open(checkpoint,"rb") as f:
            out["checkpoint"]=hashlib.sha256(f.read()).hexdigest()
    out["train"]=dict(n=len(panel.y),nodes=panel.tree.width,coarse=panel.old.width,
                      hard=measures(net,panel,True),soft=measures(net,panel,False),prefix=check_paths(net,panel))
    out.update(seconds=time.monotonic()-start,peak=torch.cuda.max_memory_allocated() if cuda else None)
    return out


if __name__=="__main__":
    result=study71("cuda",checkpoint="weights.pt")
    with open("results.json","x") as f:
        json.dump(result,f,sort_keys=True,allow_nan=False)
