"""Development-only summaries. Bad waveforms and unknown truth score as failures."""
import numpy as np, json,hashlib
def evaluate(ref,pred):
    v=(ref>=0)&(pred>=0)&(ref==pred)
    return dict(n=len(v),complete=int(v.all(1).sum()),slots=v.sum(0).tolist(),
        abstain=int((pred<0).any(1).sum()),action=int(v[:,[0,1,3,4]].all(1).sum()))
def aggregate(meta,preds):
    ref=meta[:,2:];f=meta[:,0]%5
    assert set(f.tolist())<={2,3,4}
    out={}
    for name,pred in preds.items():
        out[name]=dict(total=evaluate(ref,pred),folds={str(i):evaluate(ref[f==i],pred[f==i])for i in np.unique(f)},
          condition=[evaluate(ref[meta[:,1]==i],pred[meta[:,1]==i])for i in range(2)])
    return out
def save(d,name,result):
    b=(json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    with (d/name).open('xb') as f:f.write(b)
    print(name,hashlib.sha256(b).hexdigest(),flush=True)
