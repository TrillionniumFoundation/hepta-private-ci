"""Put a computed worst field into every bank simultaneously. Dense, fresh pair per address."""
from pathlib import Path
import sys,json
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from sign import K,assess,frozen,require
from run import dense

def simultaneous(key):
    obj=K.load(key)
    b=obj[1]
    depth,d,_=b.shape
    ids=[]
    expect=[]
    nominal=[]
    for i in range(depth):
        info,field=assess(frozen(obj,i))
        b[i]=field
        s,j,k=info['row']
        ids.append(d*i+128*s+j)
        expect.append((k,info['sign']))
        nominal.append(info['candidate'])
    for i in range(depth,64 if key=='10' else 32):
        ids.append(i*d+(i*341)%d)
    inputs=np.array(ids,dtype='<i8')
    y=dense(obj,None,inputs)
    legal=y[:depth]
    peak=float(abs(y[depth:]).max())
    signed=np.array([float(legal[i,k])*direction for i,(k,direction) in enumerate(expect)])
    errs=int(((legal>0)!=b.reshape(-1,28)[inputs[:depth]]).sum())
    require(errs==0 and abs(legal).min()>.9 and peak<.01,'stress mismatch')
    return dict(matrix_layers=depth,valid=depth,invalid=len(ids)-depth,wrong_sign=errs,score=K.sha(y),
                weakest_signed=float(signed.min()),min_bit=float(abs(legal).min()),max_illegal=peak,
                actual_drift=float(abs(signed-nominal).max()),fields=K.sha(b),inputs=K.sha(inputs))

if __name__=='__main__':
    print(json.dumps({k:simultaneous(k) for k in ['05','10']},sort_keys=True,indent=1))
