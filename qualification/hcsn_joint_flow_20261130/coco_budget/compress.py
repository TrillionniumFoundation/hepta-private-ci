from pathlib import Path
import argparse
from hashlib import sha256
import json
import sys
from time import perf_counter
import numpy as np
import torch

def digest(p):return sha256(p.read_bytes()).hexdigest()
def roots(a):
    vals,vecs=np.linalg.eigh(.5*(a+a.T))
    cutoff=vals[-1]*1e-13
    if vals[0]<-cutoff:raise ValueError("covariance is not positive semidefinite")
    pos=vals>cutoff
    return (vecs[:,pos]*np.sqrt(vals[pos]))@vecs[:,pos].T,(vecs[:,pos]/np.sqrt(vals[pos]))@vecs[:,pos].T

def factors(x,y):
    a=x.T@x/len(x);b=y.T@y/len(y)
    aa,ai=roots(a);bb,bi=roots(b)
    u,s,vh=np.linalg.svd(aa@bb,full_matrices=False)
    r=32
    vx=ai@u[:,:r]*np.sqrt(s[:r]);vy=bi@vh[:r].T*np.sqrt(s[:r])
    _,z=np.linalg.eigh(a+b);pc=z[:,-r:]
    d=np.eye(a.shape[0])-vx@vy.T
    loss=np.trace(d.T@a@d@b)
    np.testing.assert_allclose(loss,np.sum(s[r:]**2),rtol=1e-7,atol=1e-13)
    return dict(x=vx,y=vy,pca=pc,s=s),dict(train_mse=float(loss),train_full_sd=float(np.sqrt(np.trace(a@b))),
        roundoff=abs(float(loss-sum(s[r:]**2))))

def main(root,old,out,mode):
    sys.path.insert(0,str(old))
    from run import data,design,join,norm,SEEDS
    apply,front,freq,scorer,acquire=design(root)
    seal=out/'fit.json';selection=json.loads((old/'selection.json').read_text())
    work=root/'working';bank=work/'direct_heads'
    hs=json.loads((root/'direct/head_seal.json').read_text())
    assert digest(root/'direct/head_seal.json')==selection['head_seal_sha256'] and digest(root/'checkpoints.pt')==hs['weights_bank_sha256']
    panels={'train':(work/'train_dev.npz',0,2048,'ac9d7ec456849d1820e398a14c1485e9c4b96b26c36a8272d6924b98f6cf7d20'),
       'first':(work/'cohort.npz',2304,2816,'e0f1abbbd30cc641590258f49144be41877d4cf4e5b014dc0d1a8567d06e79f8'),
       'second':(work/'external_512.npz',0,512,'f79669ef522ce5e6b3664d41255a3c15adb7cf4eaa6fac27fad44211725bfee0'),
       'third':(root/'wallonly/working/third_512.npz',0,512,'e5bca20409f308541fa31069020259069bc36563d8884e89f7e1cc99574eef5d')}
    stage={'selection':digest(old/'selection.json'),'source':digest(Path(__file__)),'heads':{}}
    if mode=='score':
        frozen=json.loads(seal.read_text())
        assert all(frozen[k]==stage[k] for k in ('selection','source'))
    for name in (['train'] if mode=='fit' else ['first','second','third']):
        path,lo,hi,sha=panels[name];assert digest(path)==sha
        images,text,owner=data(path,lo,hi);w=dict(np.load(bank/'raw.npz'))
        assert digest(bank/'raw.npz')==hs['rows']['raw']['header_sha256']
        tt=perf_counter();a=apply(images.numpy().reshape(len(images),-1),w['wi'],w['bi'])
        b=apply(freq(text.numpy(),2048),w['wt'],w['bt'])
        raw_secs=perf_counter()-tt;report={};pairs={}
        if mode=='score':raw=scorer(a,b,owner)['per_image'];pairs['raw']=raw
        for arm in ('price','transformer'):
            alpha=selection['chosen'][arm+'-bp'];assert 0<alpha<1
            for seed in SEEDS:
                k=f'{arm}-bp-{seed}';key=k+'.npz'
                assert digest(bank/key)==hs['rows'][k]['header_sha256']
                model=acquire(arm,seed,'bp');head=dict(np.load(bank/key))
                t=perf_counter();x=join(a,apply(front(model.img,images),head['wi'],head['bi']),alpha)
                y=join(b,apply(front(model.txt,text),head['wt'],head['bt']),alpha);seconds=perf_counter()-t
                if mode=='fit':
                    start=perf_counter();f,stats=factors(x,y);elapsed=perf_counter()-start;np.savez_compressed(out/key,**f)
                    stage['heads'][k]=dict(**stats,raw_both_towers_seconds=raw_secs,additional_towers_seconds=seconds,
                                         linear_solve_seconds=elapsed,weights_sha256=digest(out/key))
                else:
                    assert digest(out/key)==frozen['heads'][k]['weights_sha256']
                    f=dict(np.load(out/key));pr=x@f['x'];qt=y@f['y'];i=x@f['pca'];j=y@f['pca']
                    true=x@y.T;report[k]={}
                    for m,(left,right) in {'mixed64':(x,y),'direct32':(pr,qt),'normalized32':(norm(pr),norm(qt)),'pca32':(i,j)}.items():
                        arr=scorer(left,right,owner)['per_image']
                        pairs.setdefault(arm+'-'+m,[]).append(arr)
                        report[k][m]=dict(absolute_mse=float(np.mean((true-left@right.T)**2)),r5=float(arr[:,1].mean()))
        if mode=='score':
            for k,v in list(pairs.items()):
                if k!='raw':pairs[k]=np.mean(v,axis=0)
            rng=np.random.default_rng(1825);idx=rng.integers(0,len(images),(4000,len(images)))
            def comparison(a,b):
                d=(pairs[a]-pairs[b])[:,1]
                return dict(mean=float(d.mean()),interval=np.quantile(d[idx].mean(1),[.025,.975]).tolist())
            comp={}
            for arm in ('price','transformer'):
                k=arm+'-direct32'
                comp[k]={b:comparison(k,b) for b in ('raw',arm+'-pca32',arm+'-mixed64')}
            comp['financial_minus_transformer']=comparison('price-direct32','transformer-direct32')
            np.savez_compressed(out/(name+'-per-image.npz'),**pairs)
            (out/(name+'.json')).write_text(json.dumps(dict(panel=name,fit_sha256=digest(seal),rows=report,paired_r5=comp,
                recall={k:v.mean(0).tolist() for k,v in pairs.items()}),indent=2)+'\n')
        print(name,flush=True)
    if mode=='fit':seal.write_text(json.dumps(stage,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('mixed',type=Path);p.add_argument('output',type=Path);p.add_argument('mode',choices=['fit','score'])
    a=p.parse_args();torch.set_num_threads(1)
    with torch.no_grad():main(a.source.resolve(),a.mixed.resolve(),a.output.resolve(),a.mode)
