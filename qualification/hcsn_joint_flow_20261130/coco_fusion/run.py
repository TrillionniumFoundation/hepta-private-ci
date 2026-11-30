"""Frozen COCO pair calibration and additional-view test through the original towers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
import torch

SEEDS=(17,41,73)
ARMS=('price-bp','price-random','transformer-bp','transformer-random')
GRID=(0.,.1,.25,.5,.75,1.)
def digest(path):return sha256(path.read_bytes()).hexdigest()
def design(root):
    sys.path[:0]=[str(root/'direct'),str(root)]
    from heads import apply_head,front,token_frequencies
    from fit import scores
    from fit_only import acquire_model
    return apply_head,front,token_frequencies,scores,acquire_model

def norm(a):return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-12)
def join(a,b,alpha):
    if alpha==0:return a
    if alpha==1:return b
    return np.concatenate((np.sqrt(1-alpha)*a,np.sqrt(alpha)*b),axis=1)
def data(path,lo,hi):
    with np.load(path) as f:
        target=f['owners'];mask=(target>=lo)&(target<hi)
        return torch.from_numpy(f['images'][lo:hi]),torch.from_numpy(f['captions'][mask].astype('int64')),target[mask]-lo

def evaluate(root,mode,out):
    apply, front, frequencies, scores, acquire=design(root)
    work=root/'working';bank=work/'direct_heads';seal=json.loads((root/'direct/head_seal.json').read_text())
    for key,v in seal['rows'].items():
        assert digest(bank/(key+'.npz'))==v['header_sha256']
    assert digest(root/'checkpoints.pt')==seal['weights_bank_sha256']
    panels={'dev':('train_dev.npz',2048,2304,'ac9d7ec456849d1820e398a14c1485e9c4b96b26c36a8272d6924b98f6cf7d20'),
        'first':('cohort.npz',2304,2816,'e0f1abbbd30cc641590258f49144be41877d4cf4e5b014dc0d1a8567d06e79f8'),
        'second':('external_512.npz',0,512,'f79669ef522ce5e6b3664d41255a3c15adb7cf4eaa6fac27fad44211725bfee0'),
        'third':('../wallonly/working/third_512.npz',0,512,'e5bca20409f308541fa31069020259069bc36563d8884e89f7e1cc99574eef5d')}
    prec=json.loads((root/'direct/results.json').read_text())
    devfile=out/'selection.json';dev={} if mode=='select' else json.loads(devfile.read_text())
    if mode!='select':
        assert dev['implementation_sha256']==digest(Path(__file__)) and dev['head_seal_sha256']==digest(root/'direct/head_seal.json')
    for panel in (['dev'] if mode=='select' else ['first','second','third']):
        filename,lo,hi,sha=panels[panel];path=work/filename
        assert digest(path)==sha
        images,tokens,owners=data(path,lo,hi)
        raw=dict(np.load(bank/'raw.npz'))
        start=perf_counter()
        a=images.numpy().reshape(len(images),-1)
        b=frequencies(tokens.numpy(),2048)
        raw_i=apply(a,raw['wi'],raw['bi']);raw_t=apply(b,raw['wt'],raw['bt'])
        times={'raw':perf_counter()-start}; views={'raw16':[(norm(raw_i[:,:16]),norm(raw_t[:,:16]))]}
        for arm in ARMS:
            views[arm]=[]
            model,origin=arm.split('-')
            for seed in SEEDS:
                m=acquire(model,seed,origin);key=f'{arm}-{seed}';w=dict(np.load(bank/(key+'.npz')))
                start=perf_counter()
                x=apply(front(m.img,images),w['wi'],w['bi']);y=apply(front(m.txt,tokens),w['wt'],w['bt'])
                times[key]=perf_counter()-start; views[arm].append((x,y))
        base=scores(raw_i,raw_t,owners); rows={};all_per={}
        replay={}
        for k,representations in views.items():
            grid=GRID if mode=='select' else (dev['chosen'][k],)
            for alpha in grid:
                r=[scores(join(raw_i,im,alpha),join(raw_t,tx,alpha),owners) for im,tx in representations]
                rows.setdefault(k,{})[str(alpha)]=np.mean([x['mean'] for x in r],axis=0).tolist()
                all_per[k]=np.mean([x['per_image'] for x in r],axis=0)
            if panel in ('first','second') and k!='raw16':
                old=prec['panels']['original' if panel=='first' else 'new']['rows']
                replay[k]=max(float(abs(np.array(old[f'{k}-{s}']['mean'])-scores(xx,yy,owners)['mean']).max())
                                for s,(xx,yy) in zip(SEEDS,representations))
                assert replay[k]<1e-12
        if mode=='select':
            chosen={key:min(GRID,key=lambda alpha:(-scan[str(alpha)][1],alpha)) for key,scan in rows.items()}
            devfile.write_text(json.dumps(dict(implementation_sha256=digest(Path(__file__)),head_seal_sha256=digest(root/'direct/head_seal.json'),
                chosen=chosen,dev_scores=rows,seconds=times,dev_sha256=sha),indent=2)+'\n')
        else:
            all_per['raw']=base['per_image']
            rng=np.random.default_rng(8012);idx=rng.integers(0,len(images),(4000,len(images)))
            def paired(a,b):
                d=(all_per[a]-all_per[b])[:,1]
                return dict(mean=float(d.mean()),ci=np.quantile(d[idx].mean(1),[.025,.975]).tolist())
            effects={k:{j:paired(k,j) for j in ['raw','raw16','price-random','transformer-bp'] if k!=j} for k in views}
            prior_raw=0.
            if panel in ('first','second'):
                old=prec['panels']['original' if panel=='first' else 'new']['rows']['raw']['mean']
                prior_raw=float(abs(np.asarray(old)-base['mean']).max());assert prior_raw<1e-12
            np.savez_compressed(out/(panel+'-per-image.npz'),**all_per)
            report=dict(panel=panel,panel_sha256=sha,selection_sha256=digest(devfile),image_count=len(images),caption_count=len(tokens),
                base=base['mean'].tolist(),rows=rows,fit_free_extraction_seconds=times,paired_R5=effects,replay_error=replay,raw_replay_error=prior_raw)
            (out/(panel+'.json')).write_text(json.dumps(report,indent=2)+'\n')
        print(panel,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('mode',choices=['select','score']);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.mkdir(exist_ok=True);torch.set_num_threads(1)
    with torch.no_grad():evaluate(a.source.resolve(),a.mode,a.output)
