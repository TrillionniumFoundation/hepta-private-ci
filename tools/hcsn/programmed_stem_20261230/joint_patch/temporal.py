"""Two-ticket bank in the reserved tail of the symbolic edition. Separate exterior version."""
from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from replay34 import K,restore,require,project,freeze
from codec import unpack,SPLIT,SIZE
from intervene import sparse
from joint_temporal.model import build,Reader

PARENT='a072d66045556edb92f0df12da0b9fa31552ec95dd54c86761dd34b3ae697fd8'
CHILD='196a6a95bfc000c8a4b97036a5d5a296c3aca3d9a76fe67a18cf4245c67ed0af'
BEGIN=(SPLIT+SIZE)*8
END=BEGIN+6000

def extract(bits):
    raw=bits.copy()
    data=raw.ravel()[BEGIN:END].copy()
    raw.ravel()[BEGIN:END]=0
    require(K.sha(data)==CHILD and K.sha(raw)==PARENT,'bank identity')
    legacy,symbol=unpack(raw)
    return legacy,symbol,data

def graft(obj,out=None):
    b=obj[1]
    parent=b[34].copy()
    require(K.sha(parent)==PARENT and not parent.ravel()[BEGIN:].any(),'occupied')
    base,v=project(obj,None,34)
    target=build()
    require(target.shape==(6000,) and target.dtype==np.uint8 and K.sha(target)==CHILD,'temporal source')
    b[34].ravel()[BEGIN:END]=target
    cols,values=sparse(obj,parent,b[34])
    staged=base.copy()
    staged[:,cols]=values
    matrix,read=project(obj,None,34)
    require(K.sha(matrix)==K.sha(staged),'reconstruction')
    view=(read>0).astype('u1')
    require(np.array_equal(view,b[34]),'readout')
    legacy,symbol,data=extract(view)
    reader=Reader(data)
    results=[int(reader.step(*args)) for args in [(0,0,2),(0,0,3),(0,1,3),(0,1,1),(0,1,4),(0,0,0,1000000)]]
    if out:
        out.mkdir(exist_ok=True,parents=True)
        freeze(out/'events.u8',data.tobytes())
        freeze(out/'events34.u8',view.tobytes())
        freeze(out/'events34.f32',matrix.tobytes())
    staged[:,cols]=base[:,cols]
    require(K.sha(staged)==K.sha(base),'rollback')
    return dict(layer=34,words=len(view),start=BEGIN,end=END,ones=int(data.sum()),unused_tail=view.size-END,
                matrix=K.sha(matrix),image=K.sha(b),changed_floats=int((matrix.view('u4')!=base.view('u4')).sum()),
                patch_columns=len(cols),restored=K.sha(staged),minimum=float(abs(read).min()),
                old_drift=float(abs(read-v).ravel()[:BEGIN].max()),legacy=K.sha(legacy),symbol=K.sha(symbol),
                field=K.sha(view),temporal=K.sha(data),stream=results)
if __name__=='__main__':
    obj,_=restore()
    print(json.dumps(graft(obj,Path(sys.argv[1]) if len(sys.argv)>1 else None),sort_keys=True,indent=1))
