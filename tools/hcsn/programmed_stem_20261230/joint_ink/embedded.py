"""Post-freeze parity audit with targets ignored, using the same frozen inputs."""
from pathlib import Path
from source import collect,need,digest,HERE
from predict import verify,signature
from summary import decisions
import numpy as np
import subprocess,sys,json


def audit(archive,target):
    verify()
    ref=json.loads((target/'PREDICT.json').read_bytes())
    with np.load(target/'predictions.npz',allow_pickle=False) as f:
        scores=dict(f)
    need(signature(scores)==ref['predictions'])
    paths,g,y,_=collect(archive,'tes',blind=True)
    need(not len(g) and not len(y))
    res=subprocess.check_output(['node','embedded.mjs'],cwd=HERE,
                 input=json.dumps(paths,separators=(',',':')).encode(),timeout=240)
    seen=np.frombuffer(res,'<f8').reshape(2,len(paths),12)
    result={}
    for fields,tag in zip(seen,['complete','prefix'],strict=True):
        z=scores[tag+'_guard']
        d=decisions('guard',z)
        result[tag]=dict(n=len(d),scores=z.size,sha256=digest(fields[:,1:].tobytes()),
                         max_abs=float(np.max(np.abs(z-fields[:,1:]))),
                         changed=int(np.sum(d!=fields[:,0])))
    return result


if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:3])),sort_keys=True,indent=1))
