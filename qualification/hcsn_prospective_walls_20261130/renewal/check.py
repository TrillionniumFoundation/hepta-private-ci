"""Independent renewal simulation, convolutions, sensitivities, inverse editing and real inputs."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.signal import fftconvolve
from scipy.special import log_ndtr
import torch
from renewal import contract_window,distribution,repeated_hits,two_layer_loss

ROOT=Path(__file__).resolve().parent
D=torch.float64
def ten(x):return torch.as_tensor(x,dtype=D)
def numbers(x):return x.detach().cpu().numpy()
def cdf(t,x,c,s):
    return np.exp(log_ndtr((c*t-x)/(s*np.sqrt(t))))+np.exp(2*c*x/s**2+log_ndtr((-c*t-x)/(s*np.sqrt(t))))


def direct_tail(v):
    x,c,s,d,rho=v
    n=np.arange(9);t=1.2-rho*n;mask=t>1e-13
    result=np.zeros(9);result[mask]=cdf(t[mask],x+d*n[mask],c,s)
    return result


def torch_scalars(v):
    x,c,s,d,rho=v
    tail,disc=repeated_hits(ten(1.2),x,c,s,d,rho,9,.8)
    return torch.stack((tail.sum(),disc,(distribution(tail)*(torch.arange(10,dtype=D)-2).square()).sum()))


def direct_metrics(v):
    x,c,s,d,rho=v;tail=direct_tail(v);time=1.2-rho*np.arange(9);mask=time>1e-13
    z=math.sqrt(c*c+2*s*s*.8);k=np.arange(9)[mask];levels=x+d*k
    discounted=np.exp((c-z)*levels/s**2-.8*rho*k)*cdf(time[mask],levels,z,s)
    dist=np.r_[1.,tail]-np.r_[tail,0.]
    return np.array([tail.sum(),discounted.sum(),dist@(np.arange(10)-2)**2])


def simulate(v,n,seed):
    x,c,s,d,rho=v;rng=np.random.default_rng(seed);time=np.zeros(n);count=np.zeros(n,dtype=int);discount=np.zeros(n);active=np.arange(n)
    for j in range(8):
        length=x if j==0 else d
        if c==0.:gap=(length/(s*rng.standard_normal(len(active))))**2
        else:
            gap=rng.wald(length/abs(c),(length/s)**2,size=len(active))
            if c<0:gap[rng.random(len(active))>np.exp(2*c*length/s**2)]=np.inf
        time[active]+=gap+(rho if j else 0.);active=active[time[active]<=1.2]
        count[active]+=1;discount[active]+=np.exp(-.8*time[active])
        if not len(active):break
    dist=np.bincount(count,minlength=9)/n
    return dist,count.mean(),count.var(),discount.mean(),count.std()/np.sqrt(n),discount.std()/np.sqrt(n)


def integrate(v):
    x,c,s,d,rho=v;steps=32768;delta=1.2/steps;grid=np.arange(steps+1)*delta
    def pdf(length):
        t=grid[1:]
        return np.r_[0.,length/(s*np.sqrt(2*np.pi*t**3))*np.exp(-(length-c*t)**2/(2*s*s*t))]
    cur=pdf(x);reset=pdf(d);tail=[]
    for n in range(8):
        horizon=1.2-n*rho;idx=int(round(horizon/delta));tail.append((cur[:idx].sum()+.5*cur[idx])*delta)
        cur=fftconvolve(cur,reset)[:steps+1]*delta
    return np.array(tail)


def panel(size):
    res=[]
    for i,c in enumerate([-.45,0.,.65]):
        v=np.array([.25,c,.50,.20,.15]);x=torch.tensor(v,dtype=D,requires_grad=True)
        s=torch_scalars(x);g=torch.autograd.functional.jacobian(torch_scalars,x).numpy()
        fd=np.column_stack([(direct_metrics(v+2e-6*u)-direct_metrics(v-2e-6*u))/(4e-6) for u in np.eye(5)])
        tail=direct_tail(v)[:8];p=np.r_[1.,tail]-np.r_[tail,0.];mean=tail.sum();var=p@np.arange(9)**2-mean**2
        sample,sm,sv,sd,mse,dse=simulate(v,size,3289+i)
        result=dict(toward=c,pmf=p.tolist(),integrated_cdf_max_error=float(max(abs(integrate(v)-tail))),
                    grad_max_error=float(np.max(abs(g-fd))),exact_mean=mean,exact_variance=var,exact_discount=float(s[1].detach()),
                    simulation=dict(n=size,pmf=sample.tolist(),mean=sm,variance=sv,discount=sd,
                                    mean_mc_se=mse,discount_mc_se=dse,max_pmf_error=float(max(abs(sample-p)))))
        assert result['integrated_cdf_max_error']<1e-8 and result['grad_max_error']<2e-7
        assert abs(sm-mean)<6*mse and abs(sd-result['exact_discount'])<6*dse
        res.append(result)
    return res


def inverses():
    result=[]
    v=np.array([.25,.4,.5,.2,.15])
    upper=direct_tail(np.r_[0.,v[1:]]).sum()
    for frac in (1e-5,.001,.1,.5,.9,.99999):
        target=upper*frac
        def quantity(x):return direct_tail(np.r_[x,v[1:]]).sum()
        def invert(y):return brentq(lambda x:quantity(x)-y,0.,9.,xtol=2e-14)
        x=invert(target);t=torch.tensor([x,*v[1:]],requires_grad=True,dtype=D)
        slope=float(torch.autograd.grad(torch_scalars(t)[0],t)[0][0]);h=2e-5*min(target,upper-target)
        fd=(invert(target+h)-invert(target-h))/(2*h)
        result.append(dict(target=target,x=x,realized=quantity(x),dx_dtarget=1./slope,relative_difference=abs(fd*slope-1)))
    assert max(x['relative_difference'] for x in result)<2e-5
    return dict(upper=upper,rows=result)


def real_inputs(folder,quotes):
    def read(path):
        # The first sensor dimension only. Labels after the final colon are never consumed.
        lines=path.read_text().splitlines();start=next(i for i,s in enumerate(lines) if s.startswith('@data'))+1
        vals=[np.fromstring(line.split(':',1)[0],sep=',').mean() for line in lines[start:] if line.strip()]
        return np.array(vals),hashlib.sha256(path.read_bytes()).hexdigest()
    train,a=read(folder/'JapaneseVowels_TRAIN.ts');test,b=read(folder/'JapaneseVowels_TEST.ts')
    drive=ten((test-train.mean())/train.std());drive.requires_grad_()
    tails,marks=contract_window(drive,quotes);exact,mean,walls=two_layer_loss(drive,quotes)
    grad=torch.autograd.grad(exact.sum(),drive,retain_graph=True)[0];h=1e-5
    fd=(two_layer_loss(drive.detach()+h,quotes)[0]-two_layer_loss(drive.detach()-h,quotes)[0])/(2*h)
    gmean=torch.autograd.grad(mean.sum(),drive)[0];q=lambda t:np.quantile(numbers(t),[0,.25,.5,.75,1]).tolist()
    assert (grad-fd).abs().max()<1e-7
    return dict(train=len(train),held=len(test),source_sha=[a,b],statistic='mean of first trajectory dimension standardized by training utterances',
        count_mean_quantiles=q(tails.sum(-1)),at_least_two_quantiles=q(tails[:,1]),mean_log_mark=float(marks.detach().mean()),
        downstream_wall_by_integer_input=numbers(walls).tolist(),mean_exact_expected_loss=float(exact.detach().mean()),
        mean_loss_after_substitution=float(mean.detach().mean()),mean_absolute_loss_difference=float((mean-exact).detach().abs().mean()),
        opposite_input_gradient_count=int((grad*gmean<0).sum()),max_exact_gradient_fd_error=float((grad-fd).abs().max()))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--data',type=Path,default=ROOT.parent/'data');ap.add_argument('--paths',type=int,default=1000000);args=ap.parse_args()
    torch.set_num_threads(1);quotes=json.loads((ROOT/'quotes.json').read_text())
    result=dict(physical_monte_carlo=panel(args.paths),inverse=inverses(),observed_input=real_inputs(args.data,quotes))
    print(json.dumps(result,indent=2,allow_nan=False))
