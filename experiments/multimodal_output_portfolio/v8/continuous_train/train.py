"""Synthetic continuous-event teacher. No natural media or pretrained weights."""
from pathlib import Path
import hashlib
import itertools
import json
import math
import sys
import time

import torch
from torch import nn
from torch.nn import functional as F
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'continuous'))
from renewal import timed,joint_log_density

SEEDS=(1177,8461,16123)
TRAIN_STEPS=100
TRAIN_PATHS=8
TEST_PATHS=512
TEACHER_PATHS=4096
N_TRAIN=96
N_TEST=96
LABELS_PER=24
CLOCKS=(1,4,8)
TRAIN_CLOCKS=(1,4)
ARMS=('timed','end','ordinary')
GAMMA=1.5


def seed(x):
    return torch.Generator().manual_seed(x)


def alphabets():
    bits=torch.tensor(list(itertools.product((0.,1.),repeat=4)))
    masks=bits[bits.sum(1)==2]
    y=bits[:,None,:]
    a=masks[None,:,:]
    selected=(a*y).sum(2)
    misses=((1-a)*y).sum(2)
    # Six equal-cost choices. Loss couples the selected bits.
    cost=(.42*(2-selected)+.27*misses+.25*(selected==0)
          +.18*y[...,0]*y[...,3]*(1.-a[...,0]*a[...,3]))
    moment=(GAMMA*cost).exp()
    features=torch.cat((torch.eye(16),.15*(moment-moment.mean(0))),1)
    return bits,masks,moment,features


def signals(v,n,memory):
    return torch.stack((2*n.gt(0).double()-1,n-1.5,4*(v-.18),memory-1.1),1)


def law(logit,bits):
    return (F.logsigmoid(-logit).sum(1,keepdim=True)+logit@bits.T).exp()


def step_end(v,b,mu,s,dt,r,rng,ordinary):
    scale=s*dt.sqrt()
    z=torch.randn(v.shape,generator=rng)
    u=torch.rand(v.shape,generator=rng)
    y=v+mu*dt+scale*z
    d=b-v
    if ordinary:
        logits=(mu*dt-d)/scale
        hit=u<logits.sigmoid()
        ll=torch.where(hit,F.logsigmoid(logits),F.logsigmoid(-logits))
        return torch.where(hit,r,y),hit,ll
    assert (d>0).all()
    hit=u.log() < -2*d*(b-y).clamp_min(0)/scale.square()
    # Event branch uses the integrated hit mass. For survivors use the
    # density at fixed positive coordinate (b-Y)/(b-r), including the Jacobian.
    q=torch.where(hit,torch.ones_like(y),(b-y)/(b-r)).detach()
    alive=joint_log_density(v,b,mu,s,dt,r,torch.zeros_like(v,dtype=torch.long),q)
    cdf=torch.logaddexp(torch.special.log_ndtr((mu*dt-d)/scale),
        2*mu*d/s.square()+torch.special.log_ndtr((-mu*dt-d)/scale))
    assert (cdf<=1e-10).all()
    return torch.where(hit,r,b-(b-r)*q),hit,torch.where(hit,cdf,alive)


def roll(v,mu,s,arm,steps,rng):
    p=v.new_tensor
    b,r,decay,dt=p(.55),p(0.),p(.8),p(1./steps)
    memory=torch.zeros_like(v)
    n=torch.zeros_like(v)
    ll=torch.zeros_like(v)
    for _ in range(steps):
        if arm=='timed':
            out=timed(v,b,mu,s,dt,r,decay,generator=rng)
            v=out.voltage
            inc=out.count.double()
            value=out.memory
            l=out.log_density
        else:
            v,hit,l=step_end(v,b,mu,s,dt,r,rng,arm=='ordinary')
            inc=value=hit.double()
        memory=memory*(-decay*dt).exp()+value
        n=n+inc
        ll=ll+l
    return signals(v,n,memory),ll,n


def teacher(x,reps,bits,rng):
    a,b,c=x.repeat_interleave(reps,0).T
    z,_,_=roll(.11+.16*a,1.08+.72*b,.45+.12*c,'timed',1,rng)
    logits=torch.stack((2.*z[:,0],2.2*(z[:,1]-.25),1.5*z[:,2],
                        2.4*(z[:,3]-.20)-.4*(z[:,1]-.25)),1)
    return law(logits,bits).view(len(x),reps,16)


def dataset(bits):
    rng=seed(171801)
    train=2*torch.rand((N_TRAIN,3),generator=rng)-1
    test=2*torch.rand((N_TEST,3),generator=rng)-1
    q=teacher(train,LABELS_PER,bits,rng)
    samples=torch.multinomial(q.flatten(0,1),1,generator=rng).view(len(train),LABELS_PER)
    label=F.one_hot(samples,16).double().mean(1)
    # Test labels never enter a gradient. Integrate the Bernoulli readout,
    # sampling only the latent teacher paths, independent of training.
    truth=teacher(test,TEACHER_PATHS,bits,seed(105781))
    return train,label,test,truth


class Model(nn.Module):
    def __init__(self):
        super().__init__()
        self.enc=nn.Linear(3,3)
        self.head=nn.Linear(4,4)
        with torch.no_grad():
            self.enc.weight.mul_(.3).add_(.3*torch.eye(3))
            self.enc.bias.zero_()
            self.head.weight.mul_(.3).add_(.9*torch.eye(4))
            self.head.bias.zero_()

    def forward(self,x,arm,steps,reps,bits,rng):
        u=self.enc(x).tanh()
        v,mu,s=u.repeat_interleave(reps,0).T
        z,ll,n=roll(.1+.2*v,1.08+.84*mu,.46+.18*s,arm,steps,rng)
        probabilities=law(self.head(z),bits).view(len(x),reps,16)
        return probabilities,ll.view(len(x),reps),n


