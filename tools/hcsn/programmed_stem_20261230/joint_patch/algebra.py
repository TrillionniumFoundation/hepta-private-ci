"""Add the exact-math operator page after the original output head."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from seven import signal,END,STOP,frozen,freeze,require,K,sparse,project
START=68488
LENGTH=1840
PIN='216c55e2876a1734de836a911362346b894efdd880199f7495fb4188cbc49c57'

def unpack():
    sys.path.insert(0,str(D.parent))
    from quantity_math.field import image
    raw=bytes(image())
    require(K.sha(raw)==PIN and len(raw)*8==LENGTH,'source')
    return np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')

def add(ed,out=None):
    obj,_=frozen.load(ed)
    b=obj[1]
    b[34].ravel()[END:STOP]=signal()
    from dual import unpack as voice,START as VOICE,LENGTH as SIZE
    b[34].ravel()[VOICE:VOICE+SIZE]=voice()
    ref=next(v for v in json.loads((D/'DUAL.json').read_bytes()) if v['edition']==ed)
    orig=b[34].copy()
    old,prev=project(obj,None,34)
    require(K.sha(old)==ref['matrix'] and K.sha(orig)==ref['page'],'base')
    require(not orig.ravel()[START:].any(),'reserved')
    b[34].ravel()[START:START+LENGTH]=unpack()
    cols,values=sparse(obj,orig,b[34])
    partial=old.copy()
    partial[:,cols]=values
    full,v=project(obj,None,34)
    bits=(v>0).astype('u1')
    require(K.sha(full)==K.sha(partial) and np.array_equal(bits,b[34]),'weights')
    raw=np.packbits(bits.ravel()[START:START+LENGTH],bitorder='little').tobytes()
    require(K.sha(raw)==PIN,'signal')
    mask=np.ones(bits.size,bool)
    mask[START:START+LENGTH]=False
    require(np.array_equal(bits.ravel()[mask],orig.ravel()[mask]),'rest')
    inv,mat=sparse(obj,bits,orig)
    partial[:,inv]=mat
    require(K.sha(partial)==ref['matrix'],'reverse')
    if out:
        out.mkdir(parents=True,exist_ok=True)
        freeze(out/'math34.u8',bits.tobytes())
        freeze(out/'math34.f32',full.tobytes())
        freeze(out/'math.bin',raw)
        view=bits.copy()
        view.ravel()[VOICE:VOICE+SIZE]=0
        view.ravel()[END:]=0
        require(K.sha(view)==K.sha(frozen.load(ed)[0][1][34]),'six view')
        freeze(out/'six_view.u8',view.tobytes())
    return dict(edition=ed,prior=ref['image'],matrix=K.sha(full),image=K.sha(b),page=K.sha(bits),
                first=START,last=START+LENGTH,signal=K.sha(raw),columns=len(cols),
                changes=int((full.view('u4')!=old.view('u4')).sum()),minimum=float(abs(v).min()),
                old_drift=float(abs(prev-v).ravel()[mask].max()),reverse=K.sha(partial))

if __name__=='__main__':
    print(json.dumps([add(e,Path(sys.argv[1])/e if len(sys.argv)>1 else None)
                      for e in ('parent','linked')],indent=1,sort_keys=True))
