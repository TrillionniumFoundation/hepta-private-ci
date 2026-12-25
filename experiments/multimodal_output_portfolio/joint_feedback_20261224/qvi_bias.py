"""Complete the crossed comparison of initial-state slopes and redundant intercepts."""
from qvi_portfolio import (Population,torch,nn,np,SEEDS,DIGEST,PUBLIC_NUMBERS,require,CUTOFF,STAGES,PRICES,
    time,data,attach,Finer,fingerprint,step,measures,hashlib,json,wire,origin_solver,check_paths,Law)

BIAS_FITS=[(s,b,a,r)for s in SEEDS for b in ("scalar","law")
           for a in ("two_constants","single_with_input") for r in ("constant","recursive")]


class Separate(Population):
    def initialize(self,x):
        z,_=super().initialize(x)
        a=self.adapter.reshape(self.size,8,6)
        slope=(self.pick%4>=2)[:,None,None]
        w=a[...,:5]*(slope & (not self.disable))
        d=a[...,5:]*(~slope)
        return z,torch.cat((w,d),-1).flatten(1)


def gradient_pair(net):
    a=net.adapter.grad.reshape(net.size,8,6)
    with_features=net.pick%4>=2
    no=~with_features
    require(not a[no,:,:5].count_nonzero() and not a[with_features,:,5].count_nonzero(),"inactive")
    require(a[with_features,:,:5].flatten(1).norm(dim=1).min()>0.,"input")
    gap=(a[no,:,5]-net.body.grad[no,68:76]).abs().max()
    require(gap<2.e-12,"tied gradient")
    return float(gap)


@torch.no_grad()
def check_bias(net,p):
    err=check_paths(net,p)
    raw=p.features[None].expand(net.size,-1,-1,-1)
    z,a=net.initialize(raw)
    full=net.pick%4>=2
    v=a.reshape(net.size,8,6)
    require(not v[~full,:,:5].count_nonzero()and not v[full,:,5].count_nonzero(),"disjoint roles")
    before=net.deliver(p,True,"on")
    try:
        net.disable=True
        after=net.deliver(p,True,"on")
        require(all(torch.equal(x[~full],y[~full])for x,y in zip(before,after)),"constant controls")
    finally:
        net.disable=False
    # A record-independent intercept can be folded into the body at inference.
    old=net.body[:,68:76].clone()
    saved=net.adapter.clone()
    try:
        net.body[:,68:76]+=v[:,:,5]
        net.adapter.reshape(net.size,8,6)[:,:,5].zero_()
        merged=net.deliver(p,True,"on")
        require(all(torch.equal(x,y)for x,y in zip(before,merged)),"compiled intercept")
    finally:
        net.body[:,68:76].copy_(old)
        net.adapter.copy_(saved)
    return err


def study83(device,packed=PUBLIC_NUMBERS,steps=STAGES,limit=None,checkpoint=None):
    t=time.monotonic()
    gpu=device=="cuda"
    if gpu:
        require(torch.cuda.is_available() and "T4"in torch.cuda.get_device_name(0),"T4")
        torch.backends.cuda.matmul.allow_tf32=False
    torch.set_num_threads(1)
    source,_=data(device,packed)
    sl=slice(0,CUTOFF if limit is None else limit)
    p=wire(attach(Finer(source,sl,device)),source,sl)
    net=Separate(p,device)
    solver=origin_solver(net)
    history=[]
    initial=fingerprint(net)
    require(len(set(initial))==3 and not p.tariff.opt.any(),"design")
    for j in range(1,steps+1):
        u=step(net,solver,p)
        if j in (1,8,32,96,steps):
            v=gradient_pair(net)
            require(u.isfinite().all(),"gradient")
            history.append(dict(step=j,losses=u.tolist(),duplicate=v))
            print(j,round(time.monotonic()-t,3),flush=True)
    require(net.passes==steps,"shared pass")
    result=dict(fits=BIAS_FITS,device=torch.cuda.get_device_name(0)if gpu else "cpu",
            actual_cuda=net.body.is_cuda,torch=str(torch.__version__),draw=DIGEST,trace=history,
            steps=steps,params=net.num,passes=net.passes,start=initial,final=fingerprint(net),scale=p.scale.tolist(),
            thresholds=p.thresholds,cuts=p.cuts,fees=PRICES,adapter=net.adapter.detach().norm(dim=1).tolist())
    if checkpoint is not None:
        with open(checkpoint,"xb")as f:
            torch.save({k:v.detach().cpu()for k,v in net.state_dict().items()},f)
        with open(checkpoint,"rb")as f:
            result["checkpoint"]=hashlib.sha256(f.read()).hexdigest()
    result["train"]=dict(n=len(p.y),nodes=p.tree.width,coarse=p.old.width,prefix=check_bias(net,p),
                         soft=measures(net,p,False),hard=measures(net,p,True))
    result.update(seconds=time.monotonic()-t,peak=torch.cuda.max_memory_allocated() if gpu else None)
    return result


if __name__=="__main__":
    result=study83("cuda",checkpoint="weights.pt")
    with open("results.json","x")as f:
        json.dump(result,f,sort_keys=True,allow_nan=False)
