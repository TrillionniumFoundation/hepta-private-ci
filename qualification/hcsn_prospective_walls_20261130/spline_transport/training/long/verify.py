"""Verify frozen selections, quality, trajectory, and the final full physical graph."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import shutil
import numpy as np
from scipy.special import logsumexp
import torch
import curve

def graph_derivative(net,xy,seed):
    x,y=xy
    # Use only training sequences; a fixed short minibatch retains all 100 frames.
    idx=[0,8,16,24];x=x[:,idx];y=y[idx]
    def objective():return torch.nn.functional.cross_entropy(net(x)[0].mean(0),y)
    params=list(net.parameters());rng=torch.Generator().manual_seed(5040+seed)
    directions=[torch.randn(p.shape,dtype=p.dtype,generator=rng) for p in params]
    length=torch.sqrt(sum(d.square().sum() for d in directions))
    directions=[d/length for d in directions]
    grad=torch.autograd.grad(objective(),params)
    g=float(sum((d*v).sum() for d,v in zip(directions,grad)))
    backup=[p.detach().clone() for p in params]
    h=2e-5;values=[]
    with torch.no_grad():
        for mult in (-2,-1,1,2):
            for p,b,d in zip(params,backup,directions):p.copy_(b+h*mult*d)
            values.append(float(objective()))
        for p,b in zip(params,backup):p.copy_(b)
    fd=(values[0]-8*values[1]+8*values[2]-values[3])/(12*h)
    err=abs(fd-g)
    assert err<3e-6
    return dict(seed=seed,autograd=g,four_point=fd,abs_error=err)

def main():
    p=argparse.ArgumentParser()
    for name in ('stage','train','test','out'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    sys.path.insert(0,str(a.stage));torch.set_num_threads(1);torch.set_num_interop_threads(1)
    selection=json.loads((a.out/'selections.json').read_text());sets=curve.previous.get_data(a.train,a.test)
    rows=[];clock=[];physics=[];gradient_checks=[];max_nll=0.
    for entry in selection:
        seed,arm=entry['seed'],entry['arm'];a.seed=seed;a.arm=arm
        name=f'{seed}-{arm}';sp=a.out/(name+'-selection.json')
        assert hashlib.sha256(sp.read_bytes()).hexdigest()==entry['selection_sha256']
        select=json.loads(sp.read_text())
        devsets=select['budgets']
        idx=min(devsets,key=lambda k:(devsets[k]['dev']['nll'],int(k)))
        assert int(idx)==entry['selected']==select['selected'] and select['verified_24_step_original']
        for k,b in devsets.items():assert hashlib.sha256((a.out/(name+'-'+k+'.pt')).read_bytes()).hexdigest()==b['sha256']
        model,*_=curve.init(a)
        result=json.loads((a.out/(name+'-held.json')).read_text())
        for k,r in result['checkpoints'].items():
            model.load_state_dict(torch.load(a.out/(name+'-'+k+'.pt'),weights_only=True))
            replay=curve.previous.evaluate(model,sets[2]);ref=r['metrics']
            assert replay['logits']==ref['logits'] and list(ref['labels'])==sets[2][1].tolist()
            z=np.array(ref['logits']);y=np.array(ref['labels']);cf=np.zeros((4,4),dtype=int)
            np.add.at(cf,(y,z.argmax(1)),1);assert cf.tolist()==r['confusion']
            nll=np.mean(logsumexp(z,axis=1)-z[np.arange(len(y)),y]);max_nll=max(max_nll,float(abs(nll-ref['nll'])))
            assert bool(cf.trace()>=30 and cf.diagonal().min()>=5)==r['coverage_target']
            rows.append(dict(seed=seed,arm=arm,step=int(k),selected=k==idx,held_correct=r['metrics']['correct'],held_nll=float(nll),
                        class_correct=cf.diagonal().tolist(),gate=r['coverage_target'],dev_nll=devsets[k]['dev']['nll'],
                        dev_correct=devsets[k]['dev']['correct'],train_to_step=devsets[k]['optim_seconds']))
        clock.append(dict(seed=seed,arm=arm,fit_and_select_cold=entry['process_seconds'],all_384_optim_seconds=select['fit_optim_seconds']))
        model.load_state_dict(torch.load(a.out/(name+'-'+idx+'.pt'),weights_only=True))
        gradient_checks.append(dict(arm=arm,step=int(idx),**graph_derivative(model,sets[0],seed)))
        if arm=='banded':
            with tempfile.TemporaryDirectory() as tmp:
                tmp=Path(tmp)
                shutil.copyfile(a.out/(name+'-'+idx+'.pt'),tmp/(name+'.pt'))
                other=argparse.Namespace(out=tmp,seed=seed,stage=a.stage)
                physics.append(dict(selected_step=int(idx),**curve.previous.compare(other,sets)))
    assert max_nll<1e-12
    return dict(verification='all archived logits bitwise reproduced for selected and fixed-384 weights',rows=rows,
                clocks=clock,physics_at_original_selected_weights=physics,full_graph_gradient_checks=gradient_checks,independently_recomputed_nll_max_error=max_nll)
if __name__=='__main__':print(json.dumps(main(),indent=2))
