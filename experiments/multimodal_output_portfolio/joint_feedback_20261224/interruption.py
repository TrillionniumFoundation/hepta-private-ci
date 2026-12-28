"""Actual delivered state under preemption. No synthetic cloud data transfers."""
import json
import math
import time
import numpy as np
from switch import FEES, ce, covariates, gather, network, reduce, require, table

ARM2=('structured','plain','phase')


def design(seed, n, observed):
    rng=np.random.default_rng(seed)
    x=rng.uniform(-1,1,(n,4,8))
    scores=.5+.45*x[:,:,7]
    baseline=covariates(x)@np.array([1.2,-.8,.7,.75,-.7])
    amplitude=(1.6+.6*x[:,:,6])*np.array([1,-1,1,-1])
    p=1/(1+np.exp(-np.stack((baseline-amplitude,baseline+amplitude),1)))
    if not observed:
        return x,scores,p,None
    state=rng.integers(0,2,(n,32))
    y=rng.binomial(2,p[np.arange(n)[:,None],state])
    return x,scores,p,y


def moments(p,independent=False):
    # Raw joint probabilities, no division on a rare or unreachable event.
    require(p.ndim==3 and p.shape[1:]==(2,4) and ((0<=p)&(p<=1)).all(),"emissions")
    m=p.mean(axis=1)
    factor=.5*(p[:,1]-p[:,0])
    pair=m[:,:,None]*m[:,None,:]
    if not independent:
        pair+=factor[:,:,None]*factor[:,None,:]
    prior=np.stack((1-m,m),axis=2)
    joint=np.stack((m[:,None,:]-pair,pair),axis=2)
    require(np.all(joint>=-1e-14) and np.all(joint<=prior[...,None]+1e-14),"joint")
    return prior,joint


def solutions(tree,law,hazard,neutral=False):
    stop,one,two=tree
    require(0<=hazard<=10,"hazard")
    prob,success=law
    def loss(x):
        return -x if neutral else np.exp(-x)
    # Interruption occurs after charging the attempted action but before publication.
    root=np.exp(-hazard*(8+FEES)/40)
    tail=np.exp(-hazard*FEES/40)
    first_lost=stop[:,None]-(7+FEES)/256
    second_lost=one[...,None]-(FEES-1)/256
    cost=prob[...,None]*loss(second_lost)
    stay=loss(two[...,0])
    finish=loss(two[...,1])
    ok=prob[...,None]*stay+success*(finish-stay)
    pay=cost*(1.-tail)+ok*tail
    choices=np.concatenate(((prob*loss(one))[...,None],pay),axis=3)
    def root_loss(branch):
        return np.column_stack([loss(stop),(1.-root)*loss(first_lost)+root*branch])
    return choices,root_loss


def decide(tree,law,hazard,preset=False,neutral=False):
    c,values=solutions(tree,law,hazard,neutral)
    if preset:
        ids=c.sum(2).argmin(-1)
        nxt=np.repeat(ids[:,:,None],2,axis=2)
    else:
        nxt=c.argmin(-1)
    root=values(gather(c,nxt).sum(2))
    return root.argmin(1),nxt


def assess(tree,law,hazard,route):
    c,value=solutions(tree,law,hazard)
    a,j=route
    paid=gather(value(gather(c,j).sum(2)),a)
    i=np.maximum(a-1,0)
    second=j[np.arange(len(a)),i]
    active=(a!=0)
    first_surv=np.exp(-hazard*(8+FEES[i])/40)
    second_surv=np.exp(-hazard*np.r_[0.,FEES][second]/40)
    ps=law[0][np.arange(len(a)),i]
    stopped=1-first_surv*(ps*second_surv).sum(-1)
    fees=32+active*(8+FEES[i]+first_surv*(ps*np.r_[1.,FEES][second]).sum(-1))+(~active)
    return paid,dict(ce=-math.log(paid.mean()),interruption=float((active*stopped).mean()),
                first_action=np.bincount(a,minlength=5).tolist(),mean_fee=float(fees.mean()/256),
                contingent=int((active&(second[:,0]!=second[:,1])).sum()))


def evaluate2(tree,true,estimated):
    law=moments(true)
    paired=moments(estimated)
    separate=moments(estimated,True)
    reports={}
    for hazard in (0.,.4,1.):
        optimum=decide(tree,law,hazard)
        strategies={'oracle':optimum,
          'independent_oracle':decide(tree,moments(true,True),hazard),
          'joint':decide(tree,paired,hazard),
          'independent':decide(tree,separate,hazard),
          'preset':decide(tree,paired,hazard,preset=True),
          'ignore_interrupt':decide(tree,paired,0.),
          'neutral':decide(tree,paired,hazard,neutral=True)}
        data={}
        for name,route in strategies.items():
            paid,data[name]=assess(tree,law,hazard,route)
            if name=='oracle':
                low=paid
            require(np.min(paid-low)>-2e-14,"negative regret")
        for r in data.values():
            r['joint_minus']=data['joint']['ce']-r['ce']
        reports[str(hazard)]=data
    return dict(hazards=reports,marginal_rmse=float(np.mean((paired[0]-law[0])**2)**.5),
                pair_rmse=float(np.mean((paired[1][:,:,1]-law[1][:,:,1])**2)**.5),
                independent_pair_rmse=float(np.mean((separate[1][:,:,1]-law[1][:,:,1])**2)**.5),
                stop=float(reduce(tree[0])))


