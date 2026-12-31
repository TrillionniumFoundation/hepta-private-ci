"""Keep the old media head intact and add an independently recoverable voice revision."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from seven import signal,END,STOP,frozen,freeze,require,K,sparse,project
START=25248
LENGTH=7488
PIN='56c698673195ec683d5634c2b1dc16b2af5c97577a1edeb1adb6276f922d3f9e'

def unpack():
    v=json.loads((D.parent/'joint_speech/PAYLOAD.json').read_bytes())
    raw=bytes.fromhex(v['hex'])
    require(K.sha(raw)==PIN and len(raw)*8==LENGTH,'source')
    return np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')

def add(ed,out=None):
    obj,_=frozen.load(ed)
    b=obj[1]
    b[34].ravel()[END:STOP]=signal()
    ref=next(v for v in json.loads((D/'SEVEN.json').read_bytes()) if v['edition']==ed)
    orig=b[34].copy()
    old,prev=project(obj,None,34)
    require(K.sha(old)==ref['matrix'] and K.sha(orig)==ref['page'],'base')
    require(not orig.ravel()[START:35840].any(),'reserved')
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
        freeze(out/'dual34.u8',bits.tobytes())
        freeze(out/'dual34.f32',full.tobytes())
    return dict(edition=ed,prior=ref['image'],matrix=K.sha(full),image=K.sha(b),page=K.sha(bits),
                first=START,last=START+LENGTH,signal=K.sha(raw),columns=len(cols),
                changes=int((full.view('u4')!=old.view('u4')).sum()),minimum=float(abs(v).min()),
                old_drift=float(abs(prev-v).ravel()[mask].max()),reverse=K.sha(partial))

if __name__=='__main__':
    print(json.dumps([add(e,Path(sys.argv[1])/e if len(sys.argv)>1 else None)
                      for e in ('parent','linked')],indent=1,sort_keys=True))
