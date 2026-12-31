import numpy as np,time
from six_duration import train,predict
from six_devscore import aggregate,save,evaluate
def screen(z,d):
    t=time.monotonic()
    f=z['meta'][:,0]%5
    assert set(f.tolist())=={2,3,4}
    preds={k:np.full((len(f),6),-1,dtype='i4')for k in ('full','frame_only')}
    for a in (4,2,3):
        model=train(z,f!=a)
        for name,key in preds.items():
            w=dict(model)
            if name=='frame_only':
                for k in ('segment','bias'):w[k]=np.zeros_like(model[k])
            for i in np.flatnonzero(f==a):
                s,e=z['offset'][i:i+2]
                if s<e:key[i]=predict(w,z['frames'][s:e])
            print(a,name,evaluate(z['meta'][f==a,2:],key[f==a]),round(time.monotonic()-t,2),flush=True)
    r=aggregate(z['meta'],preds)
    save(d,'duration_dev.json',r)
