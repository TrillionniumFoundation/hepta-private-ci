"""Count-window loss and recurrent gradients on a seeded synthetic population."""
import json
import math
import statistics
import sys
import time
from pathlib import Path
import torch


def exact(d, t, v, sigma):
    # All test cases have positive v, t, and d. Complete the reflected square.
    a = (v*t-d)/(sigma*torch.sqrt(t))
    b = (v*t+d)/(sigma*torch.sqrt(t))
    return .5*torch.erfc(-a/math.sqrt(2)) + .5*torch.exp(-.5*a.square())*torch.special.erfcx(b/math.sqrt(2))


def normal(d, t, v, sigma):
    # A drifted Brownian first passage over distance d has these hitting-time moments.
    z = (t - d/v) / (sigma*torch.sqrt(d / v.pow(3)))
    return .5*torch.erfc(-z/math.sqrt(2))


def cpu_cdf(d, t, v, sigma):
    return (.5*math.erfc((d-v*t)/(sigma*math.sqrt(2*t)))
            +.5*math.exp(2*v*d/sigma**2)*math.erfc((d+v*t)/(sigma*math.sqrt(2*t))))


def generate(shape, device, dtype):
    times,batch,width,atoms,ncounts=shape
    gen=torch.Generator(device='cpu').manual_seed(113013+sum(shape))
    def draw(*dims):
        return torch.randn(*dims,generator=gen,dtype=torch.float64).to(device=device,dtype=dtype)
    x=draw(times,batch,width)
    w=.17*draw(width,width)/math.sqrt(width)
    a=draw(width,atoms+1)*.55
    c=draw(width,atoms+1)*.30
    params=[v.detach().requires_grad_() for v in [w,a,c]]
    return (x,torch.linspace(.05,.6,atoms,device=device,dtype=dtype),torch.arange(ncounts,device=device,dtype=dtype)),params


def evaluate(data, params, hit):
    x,grid,ks=data; w,a,c=params
    h=torch.zeros_like(x[0]); states=[]
    for xt in x.unbind(0):
        h=torch.tanh(.55*xt + h@w)
        states.append(h)
    u=torch.stack(states)
    mix=(a[None,None,:,:]+u[...,None]*c[None,None,:,:]).softmax(-1)
    speed=(.4+.2*u)[...,None,None]
    sigma=.27
    gap=(.12+.04*u)[...,None,None]
    horizon=(.72+.08*u)[...,None,None]
    clock=horizon-.035*ks
    d=grid[:,None]+gap*ks
    active=hit(d,clock,speed,sigma)
    delayed=hit(gap*(ks+1),clock-.035,speed,sigma).squeeze(-2)
    tails=(mix[...,:-1,None]*active).sum(-2)+mix[...,-1,None]*delayed
    # Deterministic observed ordinal counts supply the same target to both arms.
    last_x=torch.cat([torch.zeros_like(x[:1]),x[:-1]],dim=0)
    label=torch.floor(torch.sigmoid(.8*x+.2*last_x)*len(ks)).unsqueeze(-1)
    target=(ks<label).to(x.dtype)
    return tails, (tails-target).square().mean()


def sync(dev):
    if dev=='cuda':torch.cuda.synchronize()


def gradients(dev, mode, data, params):
    y,loss=evaluate(data,params,mode)
    return y.detach(),loss.detach(),torch.autograd.grad(loss,params)


def main(smoke=False):
    torch.set_num_threads(1)
    dev='cpu' if smoke else 'cuda'
    if not smoke:
        assert torch.cuda.is_available() and 'T4' in torch.cuda.get_device_name()
        torch.backends.cuda.matmul.allow_tf32=False
    warm,reps=(1,2) if smoke else (3,12)
    shapes=[(3,3,4,4,3)] if smoke else [(4,8,16,6,4),(8,32,32,8,6),(12,64,32,12,8)]
    result={'schema':'hcsn.count.sequence-cost.v1','cpu_smoke':smoke,'device':dev,
            'device_name':torch.cuda.get_device_name() if not smoke else 'cpu',
            'torch':str(torch.__version__),'cuda_toolkit':str(torch.version.cuda),'warmups':warm,'timed_pairs':reps,'measurements':[]}
    m=torch.arange(64*32,device=dev,dtype=torch.float32).reshape(64,32).remainder(17)/17
    mm=m@m.T;sync(dev)
    result['matmul_max_abs_cpu64']=float((mm.cpu().double()-(m.cpu().double()@m.cpu().double().T)).abs().max())
    assert result['matmul_max_abs_cpu64'] < 2e-5
    values=(.3,.65,.47,.27)
    tens=tuple(torch.tensor(q,device=dev,dtype=torch.float64,requires_grad=True) for q in values)
    y=exact(*tens);gg=[v.item() for v in torch.autograd.grad(y,tens)]
    fds=[]
    for i in range(4):
        p=list(values);q=list(values);p[i]+=1e-6;q[i]-=1e-6
        fds.append((cpu_cdf(*p)-cpu_cdf(*q))/2e-6)
    result['unit']={'abs_reference_error':abs(y.item()-cpu_cdf(*values)),
                    'gradient_max_abs_fd':max(abs(a-b) for a,b in zip(gg,fds))}
    assert result['unit']['abs_reference_error']<1e-11 and result['unit']['gradient_max_abs_fd']<1e-7
    for shape in shapes:
        data,par=generate(shape,dev,torch.float32)
        row={'shape_T_B_W_M_K':list(shape),'arms':{}}
        gt={}
        for i in range(warm+reps):
            order=[('exact',exact),('normal',normal)]
            if i%2:order.reverse()
            for label,fn in order:
                item=row['arms'].setdefault(label,{'times_ms':[]})
                if dev=='cuda':
                    sync(dev);before=torch.cuda.memory_allocated();torch.cuda.reset_peak_memory_stats()
                sync(dev);start=time.perf_counter_ns()
                values,l,gr=gradients(dev,fn,data,par)
                sync(dev);ms=(time.perf_counter_ns()-start)/1e6
                if i>=warm:item['times_ms'].append(ms)
                if dev=='cuda':item['peak_extra_bytes']=torch.cuda.max_memory_allocated()-before
                if i==warm+reps-1:
                    item['ordinal_brier']=l.item();item['grad_l2']=[g.norm().item() for g in gr]
                    assert all(torch.isfinite(g).all() for g in gr) and torch.isfinite(values).all()
                    gt[label]=(values.cpu(),[g.cpu() for g in gr])
                del values,l,gr
        for item in row['arms'].values():item['median_ms']=statistics.median(item['times_ms'])
        base,g=gt['exact'];approx,ga=gt['normal']
        row['exact_minus_normal_mean_abs']=float((base-approx).abs().mean())
        row['exact_minus_normal_grad_relative_l2']=[float((x-y).norm()/x.norm().clamp_min(1e-12)) for x,y in zip(g,ga)]
        cpu,cp=generate(shape,'cpu',torch.float64);ref,_,gref=gradients('cpu',exact,cpu,cp)
        row['cpu64_output_max_abs']=float((base.double()-ref).abs().max())
        row['cpu64_gradient_max_abs']=max((x.double()-y).abs().max().item() for x,y in zip(g,gref))
        assert row['cpu64_output_max_abs']<2e-5 and row['cpu64_gradient_max_abs']<2e-5
        result['measurements'].append(row)
    p=Path('result.json')
    p.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(result['schema'],result['device_name'],flush=True)


if __name__=='__main__':
    main('--cpu-smoke' in sys.argv)
