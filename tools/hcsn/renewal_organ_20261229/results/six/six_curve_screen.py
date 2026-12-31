"""Train speakers only. No gradient, pretraining or forced-alignment data at inference."""
import numpy as np,time
from six_field import expand,child
from six_curve import fit,decode
from six_devscore import evaluate,aggregate,save
def trial(z,core,d,modes=('hdiff','ediff'),folds=(4,),config=((9,.08,.35,20,.25,1.),(12,.08,.27,20,.25,1.),(9,.08,.35,32,.1,1.))):
    t=time.monotonic()
    f=z['meta'][:,0]%5
    assert set(f.tolist())=={2,3,4}
    vec=expand(child(core),z['frames'],z['offset'],modes)
    print('features',round(time.monotonic()-t,2),flush=True)
    models={}
    for a in folds:
        for name,x in vec.items():
            for h,reg,temp,rank,shrink,alpha in config:
                key='%s_%s_%.4g_%.4g_%s_%.4g_%.4g'%(name,h,reg,temp,rank,shrink,alpha)
                w=fit(x,z,f!=a,h,reg,rank,shrink)
                y=decode(x,z['offset'],f==a,w,temp,alpha)
                pred=models.setdefault(key,np.full((len(f),6),-1,dtype='i4'))
                pred[f==a]=y[f==a]
                print(a,key,evaluate(z['meta'][f==a,2:],pred[f==a]),round(time.monotonic()-t,2),flush=True)
    sel=np.isin(f,folds)
    score=aggregate(z['meta'][sel],{k:y[sel]for k,y in models.items()})
    save(d,'curve.json',score)
