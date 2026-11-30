"""Compare selected analytic recurrent graphs and fixed-weight forward interventions."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np
import torch
import fit
import port

def load_json(p):return json.loads(p.read_text())

def quantiles(z):
    return dict(zip(('min','p05','median','p95','max'),np.quantile(np.concatenate(z),[0,.05,.5,.95,1]).tolist()))

def diagnostics(net,x,y,kind):
    mixed=kind in ('first_off','second_off')
    port.set_kind(net,'a2' if mixed else kind)
    if mixed:net.cells[0 if kind=='first_off' else 1].event_kind='off'
    observed=[]
    for cell in net.cells:
        store={k:[] for k in ('q','input_term','start','drift')}
        def collect(q,t,a,b,bins=store):
            for k,v in zip(bins,(q,t,a,b)):bins[k].append(v.detach().numpy().reshape(-1))
        cell.collect=collect
        observed.append(store)
    with torch.no_grad():z=net(x)[0].mean(0)
    result=fit.transfer.report(z,y)
    if kind!='off':
        result['layer_distributions']=[{k:quantiles(v) for k,v in d.items()} for d in observed if d['q']]
    return result

def main():
    p=argparse.ArgumentParser()
    for k in ('stage','base','data','out','result'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    paths=Path(__file__).resolve().parents[2]/'long'/'verify.py'
    spec=importlib.util.spec_from_file_location('parent_graph_check',paths)
    ref=importlib.util.module_from_spec(spec);spec.loader.exec_module(ref)
    sys.path.insert(0,str(a.stage))
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    train,dev,_=fit.transfer.data(a,False);x,y=fit.transfer.data(a,True)
    seal=load_json(a.out/'seal.json');clocks=load_json(a.out/'score-clocks.json')
    rows=[];forces=[];pred={};nll={};quant={}
    for row in seal:
        a.seed=row['seed'];a.arm=row['arm'];nm=f'{a.seed}-{a.arm}'
        weight=a.out/(nm+'.pt');assert fit.transfer.digest(weight)==row['sha256']
        devlog=load_json(a.out/(nm+'-fit.json'));candidates=devlog['checks']
        assert int(min(candidates,key=lambda k:(candidates[k]['dev']['nll'],int(k))))==row['selected']
        net=fit.make(a);net.load_state_dict(torch.load(weight,weights_only=True))
        with torch.no_grad():z=net(x)[0].mean(0)
        actual=load_json(a.out/(nm+'-score.json'))
        assert z.tolist()==actual['logits'] and actual['labels']==y.tolist()
        pred[a.seed,a.arm]=z.argmax(1).numpy()
        zv=z.numpy();yv=y.numpy();nll[a.seed,a.arm]=np.logaddexp.reduce(zv,axis=1)-zv[np.arange(len(yv)),yv]
        g=ref.graph_derivative(net,train,a.seed)
        if a.arm=='off':
            old=load_json(a.base/f'{a.seed}-banded-score.json')
            assert old['logits']==actual['logits']
        r={k:actual[k] for k in ('correct','nll','macro_recall','per_class_recall','gate','confusion')}
        cost=next(v['process_seconds'] for v in clocks if (v['seed'],v['arm'])==(a.seed,a.arm))
        rows.append(dict(**r,seed=a.seed,arm=a.arm,selected=row['selected'],cold_fit_dev=row['process_seconds'],
                         cold_score=cost,params=devlog['params'],graph_directional_derivative=g))
        if a.arm=='a2':
            for kind in ('a2','independent','off','first_off','second_off'):
                m=diagnostics(net,x,y,kind)
                if kind=='a2':assert m['logits']==actual['logits']
                dz=np.abs(np.array(m['logits'])-zv).max()
                m.pop('logits');m.pop('labels')
                if 'layer_distributions' in m:quant[a.seed,kind]=m['layer_distributions']
                forces.append(dict(seed=a.seed,new_kind=kind,max_abs_logit_change=float(dz),
                    changed_decisions=int(np.sum(np.argmax(diag_logits(net,x),axis=1)!=pred[a.seed,a.arm])),**m))
    rng=np.random.default_rng(21239)
    idx=np.concatenate([rng.choice(np.where(y.numpy()==k)[0],size=(10000,int((y==k).sum())),replace=True) for k in range(4)],1)
    pairs=[];gates=[]
    for comp in ('off','independent'):
        diff=np.stack([(pred[s,'a2']==y.numpy()).astype(float)-(pred[s,comp]==y.numpy()).astype(float) for s in fit.transfer.SEEDS])
        loss=np.stack([nll[s,'a2']-nll[s,comp] for s in fit.transfer.SEEDS])
        wins=(diff.sum(1)>0)&(loss.mean(1)<0)
        gates.append(dict(against=comp,by_seed_wins=wins.tolist(),
                          nll_by_seed=loss.mean(1).tolist(),conditional_benefit=bool(wins.sum()>=2 and max(loss.mean(1))<=.02)))
        for which,ar in [('accuracy',diff),('nll',loss)]:
            q=ar.mean(0);pairs.append(dict(against=comp,metric=which,delta=float(q.mean()),
                stratified_descriptive_interval=np.quantile(q[idx].mean(1),[.025,.975]).tolist()))
    all_grad=max(v['graph_directional_derivative']['abs_error'] for v in rows)
    assert all_grad<1e-6
    a.result.write_text(json.dumps(dict(rows=rows,interventions=forces,paired=pairs,gates=gates,
            maximum_full_graph_gradient_error=all_grad),indent=2)+'\n')

def diag_logits(net,x):
    for c in net.cells:c.collect=None
    with torch.no_grad():return net(x)[0].mean(0).numpy()
if __name__=='__main__':main()
