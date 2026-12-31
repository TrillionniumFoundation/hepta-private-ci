"""Frozen inference for exactly one named configuration. Accepts a raw text array only."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'quantity_binding'))
from batch import assess,freeze,MODES
def sha(data):return hashlib.sha256(data).hexdigest()
ARMS=['T10_'+s for s in MODES]+['T05_host']
PRIMARY=ARMS[0]
QUESTIONS='3718585af10946b4e9e5e70dee8e8393024c2d6a6ed7590c8b143176e014e5fb'
def checked(work):
    folder=work/'binding'
    ref=json.loads((D/'PROJECT.json').read_bytes())
    old=(work/'qlang2/image10.u8').read_bytes()
    updated=(folder/'image.u8').read_bytes()
    extension=(folder/'relations.u8').read_bytes()
    assert sha(old)==ref['old'] and sha(updated)==ref['image'] and sha(extension)==ref['controller']
    assert updated==old[:-71680]+extension and old[-71680:]==bytes(71680)
    assert (folder/'dense.u8').read_bytes()==extension
    return np.frombuffer(extension,'u1')
def predict(work,raw,name):
    if name not in ARMS or sha(raw)!=QUESTIONS:raise ValueError('unregistered')
    src=json.loads(raw)
    assert len(src)==624
    key='05' if name=='T05_host' else '10'
    mode='primary' if name=='T05_host' else name[4:]
    cp=work/'tiers/1B' if key=='10' else None
    extra=checked(work)
    outputs,summary=assess(work,src,key,mode,extra,checkpoint=cp)
    assert summary['count']==624 and sha(freeze(outputs))==summary['answer']
    return outputs,summary
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w,q,out=map(Path,sys.argv[1:4])
    name=sys.argv[4]
    preds,summary=predict(w,q.read_bytes(),name)
    for p,data in ((out/'answers'/(name+'.json'),freeze(preds)),(out/'reports'/(name+'.json'),freeze(summary))):
        with p.open('xb') as f:f.write(data)
        p.chmod(0o444)
    print(name,summary['issued'],summary['answer'],flush=True)
