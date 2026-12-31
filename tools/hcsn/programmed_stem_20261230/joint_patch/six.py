"""Sixth typed region in an immutable child of the five-reader edition."""
import json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from lang import K,restore,install,read,LAST,sparse,require,freeze,project
from quantity_chain.page import image,SIZE
END=LAST+1280
CODE='b334c2d8f2956ff5266b6a39da354d5172f911a05d349abb8997da87a77d0bf4'

def extract(field):
    old=field.copy()
    raw=np.packbits(old.ravel()[LAST:END],bitorder='little').tobytes()
    require(K.sha(raw)==CODE and not old.ravel()[END:].any(),'suffix')
    old.ravel()[LAST:END]=0
    return (*read(old),raw)

def append(obj,out=None):
    previous=install(obj)
    b=obj[1]
    old=b[34].copy()
    parent,ps=project(obj,None,34)
    value=bytes(image())
    require(SIZE==len(value)==160 and K.sha(value)==CODE,'source')
    require(K.sha(parent)==previous['matrix'] and not old.ravel()[LAST:].any(),'parent')
    b[34].ravel()[LAST:END]=np.unpackbits(np.frombuffer(value,'u1'),bitorder='little')
    indices,cols=sparse(obj,old,b[34])
    staged=parent.copy()
    staged[:,indices]=cols
    full,score=project(obj,None,34)
    field=(score>0).astype('u1')
    require(np.array_equal(field,b[34]) and K.sha(staged)==K.sha(full),'projection')
    data=extract(field)
    if out:
        out.mkdir(parents=True,exist_ok=True)
        freeze(out/'chain.bin',data[-1])
        freeze(out/'chain34.f32',full.tobytes())
        freeze(out/'chain34.u8',field.tobytes())
    staged[:,indices]=parent[:,indices]
    require(K.sha(staged)==K.sha(parent),'rollback')
    return dict(parent=previous['image'],image=K.sha(b),matrix=K.sha(full),restored=K.sha(staged),
                columns=len(indices),changed=int((parent.view('u4')!=full.view('u4')).sum()),
                page=K.sha(field),ones=int(field.ravel()[LAST:END].sum()),start=LAST,end=END,
                unused_tail=field.size-END,minimum=float(abs(score).min()),
                old_drift=float(abs(ps-score).ravel()[:LAST].max()),
                payloads=[K.sha(x) for x in data])

if __name__=='__main__':
    obj,_=restore()
    print(json.dumps(append(obj,Path(sys.argv[1]) if len(sys.argv)>1 else None),sort_keys=True,indent=1))
