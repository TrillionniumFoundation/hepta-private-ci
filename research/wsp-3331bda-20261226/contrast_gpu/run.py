"""Standalone public benchmark. Requires NumPy and Torch. No private data or network."""
import json,time,hashlib,os
import numpy as np
import torch as t
from pathlib import Path

B,N,T=128,64,512
DEV='cuda' if t.cuda.is_available() else 'cpu'
D=t.float64
SEED=2840613
if DEV=='cpu':t.set_num_threads(2)
def digest(v):
    return hashlib.sha256(v.detach().cpu().contiguous().numpy().tobytes()).hexdigest()
def clock():
    if DEV=='cuda':t.cuda.synchronize()
    return time.perf_counter()
def projection(p):
    z=p-1/512
    u=z.sort(2,descending=True).values
    l=(u.cumsum(2)-(1-7/512))/t.arange(1,8,dtype=D,device=DEV)
    k=(u>l).sum(2,keepdim=True)-1
    return (z-l.gather(2,k)).clamp_min(0)+1/512
def summarize(v):
    a=v.detach().cpu().numpy().reshape(-1)
    assert len(a)==B and np.isfinite(a).all()
    se=a.std(ddof=1)/np.sqrt(B)
    return [float(a.mean()),float(a.mean()-1.96*se),float(a.mean()+1.96*se),int((a<0).sum())]
def metrics(out,y):
    return [((out-y)**2).sum(2).mean(1),-(y*out.log()).sum(2).mean(1),
            (out.argmax(2)==y.argmax(2)).double().mean(1)]
def system():
    rng=np.random.default_rng(SEED)
    def draw(*shape):
        return t.from_numpy(rng.standard_normal((B,*shape))).to(DEV)
    x=draw(N+T,6)
    z=draw(N+T,6)
    main=x@(draw(6,7)/np.sqrt(6.))
    aux=z@(draw(6,7)/np.sqrt(6.))
    delta=2.**(-11)*(x@(draw(6,6)/np.sqrt(6.))+.2*z)
    uni=t.from_numpy(rng.random((B,N+T,1))).to(DEV)
    def pair(k):
        prob=(main+k*aux).softmax(2)
        y=t.nn.functional.one_hot((prob.cumsum(2)<uni).sum(2),7).double()
        return prob,y
    return x,delta,pair(0),pair(1),pair(-1)
def train(a,y):
    # Explicit differentiable predictions on each training row, not a pre-fitted layer.
    lam=(a*a).sum((1,2))[:,None,None]/6
    w=t.zeros(B,6,7,dtype=D,device=DEV,requires_grad=True)
    with t.no_grad():
        h=a.transpose(1,2)@a+lam*t.eye(6,device=DEV,dtype=D)
        step=1/t.linalg.eigvalsh(h)[:,-1,None,None]
    records={};elapsed={}
    start=clock()
    for i in range(1,513):
        obj=.5*(((a@w-y)**2).sum()+(w*w*lam).sum())
        grad,=t.autograd.grad(obj,w)
        with t.no_grad():w-=step*grad
        if i in (1,8,64,512):
            key='bp'+str(i)
            elapsed[key]=clock()-start
            records[key]=w.detach().clone()
    return records,elapsed
def solve(a,y,fix=False):
    g=a.transpose(1,2)@a
    r=a.transpose(1,2)@y
    reg=2 if fix else (a*a).sum((1,2))[:,None,None]/6
    return t.linalg.solve(g+reg*t.eye(6,device=DEV,dtype=D),r)
def main():
    begin=clock()
    x,d,null,plus,minus=system()
    p=null[0]
    a=x[:,:N]
    c=t.linalg.solve(a.transpose(1,2)@a,a.transpose(1,2)@d[:,:N])
    z=d-x@c
    end=clock()
    setup=end-begin
    assert float((a.transpose(1,2)@z[:,:N]).abs().max())<1.e-11
    start=clock()
    # Initialization of BLAS, eigensolver and autograd is included here only.
    tmp=null[1][:,:N]-p[:,:N]
    solve(z[:,:N],tmp)
    train(z[:,:N],tmp)
    warm=clock()-start
    out={};fits={};device=t.cuda.get_device_name() if DEV=='cuda' else 'CPU'
    for problem,label,cases in [('null',null,[('null',null)]),
        ('positive',plus,[('stable',plus),('vanish',null),('reverse',minus)])]:
        y=label[1][:,:N]-p[:,:N]
        design=z[:,:N]
        ticks=[]
        for i in range(7):
            start=clock()
            w=solve(design,y)
            ticks.append(clock()-start)
        weights={'direct':w,'fixed':solve(design,y,True),'raw':solve(d[:,:N],y)}
        trained,elapsed=train(design,y)
        weights.update(trained)
        serial={k:v.float().cpu().contiguous().numpy().tobytes() for k,v in weights.items()}
        reloaded={k:t.from_numpy(np.frombuffer(v,dtype=np.float32).copy().reshape(B,6,7)).to(device=DEV,dtype=D)
                  for k,v in serial.items()}
        assert all(t.equal(reloaded[k],weights[k].float().double()) for k in weights)
        err=float((w-trained['bp512']).abs().max())
        assert err<1.e-7
        fit=dict(pre_max=err,word_mismatches=int((reloaded['direct']!=reloaded['bp512']).sum()),
                 direct_s=ticks,backprop_s=elapsed,train_sha=digest(y),weights={})
        score={}
        for k,v in reloaded.items():
            state=d if k=='raw' else z
            pred=state@v
            fit['weights'][k]=dict(sha=digest(v.float()),train=float(((pred[:,:N]-y)**2).sum(2).mean()))
            score[k]=projection(p[:,N:]+pred[:,N:])
        fits[problem]=fit
        for name,(q,target) in cases:
            assert ((q.sum(2)-1).abs().max()<1.e-10).item()
            ytest=target[:,N:]
            ref=metrics(p[:,N:],ytest)
            rows={}
            for k,v in dict(**score,oracle=q[:,N:],parent=p[:,N:]).items():
                assert float(v.min())>0 and float((v.sum(2)-1).abs().max())<1.e-10
                val=metrics(v,ytest)
                rows[k]=dict(zip(('brier','ce','top'),[summarize(m-b) for m,b in zip(val,ref)]))
            out[name]=dict(problem=problem,rows=rows,truth=digest(ytest))
    assert out['vanish']['truth']==out['null']['truth']
    return dict(torch=str(t.__version__),numpy=np.__version__,device=device,backend=DEV,
          cuda=t.version.cuda,seed=SEED,worlds=B,training=N,test=T,setup_s=setup,warm_s=warm,
          fits=fits,results=out,total_s=clock()-begin,private_input=False,activated=False)
if __name__=='__main__':
    assert __debug__
    report=main()
    data=json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    with Path('result.json').open('xb') as f:f.write(data)
    print(json.dumps(dict(bytes=len(data),sha=hashlib.sha256(data).hexdigest(),device=report['device'])))
