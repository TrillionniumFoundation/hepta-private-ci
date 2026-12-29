"""Independent CPU preflight. Only synthetic four-point directional probes."""
from pathlib import Path
import sys,hashlib,json
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.with_name("causal_stem_20261229")))
from infer import verified_model
Q=2**24

def data(positive):
    x=np.zeros((1,5,32),'<f4')
    x[0,:,0]=(1 if positive else -1)*(Q//4+12345+455*np.arange(5))/Q
    x[0,:,4]=1
    x[0,:,8]=.125
    x[0,:,12]=1
    x[0,:,16:20]=1
    x[0,:,24:]=1
    return x

def compare():
    base,child=(verified_model("compact",v) for v in ("base","ci"))
    digests=[]
    for model in [base,child]:
        digests.append(hashlib.sha256(model.head.tobytes()).hexdigest())
    rows=[]
    for up in [True,False]:
        x=data(up)
        target=(x[0,1:,0]>0).astype(np.int64)*Q
        totals=[]
        for m in (base,child):
            h,_=m.run(x[:,:4])
            p=m.predict(h).reshape(4,28)[:,8].astype(np.float64)
            if not np.all((0<=p)&(p<=1)):raise ValueError("outside probability range")
            y=np.floor(p*Q+.5).astype(np.int64)
            totals.append(int(np.sum((y-target)**2)))
        result="reset" if totals[0]>totals[1]+4*Q*Q//100 else "retain"
        if result!=("reset" if up else "retain"):raise ValueError("incorrect branches")
        rows.append(dict(profile="rise" if up else "fall",losses=[s/(4*Q*Q) for s in totals],
                         q48_sum=totals,result=result))
    return dict(scope="local Python CPU synthetic controls",rust=False,heads=digests,
                samples_each=4,threshold=.01,adopted_in_production=0,probes=rows)

if __name__=="__main__":print(json.dumps(compare(),indent=2))
