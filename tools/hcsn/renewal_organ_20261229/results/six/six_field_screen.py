"""Development-only estimation and paired evaluation."""
import numpy as np,time
from six_field import expand,child,summary
from six_viterbi import decode
from six_states import marks,statistics,weights
from six_devscore import evaluate,aggregate,save
def trial(z,core,d,modes=('hboth','eboth','hdiff','ediff','sdiff','rsum'),folds=(4,),config=((9,.08,.18),),params=()):
    t=time.monotonic()
    f=z['meta'][:,0]%5
    assert set(f.tolist())=={2,3,4}
    c=child(core,*params)
    save(d,'delta.json',summary(core,c))
    vec=expand(c,z['frames'],z['offset'],modes)
    print('features',round(time.monotonic()-t,2),flush=True)
    models={}
    for a in folds:
        for h in sorted({c[0]for c in config}):
            tags,prior=marks(z,f!=a,h)
            for name,x in vec.items():
                stats=statistics(x,tags,h)
                for terms,reg,temp in config:
                    if terms!=h:continue
                    key='%s_%s_%.4g_%.4g'%(name,h,reg,temp)
                    w=dict(prior,emit=weights(*stats,reg))
                    y=decode(w,x,z['offset'],f==a,temp)
                    pred=models.setdefault(key,np.full((len(f),6),-1,dtype='i4'))
                    pred[f==a]=y[f==a]
                    print(a,key,evaluate(z['meta'][f==a,2:],pred[f==a]),round(time.monotonic()-t,2),flush=True)
    sel=np.isin(f,folds)
    score=aggregate(z['meta'][sel],{k:y[sel]for k,y in models.items()})
    save(d,'trial.json',score)
