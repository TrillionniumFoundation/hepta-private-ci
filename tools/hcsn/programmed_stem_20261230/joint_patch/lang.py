"""One more typed block for input roles, downstream of the handwriting coefficients."""
from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from vision import K,restore,overlay,split,STOP,sparse,project,require,freeze
from quantity_bridge import Cell,image,SIZE
IDENTITY='0fdfc3a743021991bc7ab219a7d1c8ed41e6495e3951a1e0983cc08f6a542878'
LAST=STOP+3888

def read(page):
    view=page.copy()
    payload=np.packbits(view.ravel()[STOP:LAST],bitorder='little').tobytes()
    require(K.sha(payload)==IDENTITY and not view.ravel()[LAST:].any(),'bridge payload')
    view.ravel()[STOP:LAST]=0
    return (*split(view),payload)

def install(obj,out=None):
    row=overlay(obj)
    b=obj[1]
    matrix,v=project(obj,None,34)
    old=b[34].copy()
    require(K.sha(matrix)==row['matrix'] and not old.ravel()[STOP:].any(),'occupied')
    payload=bytes(image())
    require(SIZE==len(payload)==486 and K.sha(payload)==IDENTITY,'identity')
    b[34].ravel()[STOP:LAST]=np.unpackbits(np.frombuffer(payload,'u1'),bitorder='little')
    cols,delta=sparse(obj,old,b[34])
    draft=matrix.copy()
    draft[:,cols]=delta
    full,score=project(obj,None,34)
    view=(score>0).astype('u1')
    require(K.sha(full)==K.sha(draft) and np.array_equal(view,b[34]),'matrix')
    leg,sym,evt,img,data=read(view)
    _=Cell(sym,data,'guarded')
    if out:
        out.mkdir(parents=True,exist_ok=True)
        freeze(out/'bridge.bin',data)
        freeze(out/'bridge34.f32',full.tobytes())
        freeze(out/'bridge34.u8',view.tobytes())
    draft[:,cols]=matrix[:,cols]
    require(K.sha(draft)==row['matrix'],'undo')
    return dict(parent=row['image'],image=K.sha(b),matrix=K.sha(full),restored=K.sha(draft),
                columns=len(cols),changed=int((matrix.view('u4')!=full.view('u4')).sum()),
                page=K.sha(view),ones=int(view.ravel()[STOP:LAST].sum()),start=STOP,end=LAST,
                unused_tail=view.size-LAST,minimum=float(abs(score).min()),
                old_drift=float(abs(v-score).ravel()[:STOP].max()),
                legacy=K.sha(leg),symbolic=K.sha(sym),temporal=K.sha(evt),visual=K.sha(img),bridge=K.sha(data))
if __name__=='__main__':
    obj,_=restore()
    print(json.dumps(install(obj,Path(sys.argv[1]) if len(sys.argv)>1 else None),sort_keys=True,indent=1))
