"""One sequential 38-block CPU replay on all words needed to recover both W34 readers."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from mount import load_prior,freeze,pack,image,digest,K
from codec import unpack,require
from run import dense

def verify(obj,out):
    b=obj[1]
    require(K.sha(b)=='9d8527d14667ce571f37aab8ac19b1858387d7808b923433626f3f066bde2bd0','different edition')
    # Probe each other legal type, all 20 sources, and every illegal type and source.
    rows=np.arange(64*20)
    tags=rows//20
    ids=128*rows+(67*(rows%20)+23*tags+3)%128
    full=34*2560+np.arange(2560)
    ids=np.hstack([full,ids[tags!=34]])
    require(len(np.unique(ids))==len(ids),'duplicate probes')
    y=dense(obj,None,ids)
    valid=ids<2560*38
    bits=(y[valid]>0).astype('u1')
    errors=int((bits!=b.reshape(-1,28)[ids[valid]]).sum())
    margin=float(abs(y[valid]).min())
    peak=float(abs(y[~valid]).max())
    require(not errors and margin>.90 and peak<.01,'forward failure')
    old,data=unpack(bits[:2560])
    if out is not None:
        out.mkdir(exist_ok=True,parents=True)
        freeze(out/'dense34.bin',data)
        freeze(out/'dense34_legacy.u8',old.tobytes())
        freeze(out/'dense34.f32',y.tobytes())
    return dict(layer34=2560,other_valid=int(valid.sum())-2560,invalid=int((~valid).sum()),
                valid_bits=int(bits.size),minimum=margin,invalid_peak=peak,bit_errors=errors,
                image=K.sha(b),words=K.sha(bits[:2560]),legacy=K.sha(old),payload=digest(data),
                requests=K.sha(ids.astype('<i8')),scores=K.sha(y))

if __name__=='__main__':
    path=Path(sys.argv[1])
    obj=load_prior(path)
    obj[1][34]=pack(obj[1][34],bytes(image()))
    print(json.dumps(verify(obj,path/'binding'),sort_keys=True,indent=1))
