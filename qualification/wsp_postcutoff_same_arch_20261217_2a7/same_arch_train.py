"""Frozen architecture controlled diagnostic, independent of upstream optimizer."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import time
import types
import numpy as np

ROOT=Path(__file__).resolve().parent
UP=ROOT/'upstream'
OUT=ROOT/'same_arch'
OUT.mkdir(exist_ok=True)
pkg=types.ModuleType('wspml');pkg.__path__=[str(UP/'wspml')];sys.modules['wspml']=pkg
from wspml.net import MLP,softmax
from wspml.prep import Preprocessor
from wspml.finetune import random_like
sys.path.insert(0,str(UP/'bench'))
import datasets as dsets
from reproduce import scores,verify_source,hash_file

def loss_grad(net,X,y):
    hs=[X];zs=[]
    for w,b in zip(net.W[:-1],net.b[:-1]):
        z=hs[-1]@w.T+b;zs.append(z)
        if net.act=='relu':h=np.maximum(z,0)
        elif net.act=='tanh':h=np.tanh(z)
        elif net.act=='sigmoid':h=1/(1+np.exp(-np.clip(z,-60,60)))
        else:raise ValueError(net.act)
        hs.append(h)
    logits=hs[-1]@net.W[-1].T+net.b[-1]
    scaled=logits-logits.max(axis=1,keepdims=True)
    loss=float(np.mean(np.log(np.exp(scaled).sum(axis=1))-scaled[np.arange(len(y)),y]))
    delta=softmax(logits);delta[np.arange(len(y)),y]-=1;delta/=len(y)
    gw=[None]*len(net.W);gb=[None]*len(net.b)
    for l in range(len(net.W)-1,-1,-1):
        gw[l]=delta.T@hs[l];gb[l]=delta.sum(axis=0)
        if l:
            delta=delta@net.W[l]
            if net.act=='relu':delta*=zs[l-1]>0
            elif net.act=='tanh':delta*=1-hs[l]**2
            else:delta*=hs[l]*(1-hs[l])
    return loss,gw+gb,logits

def verify_gradient():
    rng=np.random.default_rng(719)
    out=[]
    for act in ['relu','tanh','sigmoid']:
        net=MLP(W=[rng.normal(size=(4,3)),rng.normal(size=(3,4)),rng.normal(size=(2,3))],
                b=[rng.normal(size=4),rng.normal(size=3),rng.normal(size=2)],act=act)
        X=rng.normal(size=(7,3));y=rng.integers(0,2,size=7)
        loss,gs,logits=loss_grad(net,X,y)
        np.testing.assert_array_equal(net.forward(X),logits)
        for k in range(12):
            dirs=[rng.normal(size=a.shape) for a in net.W+net.b]
            norm=np.sqrt(sum(np.sum(a*a) for a in dirs));dirs=[a/norm for a in dirs]
            eps=1e-5
            plus=copy.deepcopy(net);minus=copy.deepcopy(net)
            for a,b,d in zip(plus.W+plus.b,minus.W+minus.b,dirs):a+=eps*d;b-=eps*d
            numeric=(loss_grad(plus,X,y)[0]-loss_grad(minus,X,y)[0])/(2*eps)
            analytic=float(sum(np.sum(g*d) for g,d in zip(gs,dirs)))
            err=abs(numeric-analytic)
            assert err<1e-7,(act,k,err)
            out.append({'act':act,'direction':k,'analytic':analytic,'central_difference':numeric,'absolute_error':err})
    return out

def train(net,X,y,Xte,yte,steps,path):
    net=copy.deepcopy(net)
    pars=net.W+net.b;m=[np.zeros_like(p) for p in pars];v=[np.zeros_like(p) for p in pars]
    rows=[];probs={};t0=time.perf_counter()
    for t in range(201):
        loss,gs,logits=loss_grad(net,X,y)
        if t in steps:
            p=softmax(net.forward(Xte))[:,1]
            rows.append({'step':t,'train_loss':loss,'train_accuracy':float(np.mean(logits.argmax(1)==y)),
                         'test':scores(yte,p),'elapsed_seconds':time.perf_counter()-t0,'python':sys.version,'numpy':np.__version__})
            probs[f'step{t}']=p
        if t==200:break
        k=t+1
        for a,g,mi,vi in zip(pars,gs,m,v):
            mi*=.9;mi+=.1*g;vi*=.999;vi+=.001*g*g
            update=.003*(mi/(1-.9**k))/(np.sqrt(vi/(1-.999**k))+1e-8)
            if k==1:np.testing.assert_allclose(update,.003*g/(np.abs(g)+1e-8),rtol=1e-12,atol=1e-14)
            a-=update
    net.save(path/'final.npz');loaded=MLP.load(path/'final.npz')
    np.testing.assert_array_equal(softmax(loaded.forward(Xte))[:,1],probs['step200'])
    np.savez_compressed(path/'predictions.npz',y=yte,**probs)
    return rows

def main():
    t0=time.perf_counter();checked=verify_source()
    protocol=json.loads((ROOT/'PROTOCOL_II.json').read_text())
    check=verify_gradient();(OUT/'gradient_check.json').write_text(json.dumps(check,indent=2)+'\n')
    results=[]
    for task in protocol['tasks']:
      base=dsets.load(task)
      for ds in [base,dsets.blind(base)]:
       for split in protocol['splits']:
        key=f'fresh-{ds.name}-s{split}'
        Xtr,Xte,ytr,yte=dsets.split(ds,split,32)
        cls=np.unique(ytr);yi=np.searchsorted(cls,ytr);yt=np.searchsorted(cls,yte)
        prep=Preprocessor().fit(Xtr);ztr=prep.transform(Xtr);zte=prep.transform(Xte)
        net=MLP.load(ROOT/'run'/key/'weights.npz')
        for tag,seed in [('wsp_init',None)]+[('random_init',s+1000*split) for s in [17,29,43]]:
            label=tag if seed is None else f'{tag}-{seed}'
            path=OUT/key/label;path.mkdir(parents=True,exist_ok=True)
            start=net if seed is None else random_like(net,seed)
            start.save(path/'initial.npz')
            trajectory=train(start,ztr,yi,zte,yt,protocol['report_steps'],path)
            row={'dataset':ds.name,'split':split,'arm':tag,'seed':seed,'architecture':net.sizes,
                 'act':net.act,'n_params':net.n_params,'trajectory':trajectory}
            (path/'record.json').write_text(json.dumps(row,indent=2)+'\n');results.append(row)
        print(json.dumps({'completed':key}),flush=True)
    summary={}
    for ds in sorted({r['dataset'] for r in results}):
        summary[ds]={}
        for arm in ['wsp_init','random_init']:
            rows=[r for r in results if r['dataset']==ds and r['arm']==arm]
            summary[ds][arm]={}
            for step in protocol['report_steps']:
                points=[next(x for x in r['trajectory'] if x['step']==step) for r in rows]
                summary[ds][arm][str(step)]={m:float(np.mean([p['test'][m] for p in points])) for m in ['auc','accuracy','brier']}
                summary[ds][arm][str(step)]['train_loss']=float(np.mean([p['train_loss'] for p in points]))
    receipt={'n_runs':len(results),'optimizer':'NumPy float64 Adam, 200 full-batch updates',
             'n_gradient_checks':len(check),'max_gradient_abs_error':max(p['absolute_error'] for p in check),
             'all_checkpoint_reload_predictions_bitwise_match':True,
             'source_files_before':checked,'source_files_after':verify_source(),
             'protocol_sha256':hash_file(ROOT/'PROTOCOL_II.json'),'runner_sha256':hash_file(__file__),
             'elapsed_seconds':time.perf_counter()-t0,'python':sys.version,'numpy':np.__version__}
    for name,obj in [('records.json',results),('SUMMARY.json',summary),('EXECUTION_RECEIPT.json',receipt)]:
        (OUT/name).write_text(json.dumps(obj,indent=2)+'\n')
    print(json.dumps({'summary':summary,'receipt':receipt},indent=2))

if __name__=='__main__':main()
