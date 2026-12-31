"""Add handwritten digit rendering parameters. Keep external versioned decoders for each layer user."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from temporal import K,graft,restore,END,extract,sparse,freeze,require,project
SOURCE='f201e392678d865cbb4a3fadd215cbf8930bb3206f778c98c7375736a92193a2'
STOP=END+5960

def split(view):
    v=view.copy()
    raw=np.packbits(v.ravel()[END:STOP],bitorder='little').tobytes()
    require(K.sha(raw)==SOURCE,'optical payload')
    v.ravel()[END:STOP]=0
    return (*extract(v),raw)

def overlay(obj,out=None):
    t=graft(obj)
    b=obj[1]
    prior=b[34].copy()
    before,v=project(obj,None,34)
    require(not prior.ravel()[END:].any() and K.sha(before)==t['matrix'],'parent')
    record=json.loads((D.parent/'joint_coeff/PAYLOAD.json').read_bytes())
    raw=bytes.fromhex(record['hex'])
    require(K.sha(raw)==SOURCE,'optical identity')
    b[34].ravel()[END:STOP]=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')
    cols,values=sparse(obj,prior,b[34])
    staged=before.copy()
    staged[:,cols]=values
    matrix,score=project(obj,None,34)
    view=(score>0).astype('u1')
    require(K.sha(matrix)==K.sha(staged) and np.array_equal(view,b[34]),'materialization')
    old,symbol,events,data=split(view)
    require(data==raw,'changed bytes')
    if out:
        out.mkdir(parents=True,exist_ok=True)
        freeze(out/'visual.bin',data)
        freeze(out/'visual34.u8',view.tobytes())
        freeze(out/'visual34.f32',matrix.tobytes())
    staged[:,cols]=before[:,cols]
    require(K.sha(staged)==K.sha(before),'undo')
    return dict(layer=34,words=len(view),start=END,end=STOP,unused_tail=view.size-STOP,
                image=K.sha(b),changed_floats=int((before.view('u4')!=matrix.view('u4')).sum()),
                changed_bits=int((prior!=view).sum()),matrix=K.sha(matrix),page=K.sha(view),
                minimum=float(abs(score).min()),previous_drift=float(abs(v-score).ravel()[:END].max()),
                legacy=K.sha(old),symbolic=K.sha(symbol),temporal=K.sha(events),optical=K.sha(data),
                columns=len(cols),parent=t['image'],undo=K.sha(staged))
if __name__=='__main__':
    obj,_=restore()
    print(json.dumps(overlay(obj,Path(sys.argv[1]) if len(sys.argv)>1 else None),sort_keys=True,indent=1))
