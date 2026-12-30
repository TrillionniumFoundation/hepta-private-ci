"""Post-score safety diagnostic. No held-out examples are read by commit()."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import json,sys
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import drift_commit as c
import drift_world as w
import drift_guard as g
import drift_score as s


def main():
    Tp,Te,_=w.parts()
    P,E=w.keys(Tp),w.keys(Te)
    W=w.parent(Tp)
    out={}
    for name in ('metric','plain','template','contrast','shrink','q4'):
        D,_=g.propose(P,Tp,E,Te,W,'metric' if name=='q4' else name)
        if name=='q4':D=np.rint(D/(w.R//16)).astype(np.int64)*(w.R//16)
        candidate,obj=c.commit(P,Tp,E,Te,W,D)
        obj.pop('risk',None)
        obj['returned_parent']=bool(np.array_equal(candidate,W))
        obj['returned_sha']=s.digest(candidate)
        w.need(obj['returned_parent']==(obj['status']=='reject'),'gate rollback')
        out[name]=obj
    return dict(outcomes=out,source=sha256((ROOT/'drift_commit.py').read_bytes()).hexdigest(),
                script=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0,posthoc=True)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