def estimator(torch,arm):
    nn=torch.nn
    if arm!='structured':
        model=network(torch,arm)
        model.output=nn.Linear(16,8)
        return model

    class Axial(nn.Module):
        def __init__(self):
            super().__init__()
            self.common=nn.Linear(5,1)
            self.slope=nn.Linear(1,1)
            self.register_buffer('sign',torch.tensor([1.,-1.,1.,-1.]))

        def forward(self,x):
            a=self.common(x[:,:,:5]).squeeze(2)
            z=self.slope(x[:,:,5:]).squeeze(2)*self.sign
            return torch.cat((a,z),dim=-1)
    return Axial()


def mix_logits(torch,params):
    u,v=params.chunk(2,-1)
    return torch.stack((u-v,u+v),1)


def nll(torch,z,y):
    # Counts [N,32,4] come from two draws in each stream and episode.
    # Omit parameter-independent binomial coefficients.
    constant=2*torch.nn.functional.softplus(z).sum(-1)
    conditional=torch.bmm(y,z.transpose(1,2))-constant[:,None,:]
    return math.log(2.)-torch.logsumexp(conditional,dim=-1).mean()


def fit2(torch,device,arm,seed,train,test,steps):
    torch.manual_seed(seed)
    model=estimator(torch,arm).to(device)
    params=list(model.parameters())
    init=[t.detach().clone() for t in params]
    def embed(x):
        f=np.concatenate((covariates(x),x[:,:,6:7]),-1) if arm=='structured' else x
        return torch.tensor(f,dtype=torch.float32,device=device)
    x=embed(train[0])
    y=torch.tensor(train[3],dtype=torch.float32,device=device)
    optim=torch.optim.Adam(params,lr=.035 if arm=='structured' else .012,foreach=False)
    history=[]
    if device=='cuda':
        torch.cuda.synchronize()
    start=time.perf_counter()
    for j in range(steps):
        optim.zero_grad(set_to_none=True)
        loss=nll(torch,mix_logits(torch,model(x)),y)
        loss.backward()
        optim.step()
        if arm!='structured':
            with torch.no_grad():
                model.u1.clamp_(-1.,1.)
                model.b0.clamp_(-4.,4.)
                model.b1.clamp_(-4.,4.)
        if j in (0,steps-1):
            history.append(float(loss.detach().cpu()))
    if device=='cuda':
        torch.cuda.synchronize()
    elapsed=time.perf_counter()-start
    with torch.no_grad():
        z=mix_logits(torch,model(embed(test)))
        require(z.device.type==device and all(t.device.type==device for t in params),"accelerator")
        estimate=z.double().sigmoid().cpu().numpy()
        changed=[int((q!=t).sum().item()) for q,t in zip(init,params)]
        require(all(changed) and np.isfinite(estimate).all(),"updates")
    return estimate,dict(device=str(z.device),changed=sum(changed),blocks=len(changed),
                         active=sum(t.numel() for t in params),train_seconds=elapsed,
                         nll_before_update=history,steps=steps)


def check_gradient(torch,device):
    x=torch.tensor([[[.4,-.5,.2,-.1],[-.2,-.1,.8,.7]]],
                   dtype=torch.float64,device=device,requires_grad=True)
    y=torch.tensor([[[0,1,2,1],[2,2,0,0],[2,1,2,1]]],dtype=torch.float64,device=device)
    f=nll(torch,x,y)
    p=x.sigmoid()
    specific=(p[:,None]**y[:,:,None]*(1-p[:,None])**(2-y[:,:,None])).prod(-1)
    g=-(specific.mean(-1).log()).mean()
    dx,=torch.autograd.grad(f-g,x)
    err=max(float(abs(f-g).detach()),float(dx.abs().max()))
    require(err<1e-12,"likelihood")
    return err


def run2(torch,device,seeds=(5001,5002,5003),n=2048,m=8192,test_seed=6129,steps=160):
    start=time.perf_counter()
    torch.set_num_threads(1)
    name='cpu'
    if device=='cuda':
        require(torch.cuda.is_available(),"missing GPU")
        name=torch.cuda.get_device_name(0)
        require('T4' in name,"accelerator")
        torch.backends.cuda.matmul.allow_tf32=False
        u=torch.arange(64,dtype=torch.float32,device=device).view(8,8)
        require(float((u@u.T).sum().item())==510720.,'device probe')
    err=check_gradient(torch,device)
    x,q,p,_=design(test_seed,m,False)
    tr=table(q)
    report=dict(backend=name,cuda=torch.version.cuda,torch=str(torch.__version__),
        numpy=np.__version__,test_seed=test_seed,n=n,m=m,max_check_error=err,
        known=evaluate2(tr,p,p),runs=[])
    for i,seed in enumerate(seeds):
        train=design(seed,n,True)
        for arm in ARM2[i:]+ARM2[:i]:
            pred,meta=fit2(torch,device,arm,seed,train,x,steps)
            report['runs'].append(dict(seed=seed,arm=arm,**meta,**evaluate2(tr,p,pred)))
    if device=='cuda':
        report['gpu_peak_allocated']=torch.cuda.max_memory_allocated()
    report['seconds']=time.perf_counter()-start
    return report


if __name__=='__main__':
    import torch
    record=run2(torch,'cuda')
    with open('interrupt.json','x') as f:
        print(json.dumps(record,sort_keys=True,separators=(',',':'),allow_nan=False),file=f)
    print(record['backend'],record['seconds'],len(record['runs']))
