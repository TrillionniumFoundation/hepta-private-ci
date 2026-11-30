"""A direct numerical write to the actual four-way affine head of the full HCSN."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
import torch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'long'));import curve
prev=curve.previous

def get_features(net,x):
    features=[]
    def collect(mod,args):features.append(args[0])
    hook=net.head.register_forward_pre_hook(collect)
    try:
        with torch.no_grad():net(x)
    finally:hook.remove()
    assert len(features)==100
    return torch.stack(features).mean(0).numpy()

def prepare(a):
    from torch_banded import native
    t=time.perf_counter();native();comp=time.perf_counter()-t
    net=prev.make_model(a.seed,None);parent=None
    if a.arm=='trained':
        choices=json.loads((a.long/'selections.json').read_text())
        parent=next(v for v in choices if v['seed']==a.seed and v['arm']=='banded')
        st=parent['selected'];file=a.long/f'{a.seed}-banded-{st}.pt'
        assert hashlib.sha256(file.read_bytes()).hexdigest()==parent['weights'][str(st)]
        net.load_state_dict(torch.load(file,weights_only=True))
    net.requires_grad_(False)
    return net,comp,parent

def metrics(z,y):
    z=np.ascontiguousarray(z)
    t=torch.from_numpy(z);yy=torch.as_tensor(y)
    return {'nll':torch.nn.functional.cross_entropy(t,yy).item(),'n':len(y),'correct':int((t.argmax(1)==yy).sum()),'logits':z.tolist(),'labels':yy.tolist()}

def fit(a):
    xy=curve.train_only(a.train);net,comp,parent=prepare(a)
    frozen={k:v.clone() for k,v in net.state_dict().items() if not k.startswith('head.')}
    t=time.perf_counter();f=get_features(net,xy[0][0]);d=get_features(net,xy[1][0]);feature_sec=time.perf_counter()-t
    mean=f.mean(0);sd=np.maximum(f.std(0),1e-10);x=(f-mean)/sd
    lab=np.eye(4)[xy[0][1].numpy()]
    center=lab.mean(0);S=x.T@x;rhs=x.T@(lab-center)
    candidates={};coefs={};t=time.perf_counter()
    for lam in (.1,1.,10.,100.):
        beta=np.linalg.solve(S+lam*np.eye(16),rhs)
        weight=4*beta.T/sd;bias=4*center-weight@mean
        z=d@weight.T+bias
        candidates[lam]=metrics(z,xy[1][1].numpy())
        coefs[lam]=(weight,bias)
    best=min(candidates,key=lambda z:(candidates[z]['nll'],z));solve_sec=time.perf_counter()-t
    with torch.no_grad():
        w,b=coefs[best];net.head.weight.copy_(torch.from_numpy(w));net.head.bias.copy_(torch.from_numpy(b))
    dev=prev.evaluate(net,xy[1]);err=float(abs(np.array(dev['logits'])-candidates[best]['logits']).max())
    if err>=2e-10:raise ArithmeticError('direct head does not reproduce analytical logits')
    assert all(torch.equal(v,net.state_dict()[k]) for k,v in frozen.items())
    file=a.out/f'{a.seed}-{a.arm}.pt';torch.save(net.state_dict(),file)
    return dict(seed=a.seed,arm=a.arm,selected=best,dev=dev,candidates=candidates,
                source_parent=parent,compiler_seconds=comp,extraction_seconds=feature_sec,
                ridge_and_dev_seconds=solve_sec,unmodified_trunk_tensor_count=len(frozen),hidden_gradient_steps=0,
                written_head_parameters=68,dev_logit_error=err,feature_rank=int(np.linalg.matrix_rank(x)),
                weights_sha256=hashlib.sha256(file.read_bytes()).hexdigest())

def main():
    p=argparse.ArgumentParser()
    for k in ('stage','train','test','out','long'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--mode',default='run',choices=['run','fit','score']);p.add_argument('--seed',type=int,default=41);p.add_argument('--arm',default='random')
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    if a.mode=='run':
        flags=[]
        for key in ('stage','train','test','out','long'):flags+=['--'+key,str(getattr(a,key))]
        order=[(s,arm) for i,s in enumerate((41,83,127)) for arm in (('random','trained') if i%2==0 else ('trained','random'))]
        seals=[]
        for seed,arm in order:
            t=time.perf_counter();subprocess.run([sys.executable,__file__,*flags,'--mode','fit','--seed',str(seed),'--arm',arm],check=True)
            sec=time.perf_counter()-t;r=json.loads((a.out/f'{seed}-{arm}-fit.json').read_text())
            seals.append(dict(seed=seed,arm=arm,fit_dev_cold=sec,weights_sha256=r['weights_sha256'],selected=r['selected']))
        (a.out/'seal.json').write_text(json.dumps(seals,indent=2)+'\n');scores=[]
        for seed,arm in order:
            t=time.perf_counter();subprocess.run([sys.executable,__file__,*flags,'--mode','score','--seed',str(seed),'--arm',arm],check=True)
            scores.append(dict(seed=seed,arm=arm,score_cold=time.perf_counter()-t))
        (a.out/'score-clocks.json').write_text(json.dumps(scores,indent=2)+'\n')
        return
    for k,b in prev.PINS.items():assert prev.blob((a.stage/k).read_bytes())==b
    sys.path.insert(0,str(a.stage))
    if a.mode=='fit':r=fit(a);path=a.out/f'{a.seed}-{a.arm}-fit.json'
    else:
        f=a.out/f'{a.seed}-{a.arm}.pt';checks=json.loads((a.out/'seal.json').read_text())
        pin=next(v for v in checks if v['seed']==a.seed and v['arm']==a.arm)
        assert hashlib.sha256(f.read_bytes()).hexdigest()==pin['weights_sha256']
        net=prev.make_model(a.seed,None);net.load_state_dict(torch.load(f,weights_only=True))
        xy=prev.get_data(a.train,a.test);r=prev.evaluate(net,xy[2]);r['confusion']=curve.confusion(r)
        r['coverage_target']=bool(r['correct']>=30 and min(r['confusion'][i][i] for i in range(4))>=5)
        path=a.out/f'{a.seed}-{a.arm}-held.json'
    path.write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
