"""Paid movement resolution with a common recursive evaluator."""
from tree_risk import (torch,np,time,nn,json,hashlib,SEEDS,DIGEST,PUBLIC_NUMBERS,require,
    CUTOFF,Tree,Panel,Program,STAGES,NAMES,data,step,fingerprint,summarize,identities,parity)

BATCH_FITS=[(seed,body,level,criterion) for seed in SEEDS for body in ("leak","paired")
            for level in ("low","high") for criterion in ("constant","recursive")]


class Finer(Panel):
    def __init__(self,tensors,sl,device):
        super().__init__(tensors,sl,device)
        coarse=self.tree
        obs=tensors[-1][:,2,2].cpu().numpy()
        split=self.thresholds[2]
        extra=np.zeros((len(obs),2),np.float32)
        self.cuts=[]
        for half in (False,True):
            selected=(obs>split)==half
            train=selected[:CUTOFF]
            cuts=np.quantile(obs[:CUTOFF][train],[.25,.5,.75])
            self.cuts.append(cuts.tolist())
            idx=np.searchsorted(cuts,obs[selected],side="left")
            extra[selected]=np.column_stack((2.*(idx//2)-1.,2.*(idx%2)-1.))
        code=self.features[coarse.groups[-1]].cpu().numpy().copy()
        observed=np.stack([v[g].cpu().numpy() for v,g in zip(coarse.bits,coarse.groups)],1)
        require(np.array_equal(code[:,2,-1]>0,obs[sl]>split),"risk sign")
        code[:,2,12:14]=extra[sl]
        self.tree=Tree(code,observed,device)
        ix=self.tree.first
        self.features=torch.as_tensor(code[ix],device=device)
        self.command=tensors[1][sl][torch.as_tensor(ix,device=device)]
        self.old=coarse
        require(coarse.width[:2]==self.tree.width[:2] and self.tree.width[-1]<=1024,"schedule")
        for x,z in zip(self.tree.bits,self.tree.groups):
            require(((x[z]==0.)|(x[z]==1.)).all(),"risk panel")


class Extra(Program):
    def __init__(self,panel,device):
        super().__init__(panel,device)
        self.kind=1+2*(self.pick%2)
        self.fine=(self.pick%4)>=2
        self.blind=False
        require(all((u[2]=="high")==bool(self.fine[j]) and
                    (u[3]=="recursive")==bool(self.kind[j]==3) for j,u in enumerate(BATCH_FITS)),"training pair")

    def encode(self,x):
        # Only date 2 has these two additional nonzero input components.
        y=x.clone()
        bit=0. if self.blind else self.fine[:,None,None].to(y)
        y[:,:,2,12:14]=bit*x[:,:,2,12:14]
        return super().encode(y)


def compatible(net,d,fine):
    ixs=d.tree.first
    for t in range(4):
        old=d.old.raw[t][ixs]
        _,first,inv=np.unique(old,return_index=True,return_inverse=True)
        twins=torch.as_tensor(first[inv],device=net.pick.device)
        for tensor in fine:
            v=tensor[~net.fine,:,t]
            require(torch.equal(v,v.index_select(1,twins)),"coarse measurability")


@torch.no_grad()
def report(net,panel):
    tree=panel.tree
    y=net.price(panel,True)[0]
    rows,qty,cash=summarize(net,panel,"on")
    qoff,old,budget=summarize(net,panel,"off")
    require(torch.equal(qty.sum(2),old.sum(2)) and torch.equal(cash,budget),"inventory")
    fine=net.deliver(panel,True,"on")
    compatible(net,panel,fine)
    net.blind=True
    blank=net.deliver(panel,True,"on")
    hidden=summarize(net,panel,"on")[0]
    for v,u in zip(fine,blank):
        require(torch.equal(v[~net.fine],u[~net.fine]) and torch.equal(v[:,:,:2],u[:,:,:2]),
                "prior dates and unauthorized observations")
    net.blind=False
    change=(fine[0]!=blank[0]).any(-1).sum((1,2)).cpu().tolist()
    return dict(n=len(panel.y),nodes=tree.width,coarse=panel.old.width,compatible=True,
                on=rows,off=qoff,blank=hidden,changed=change,prefix=parity(net,panel))


def study69(device,packed=PUBLIC_NUMBERS,steps=STAGES,limit=None,checkpoint=None):
    start=time.monotonic()
    gpu=device=="cuda"
    if gpu:
        require(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0),"T4")
        torch.backends.cuda.matmul.allow_tf32=False
    torch.set_num_threads(1)
    source,_=data(device,packed)
    train=Finer(source,slice(0,CUTOFF if limit is None else limit),device)
    dev=Finer(source,slice(CUTOFF,None if limit is None else CUTOFF+limit),device)
    net=Extra(train,device)
    before=fingerprint(net)
    require(len(set(before))==3 and train.cuts==dev.cuts and torch.equal(train.scale,dev.scale),"fixed")
    solver=torch.optim.AdamW([{"params":[v for k,v in net.named_parameters() if k not in ("actor","plan")],
                               "lr":.005},{"params":[net.plan,net.actor],"lr":.012}],foreach=False)
    trace=[]
    for j in range(1,steps+1):
        z=step(net,solver,train)
        if j in (1,8,32,96,steps):
            require(torch.isfinite(z).all(),"loss")
            trace.append(dict(step=j,losses=z.cpu().tolist(),seconds=time.monotonic()-start))
            print("step",j,round(time.monotonic()-start,2),flush=True)
    final=fingerprint(net)
    require(len(set(final+before))==27,"distinct fits")
    out=dict(device=torch.cuda.get_device_name(0) if gpu else "cpu",torch=str(torch.__version__),
             actual_cuda=net.drive.is_cuda,labels=list(NAMES)+["cost","text","light","energy","motion",
               "buy_text","buy_light","buy_energy","buy_motion"],steps=steps,draw=DIGEST,fits=BATCH_FITS,
             trace=trace,start=before,final=final,params=net.num,scale=net.scale.cpu().tolist(),
             thresholds=train.thresholds,cuts=train.cuts)
    if checkpoint is not None:
        with open(checkpoint,"xb") as f:
            torch.save({k:v.detach().cpu() for k,v in net.state_dict().items()},f)
        with open(checkpoint,"rb") as f:
            out["checkpoint"]=hashlib.sha256(f.read()).hexdigest()
    for name,panel in (("train",train),("dev",dev)):
        out[name]=report(net,panel)
        with torch.no_grad():
            y=net.price(panel,True)[0]
        out[name]["checks"]=identities(panel,y)
    out.update(seconds=time.monotonic()-start,peak=torch.cuda.max_memory_allocated() if gpu else None)
    return out


if __name__=="__main__":
    ans=study69("cuda",checkpoint="weights.pt")
    with open("results.json","x") as f:
        json.dump(ans,f,allow_nan=False,sort_keys=True)
