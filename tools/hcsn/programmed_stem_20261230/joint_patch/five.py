"""Dense verification for five readers, complementary to the earlier two-reader run."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from lang import K,restore,install,read,freeze,require
from run import dense

def replay(obj,out=None):
    _,b,*_=obj
    require(K.sha(b)=='41c58f6c9fb6582a3cf97d4090b109b2fd7bb6dc973e56bdaee772cfe530d328','edition')
    rows=np.arange(64*20)
    tags=rows//20
    sampled=rows*128+(17*tags+71*(rows%20)+19)%128
    ids=np.r_[34*2560+np.arange(2560),sampled[tags!=34]]
    require(len(np.unique(ids))==3820,'inputs')
    result=dense(obj,None,ids)
    active=ids<38*2560
    bits=(result[active]>0).astype('u1')
    low=float(abs(result[active]).min())
    peak=float(abs(result[~active]).max())
    errors=int((bits!=b.reshape(-1,28)[ids[active]]).sum())
    require(low>.9 and peak<.01 and errors==0,'dense read failure')
    field=bits[:2560]
    data=read(field)
    if out:
        out.mkdir(exist_ok=True,parents=True)
        freeze(out/'verified.u8',field.tobytes())
        freeze(out/'readout.f32',result.tobytes())
    return dict(image=K.sha(b),matrix_count=320,valid=int(active.sum()),inactive=int((~active).sum()),
                requests=K.sha(ids.astype('<i8')),scores=K.sha(result),page=K.sha(field),
                legacy=K.sha(data[0]),symbol=K.sha(data[1]),temporal=K.sha(data[2]),
                visual=K.sha(data[3]),bridge=K.sha(data[4]),errors=errors,low=low,peak=peak)
if __name__=='__main__':
    obj,_=restore()
    install(obj)
    print(json.dumps(replay(obj,Path(sys.argv[1]) if len(sys.argv)>1 else None),indent=1,sort_keys=True))
