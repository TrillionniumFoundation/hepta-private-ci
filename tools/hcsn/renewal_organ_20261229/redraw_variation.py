"""Post hoc redraw assignment sensitivity. This is not a new dataset."""
from hashlib import sha256
import json
from pathlib import Path
import argparse
import numpy as np
from hia_q38 import Q
from unseen import check,BLOBS


def stats(a):
    return dict(mean=float(np.mean(a)),min=int(a.min()),max=int(a.max()),
                p05_p50_p95=np.percentile(a,[5,50,95]).tolist())


def sensitivity(first,extra,source):
    for k,h in zip(('tra','tes'),BLOBS,strict=True):
        check(source/('optdigits.'+k),h)
    other,y=(np.loadtxt(source/('optdigits.'+x),delimiter=',',usecols=64,dtype='u1')
             for x in ('tra','tes'))
    with np.load(first,allow_pickle=False) as z, np.load(extra,allow_pickle=False) as r:
        x=z['child']
        noisy=r['child_dense']
        base=x.argmax(1)
        q=(base!=z['no_latent'].argmax(1)) | (np.diff(np.sort(x,axis=1)[:,-2:],axis=1).ravel()<.08)
    a,b=[np.rint(v.astype('f8')*Q).astype('i8') for v in (x,noisy)]
    order=np.random.default_rng(122902).permutation(len(y))[:56*32].reshape(56,32)
    pools=[(np.flatnonzero(y==k),np.flatnonzero(other==k)) for k in range(10)]
    seq=json.loads(Path(__file__).with_name('redraw.json').read_text())['arms']
    out=[]
    params=['targeted','random','two','three','targeted_wrong_pair_1pct','targeted_wrong_pair_5pct']
    for i in range(1024):
        rng=np.random.default_rng(122930+10*i)
        pick=np.random.default_rng(122931+10*i).permutation(q)
        idx=np.empty((len(y),2),dtype='i4')
        for pos,rows in pools:
            idx[pos]=rng.permutation(rows)[:2*len(pos)].reshape(-1,2)
        def read(ix):
            f=(a+b[ix[:,0]])//2
            return f.argmax(1),((2*f+b[ix[:,1]])//4).argmax(1)
        def select(mask,value):
            return np.where(mask,value,base)
        two,three=read(idx)
        methods=[select(q,three),select(pick,three),two,three]
        # Within a subset of requests rotate entire pairs. Affected slots may
        # coincidentally retain the same underlying symbol.
        indices=rng.permutation(np.flatnonzero(q))
        for frac in (.01,.05):
            js=indices[:round(frac*len(indices))]
            alt=idx.copy()
            alt[js]=idx[np.roll(js,1)]
            methods.append(select(q,read(alt)[1]))
        if i==0:
            for k,v in zip(params[:4],methods[:4],strict=True):
                if sha256(v.astype('u1').tobytes()).hexdigest()!=seq[k]['prediction_sha256']:
                    raise ValueError('native mismatch')
        correct=np.asarray(methods)==y
        out.append(np.stack([correct.sum(axis=1),correct[:,order].all(axis=2).sum(axis=1)],axis=1))
    counts=np.array(out,dtype='<i4')
    diff=counts[:,0,1]-counts[:,1,1]
    return dict(scope='Post hoc pairing variation only. Fixed UCI cohorts and task permutation.',
        draws=len(out),sha256=sha256(counts.tobytes()).hexdigest(),first_draw_native_check=True,
        arms={k:dict(symbols=stats(counts[:,j,0]),tasks32=stats(counts[:,j,1]))
              for j,k in enumerate(params)},targeted_minus_random_32=stats(diff),
        targeted_worse_than_random=int((diff<0).sum()),targeted_ties_random=int((diff==0).sum()),
        targeted_worse_than_three=int((counts[:,0,1]<counts[:,3,1]).sum()))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('first','extra','source'):
        p.add_argument(n,type=Path)
    print(json.dumps(sensitivity(**vars(p.parse_args())),indent=2))
