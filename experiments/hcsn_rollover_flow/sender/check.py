"""Offline verification, with optional actor-held-out perturbation probes."""
from pathlib import Path
import argparse
import itertools
import numpy as np
from joint.check import read
from joint.frame import data
from joint.inference import comparisons
from . import compare,feedback,allocation
from .codec import RATES,MODES,roundtrip


def close(a,b):
    np.testing.assert_allclose(a,b,atol=1e-10,rtol=0.)


def group(root,prefix,pairs,nmodels):
    info=read(root/(prefix+'summary.csv'))
    raw=read(root/(prefix+'actors.csv'))
    assert len(info)==nmodels and len(raw)==27*nmodels
    bank={}
    for r in raw:
        block=bank.setdefault(r['model'],np.full((27,2),np.nan))
        i=int(r['actor'])
        assert np.isnan(block[i]).all() and i>=0
        block[i]=float(r['accuracy']),float(r['risk'])
    assert set(bank)==set(r['model']for r in info)
    for r in info:
        x=bank[r['model']]
        assert int(r['actors'])==27 and int(r['n'])==540
        assert np.isfinite(x).all() and (x>=0).all() and (x[:,0]<=1).all()
        close(x[:,0]*20,np.rint(x[:,0]*20))
        close(x.mean(0),[float(r['accuracy']),float(r['risk'])])
    records=read(root/((prefix[:-1] or 'codec')+'.csv'))
    for r in records:
        name=r['model'] if 'model'in r else r['mode']+r['bits']
        b=int(name[-1])
        assert int(r['bytes'])==20+(220*b+7)//8 and float(r['check'])<1e-10
        close(bank[name][:,0].sum()*20,int(r['correct']))
    assert len(records)=={'':32,'feedback_':20,'allocation_':27}[prefix]
    paired=read(root/(prefix+'paired.csv'))
    for a,b in zip(comparisons('all',bank,pairs),paired,strict=True):
        for key,val in a.items():
            if isinstance(val,str):
                assert val==b[key]
            else:
                close(val,float(b[key]))
    return bank


def dp(root):
    costs=read(root/'allocation_train.csv')
    locks=read(root/'allocation_lock.csv')
    assert len(costs)==540 and len(locks)==27
    for row in locks:
        k=row['mode']
        C=np.full((20,9),np.nan)
        for r in costs:
            if r['mode']==k:
                wt=float(r['weight'])if row['method']=='weighted'else 1.
                C[int(r['channel']),int(r['bits'])]=wt*float(r['cost'])
        assert np.isfinite(C).all()
        b=int(row['budget'])
        bits=np.array([int(row[f'b{i:02}'])for i in range(20)])
        assert bits.sum()==20*b and bits[:10].sum()==int(row['audio_bits'])
        assert bits[10:].sum()==int(row['video_bits'])
        if row['method']=='uniform':
            assert (bits==b).all()
        else:
            assert np.array_equal(bits,allocation.allocate(C,20*b))
        close(float(row['cost']),C[np.arange(20),bits].sum())
    C=np.random.default_rng(3).random((5,4))
    for b in range(16):
        alt=[C[np.arange(5),np.array(x)].sum() for x in itertools.product(range(4),repeat=5)
             if sum(x)==b]
        close(min(alt),C[np.arange(5),allocation.allocate(C,b)].sum())


def check(root,inputs):
    a=group(root,'',compare.PAIRS,33)
    f=group(root,'feedback_',feedback.PAIRS,28)
    g=group(root,'allocation_',allocation.PAIRS,27)
    for k in set(a)&set(f):
        close(a[k],f[k])
    for m in allocation.MODES:
        for b in allocation.BUDGETS:
            ref=f[('fb_'if m!='innovation'else '')+m+str(b)]
            close(g['uniform/'+m+str(b)],ref)
    ref=next(r for r in read(compare.HERE.parent/'joint'/'summary.csv')
             if r['split']=='all' and r['model']=='stats/sum')
    close(a['raw'].mean(0),[float(ref['accuracy']),float(ref['risk'])])
    drift=read(root/'drift.csv')
    assert len(drift)==72
    for r in drift:
        assert float(r['check'])<1e-10
        if r['step']=='1':
            close(float(r['current']),float(r['total']))
        if r['mode']=='leak':
            close(float(r['adaptation']),0)
    dp(root)
    if inputs:
        x,y,_=data(inputs)
        x=x[:100]
        alt=x.copy()
        alt[90:]=x[90:][:,::-1]
        for fn,modes in [(roundtrip,MODES),(feedback.feedback,feedback.MODES)]:
            for mode in modes:
                z,_,span=fn(x,mode,2,80)
                z2,_,span2=fn(alt,mode,2,80)
                close(z[:90],z2[:90])
                close(span,span2)
                close(compare.readout(z,y[:80])[:10],compare.readout(z2,y[:80])[:10])
    print('Verified scalar, feedback, and allocation summaries and paired tests.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=compare.HERE)
    p.add_argument('--inputs',type=Path)
    args=p.parse_args()
    check(args.output,args.inputs)
