"""Matched CPU training control with explicit reduction order and F64 Adam states."""
from pathlib import Path
from math import fsum, log
import time
import math
import torch
from prepare import sha, dump, write
from saved import charge, check
from risk_value import differentiable
from canonical import reduce, nonlinear, read64


class Dense(torch.autograd.Function):
    @staticmethod
    def forward(ctx,w,x,b):
        ctx.save_for_backward(w,x)
        return (reduce(w.double()*x.double())+b.double()).float()

    @staticmethod
    def backward(ctx,d):
        w,x=ctx.saved_tensors
        g=d.double()
        return (g[:,None]*x.double()).float(),reduce(w.T.double()*g).float(),d


def total(v):
    return reduce(v.double().flatten())


def terminal(k,z,y):
    if not k:
        tokens=list(y[1])+[256]
        a=z[:len(tokens)].double()
        selected=a[torch.arange(len(tokens)),tokens]
        ce=total(a.logsumexp(1)-selected)/len(tokens)
        return (1.+ce).reciprocal()
    target=torch.tensor(y[1],dtype=torch.float64)
    target=target/32768. if k==2 else target/127.5-1.
    return 1.-total((z.double()-target).square())/(4*z.numel())


def objective(b,x,labels,mode):
    from carry_torch import carry
    m,body,proj=b
    w=m.base.weights
    def dense(name,x):
        return Dense.apply(w[name+'_w'],x,w[name+'_b'])
    stem=torch.cat([Dense.apply(w['adapter_w'][j],x[j],w['adapter_b'][j]) for j in range(4)])
    h=nonlinear(stem)
    state=carry(m.engine,-.2+.1*h.double().reshape(1,2,4,2),torch.zeros(1,1,dtype=torch.double),
                body,steps=4)
    logits=[]
    rewards=[None]*73
    def read(state,t):
        h=read64(state).float()
        aff=dense('policy',torch.cat([h,h.new_tensor([t/2.,(2-t)/2.,1.,1.,1.,1.])]))
        p=(1.5*nonlinear(aff)).double().softmax(0)
        logits.append((1/16+11/16*p).log())
        return h
    def head(h,k,sign):
        if sign:
            delta=h.new_tensor([(2*i-15)/240 for i in range(16)])
            h=nonlinear(h+sign*delta)
        t=dense('head'+str(k),h)
        return t.reshape(64,257) if not k else nonlinear(t)
    def emit(i,values):
        a=torch.stack(values)
        rewards[i]=a.sum()/8+a.amin()/2-float(charge(i))
    h=read(state,2)
    init=[terminal(k,head(h,k,0),labels[k]) for k in range(4)]
    emit(0,init)
    for j in range(8):
        k=j//2
        z=head(h,k,2*(j%2)-1)
        first=list(init)
        first[k]=terminal(k,z,labels[k])
        emit(j+1,first)
        if k==0:
            levels=z.new_tensor([i/127.5-1 for i in range(256)]+[0.])
            z=reduce(z.double().softmax(-1)*levels.double()).float()
        means=[]
        for n in range(15):
            t=z[len(z)*n//15:len(z)*(n+1)//15]
            means.append((total(t)/len(t)).float())
        features=torch.cat([read64(state),state.new_tensor([int(i==k) for i in range(5)]),
                           torch.stack(means).double(),state.new_tensor([1,0,1,0,1,1,1,1])])
        held=torch.tanh(reduce(features*proj.weight)+proj.bias).reshape(1,1)
        child=carry(m.engine,state,held,body,steps=4)
        s=read(child,1)
        for a in range(8):
            last=list(first)
            last[a//2]=terminal(a//2,head(s,a//2,2*(a%2)-1),labels[a//2])
            emit(8*(j+1)+a+1,last)
    return differentiable(torch,logits,torch.stack(rewards),mode)


def fingerprint(v):
    return sha(b''.join(t.detach().contiguous().numpy().tobytes() for t in v))


@torch.no_grad()
def step(named,moments,j,denom,quantized=False):
    gradients=[v.grad.double()/denom for v in named.values()]
    diagnostics={}
    if quantized:
        # Preserve the F32 division precision of the original model and use
        # absolute Q40 only for the 28+45 double-precision optimizer inputs.
        fixed=[g.float().double() if p.dtype==torch.float32 else torch.round(g*(1<<40))/(1<<40)
               for p,g in zip(named.values(),gradients)]
        error=[float(total((g-h).square())) for g,h in zip(gradients,fixed)]
        double=math.sqrt(fsum(e for e,p in zip(error,named.values()) if p.dtype==torch.float64))
        bound=math.sqrt(73)*2**-41
        check(double<=bound,'rounding error')
        diagnostics=dict(effective=fingerprint(fixed),absolute=double,bound=bound,
                        total=math.sqrt(fsum(error)))
        gradients=fixed
    norm=fsum(float(total(z.square())) for z in gradients)**.5
    check(0.<norm<1.,'clipping inactive')
    for (n,v),g in zip(named.items(),gradients):
        a,b=moments[n]
        a.mul_(.9).add_(g*.1)
        b.mul_(.999).add_(g.square()*.001)
        correction=(a/(1.-.9**j))/((b/(1.-.999**j)).sqrt()+1e-8)
        cap=1. if n.startswith('phase.U_') or n=='projection.weight' else 4.
        if quantized=='scalar' and v.dtype==torch.float64:
            corrected=[z-.0003*((u/(1.-.9**j))/(math.sqrt(t/(1.-.999**j))+1e-8))
                       for z,u,t in zip(v.flatten().tolist(),a.flatten().tolist(),b.flatten().tolist(),strict=True)]
            v.copy_(torch.tensor(corrected,dtype=v.dtype).reshape_as(v).clamp(-cap,cap))
        else:
            v.copy_((v.double()-.0003*correction).clamp(-cap,cap))
        v.grad=None
    return norm,diagnostics


def run(data,fresh,initial,guard,out,quantized=False):
    from joint_recording import full_parameters
    t0=time.perf_counter()
    b=fresh()
    named=dict(b[0].named_optimizer_tensors(*b[1:]))
    moments={n:[torch.zeros_like(t,dtype=torch.double) for i in range(2)] for n,t in named.items()}
    history=[]
    for j in range(1,7):
        acc=[]
        for i in range(8,16):
            x,y,_=data[i]
            v=objective(b,x,y,'fixed')
            term=torch.exp(-v)
            acc.append(term.item())
            term.backward()
            del term,v
        denom=fsum(acc)
        grads={key:fingerprint([p.grad]) for key,p in named.items()}
        norm,diag=step(named,moments,j,denom,quantized)
        checkpoint=fingerprint(t for k,t in full_parameters(*b))
        history.append(dict(value=-log(denom/8),norm=norm,gradients=grads,checkpoint=checkpoint,
                            parameters={k:fingerprint([p]) for k,p in named.items()}))
        if quantized:
            history[-1]["rounding"]=diag
        guard()
        print(j,checkpoint[:12],round(time.perf_counter()-t0,2),flush=True)
    write(out,dump(dict(history=history,torch=str(torch.__version__),seconds=time.perf_counter()-t0)))
