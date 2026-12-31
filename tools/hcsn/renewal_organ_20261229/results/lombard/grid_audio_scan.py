"""Development-only grouped screening. All candidates are retained in the report."""
from grid_head import ranked,panel
from grid_stem import load_core
import json,hashlib
from pathlib import Path
import numpy as np

AUDIO_ARMS=('plain','input','stem','hidden','reset','skip')
BANKS=('cos3','cos5','cos8','theta','terminal')
RESERVES=(.025,.15,.5,2.)
def audio_scan(w,z):
    x=z['A'][:,:,:31];y=z['y'];k=z['speaker']
    scores=panel(w,x,z['duration'],y,k,AUDIO_ARMS,BANKS,RESERVES)
    result=ranked(scores,y,k)
    for arm in AUDIO_ARMS:print(next(t for t in result if t['arm']==arm),flush=True)
    return dict(n=len(y),folds=[int((k%5==j).sum())for j in (2,3,4)],candidates=result)
def save(p,obj):
    s=json.dumps(obj,indent=1,sort_keys=True)+'\n'
    Path(p).write_text(s)
    print(Path(p).name,hashlib.sha256(s.encode()).hexdigest(),flush=True)
if __name__=='__main__':
    import sys
    from grid_speech import sentence
    w=load_core(sys.argv[1])
    save(sys.argv[3],audio_scan(w,sentence(Path(sys.argv[2]))))