def objective(q,logp,target,features):
    # Split independent paths into two groups. Their residual product
    # estimates the squared error of the conditional mean.
    a,b=(q@features).chunk(2,1)
    left,right=logp.chunk(2,1)
    A,B=a.mean(1),b.mean(1)
    y=target@features
    base=((A-y)*(B-y)).sum(1).mean()
    def correction(paths,other,mass):
        coeff=((paths.detach()-other[:,None].detach())*(other-y).detach()[:,None]).sum(-1)
        return ((mass-mass.detach())*coeff).mean()
    out=base+correction(a,B,left)+correction(b,A,right)
    assert torch.equal(base,out)
    return out


def digest(net):
    checksum=hashlib.sha256()
    for name,t in sorted(net.state_dict().items()):
        checksum.update(name.encode())
        checksum.update(t.numpy().tobytes())
    return checksum.hexdigest()


def train(net,arm,steps,number,data,abc):
    x,label=data[:2]
    bits,_,_,features=abc
    gen=seed(44131+number)
    opt=torch.optim.Adam(net.parameters(),lr=.024)
    trace=[]
    start=time.perf_counter()
    for k in range(1,TRAIN_STEPS+1):
        opt.zero_grad()
        q,ll,n=net(x,arm,steps,TRAIN_PATHS,bits,gen)
        value=objective(q,ll,label,features)
        value.backward()
        norm=nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        if k in (1,25,50,75,TRAIN_STEPS):
            trace.append([k,float(value.detach()),float(norm),float(n.mean())])
        opt.step()
    return dict(trace=trace,seconds=time.perf_counter()-start,trained=digest(net))


def metrics(q,truth,abc):
    bits,masks,mom,features=abc
    ref=truth.mean(1)
    assert (q.sum(1)-1).abs().max()<1e-10
    marginal=q@bits
    real=ref@bits
    selected=(q@mom).argmin(1)
    matrix=ref@mom
    idx=torch.arange(len(q))
    v=matrix[idx,selected]
    oracle=matrix.amin(1)
    gap=(v-oracle).clamp_min(0)
    prediction=(q@mom)[idx,selected]
    # For a fixed predicted decision the reference path samples also
    # provide the Monte Carlo error of the mean exponential moment.
    path=(truth*mom[:,selected].T[:,None]).sum(2)
    mc_se=path.std(1).square().sum().sqrt()/len(path)/math.sqrt(path.shape[1])
    ece=0.
    for j in range(10):
        active=(marginal*10).long().clamp_max(9)==j
        if active.any():
            ece+=float((marginal[active]-real[active]).sum().abs())/marginal.numel()
    return dict(joint_error=float((ref-q).square().sum(1).mean()),
                marginal_rmse=float((marginal-real).square().mean().sqrt()),
                ece=ece,moment=float(v.mean()),risk=float(v.mean().log()/GAMMA),
                calibrate=float((v-prediction).square().mean().sqrt()),
                moment_excess=float(gap.mean()),moment_mc_se=float(mc_se),
                actions=selected.bincount(minlength=len(masks)).tolist(),
                decision_agreement=int(selected.eq(matrix.argmin(1)).sum()))


@torch.no_grad()
def evaluate(net,arm,duration,number,data,abc):
    x,truth=data[2:]
    start=time.perf_counter()
    q,_,n=net(x,arm,duration,TEST_PATHS,abc[0],seed(600011+number+duration))
    elapsed=time.perf_counter()-start
    return dict(**metrics(q.mean(1),truth,abc),seconds=elapsed,
                event_mean=float(n.mean()),multiple=float((n>=2).double().mean()))


def run():
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    abc=alphabets()
    data=dataset(abc[0])
    truth=data[-1]
    with torch.no_grad():
        empirical=metrics(data[1].mean(0).expand(N_TEST,-1),truth,abc)
        oracle=metrics(truth.mean(1),truth,abc)
    result=dict(train_n=N_TRAIN,test_n=N_TEST,train_paths=TRAIN_PATHS,test_paths=TEST_PATHS,
                teacher_paths=TEACHER_PATHS,labels=LABELS_PER,epochs=TRAIN_STEPS,
                objective_scale=.15,seeds=SEEDS,arms=ARMS,train_clocks=TRAIN_CLOCKS,
                clocks=CLOCKS,gamma=GAMMA,torch=str(torch.__version__),masks=abc[1].tolist(),
                oracle=oracle,constant=empirical,runs={})
    for train_clock in TRAIN_CLOCKS:
        result['runs'][train_clock]={}
        for number in SEEDS:
            trials={}
            for arm in ARMS:
                torch.manual_seed(number)
                net=Model()
                init=digest(net)
                pre=evaluate(net,arm,train_clock,number,data,abc)
                info=train(net,arm,train_clock,number,data,abc)
                assert digest(net)!=init
                after={k:evaluate(net,arm,k,number,data,abc) for k in CLOCKS}
                trials[arm]=dict(initial=init,pre=pre,training=info,after=after)
                print(train_clock,number,arm,round(info['seconds'],2),
                      [round(s['joint_error'],5) for s in after.values()],flush=True,file=sys.stderr)
            assert len(set(v['initial'] for v in trials.values()))==1
            result['runs'][train_clock][number]=trials
    print(json.dumps(result,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    run()
