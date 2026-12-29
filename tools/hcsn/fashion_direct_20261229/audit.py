"""Recompute paired statistics from decimal round-trip per-image errors."""
import sys
import json
from pathlib import Path
import numpy as np
from .codec import DOC,pixels,basis,digest,rows,encode,score,paired,check,PINS

ORDER=['plain','bypass','carry','reset','wrong']
PIN_IMAGES='646ed653daeac0061eb507e51424ff75648a12f3f77d5f3f4921a13308929144'
PIN_IDS='5f1dc9a8c4c886b001711701b8da99f06a1e359b19e42e7d9386ed99e6a5fff1'

def review(folder=DOC,image=None):
    ids=np.array(rows(),dtype='<u4')
    check(len(np.unique(ids))==512 and digest(ids[:256].tobytes())==PIN_IDS,'upstream indices')
    if image is not None:
        x=pixels(image)
        check(digest(np.rint(255*x[:256]).astype('u1').tobytes())==PIN_IMAGES,'upstream pixels')
    metrics=[]
    for size,manifest in PINS.items():
        data=json.loads((folder/('result-'+size+'.json')).read_bytes())
        check(data['size']==size and data['manifest']==manifest,'identity')
        for key,trial in data['budgets'].items():
            n=int(key)
            F=basis(n)
            check(trial['tensors']==16+8*data['layers'] and digest(F.tobytes())==trial['basis']['sha256'],'reader')
            for p,result in enumerate(trial['panel']):
                path=folder/result['loss']
                check(digest(path.read_bytes())==result['sha256'],'receipt')
                table=np.loadtxt(path,delimiter=',',skiprows=1)
                span=slice(p*256,(p+1)*256)
                check(table.shape==(256,11) and np.array_equal(ids[span],table[:,0]),'order')
                check((table[:,1:]>=0).all() and (table[:,2::2]<=table[:,1::2]+1e-15).all(),'loss')
                if image is not None:
                    z=encode(x[span],F)[0]
                    check(np.allclose(score(x[span],z,F),table[:,1:3].T,atol=1.e-12,rtol=0),'spatial baseline')
                errs={}
                for i,k in enumerate(ORDER):
                    for j,item in enumerate(['raw','clipped']):
                        a=table[:,1+2*i+j]
                        check(abs(a.mean()-result['metrics'][k][item])<1e-15,'mean')
                    errs[k]=a
                for k in ('plain','bypass','reset','wrong'):
                    delta=paired(errs['carry'],errs[k])
                    check(all(abs(v-result['carry_against'][k][name])<1.e-15 for name,v in delta.items()),'paired')
                support=all(paired(errs['carry'],errs[k])['hi']<0 for k in ['plain','bypass'])
                check(support==result['support'],'decision')
                metrics.append(dict(size=size,n=n,p=p,**{k:v.mean() for k,v in errs.items()},
                    wins=paired(errs['carry'],errs['plain'])['w'],losses=paired(errs['carry'],errs['plain'])['l'],
                    carry_better_than_reset=bool(paired(errs['carry'],errs['reset'])['hi']<0),support=support))
            check(trial['support']==all(u['support'] for u in trial['panel']),'cross panel')
    check(len(metrics)==12,'cases')
    return metrics

if __name__=='__main__':
    print(json.dumps(review(*map(Path,sys.argv[1:])),indent=2,allow_nan=False))
