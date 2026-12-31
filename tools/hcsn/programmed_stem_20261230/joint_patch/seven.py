"""Add a signal segment, checking both frozen parents and the unchanged six readers."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_export')]
from six import K,extract,END,sparse,project,freeze,require
import importlib.util
spec=importlib.util.spec_from_file_location('frozen_model',D.parent/'joint_export'/'model.py')
frozen=importlib.util.module_from_spec(spec)
spec.loader.exec_module(frozen)

STOP=END+7024
RAW='94378f4ca1c24d31873d20d24754f8fc475003ab9e0aad335805ff9f35eb9500'
EXPANDED='43454889a0b1c02a5293ccb7796e1a5d3d79d90e1fef8ec57bcbe12d0da4ba85'

def signal():
    v=json.loads((D.parent/'joint_signal'/'PAYLOAD.json').read_bytes())
    raw=bytes.fromhex(v['hex'])
    require(8*len(raw)==v['nbits']==STOP-END and K.sha(raw)==v['sha256']==RAW,'signal')
    bits=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')
    require(K.sha(bits)==EXPANDED,'expanded')
    return bits

def add(edition,out=None):
    obj,hashes=frozen.load(edition)
    b=obj[1]
    prior=K.sha(b)
    old=b[34].copy()
    parent,ps=project(obj,None,34)
    require(K.sha(parent)==hashes['blocks.34.out.weight'] and not old.ravel()[END:].any(),'parent')
    b[34].ravel()[END:STOP]=signal()
    indices,cols=sparse(obj,old,b[34])
    staged=parent.copy()
    staged[:,indices]=cols
    full,score=project(obj,None,34)
    field=(score>0).astype('u1')
    require(np.array_equal(field,b[34]) and K.sha(staged)==K.sha(full),'projection')
    orig=field.copy()
    orig.ravel()[END:STOP]=0
    require(np.array_equal(orig,old) and not field.ravel()[STOP:].any(),'prefix')
    temporal=K.sha(orig.ravel()[44336:50336])
    if edition=='linked':
        p=frozen.load('parent')[0][1][34]
        require(int((orig!=p).sum())==116,'temporal changes')
        orig.ravel()[44336:50336]=p.ravel()[44336:50336]
    other=extract(orig)
    raw=np.packbits(field.ravel()[END:STOP],bitorder='little').tobytes()
    require(K.sha(raw)==RAW,'readback')
    if out is not None:
        out.mkdir(exist_ok=True,parents=True)
        freeze(out/'signal.bin',raw)
        freeze(out/'signal34.f32',full.tobytes())
        freeze(out/'signal34.u8',field.tobytes())
    backwards,cols=sparse(obj,field,old)
    require(np.array_equal(indices,backwards),'inverse')
    staged[:,backwards]=cols
    require(K.sha(staged)==K.sha(parent),'rollback')
    return dict(edition=edition,source=prior,image=K.sha(b),matrix=K.sha(full),restored=K.sha(staged),
                columns=len(indices),changed=int((parent.view('u4')!=full.view('u4')).sum()),
                page=K.sha(field),ones=int(field.ravel()[END:STOP].sum()),start=END,end=STOP,
                unused_tail=field.size-STOP,minimum=float(abs(score).min()),
                old_drift=float(abs(ps-score).ravel()[:END].max()),signal=K.sha(raw),
                prior_readers=[K.sha(x) if i!=2 else temporal for i,x in enumerate(other)])

if __name__=='__main__':
    print(json.dumps([add(ed,Path(sys.argv[1])/ed if len(sys.argv)>1 else None)
                      for ed in ['parent','linked']],sort_keys=True,indent=1))
