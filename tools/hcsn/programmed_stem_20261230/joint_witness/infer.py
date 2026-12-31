"""Run only on observed pixels and request fields. All results are frozen before scoring."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
HERE=Path(__file__).resolve().parent


def digest(records):
    return {k:sha256(v.tobytes()).hexdigest() for k,v in records.items()}


def consume(source,reader):
    from signals import Local
    arms=reader.propose(source)
    results={}
    for k,v in arms.items():
        reader.desk.edit('direct' if k.startswith('pixel') else 'full')
        ch=Local()
        results[k]=np.stack([reader.request(x,q,i+1,ch)
                             for i,(x,q) in enumerate(zip(v,source['query'],strict=True))])
    return results


def main(split):
    if split not in ('dev','held'):
        raise ValueError('split')
    folder=HERE/'.scratch'
    allowed={HERE/'signals.py',HERE/'infer.py',folder/(split+'.npz'),folder/(split+'-decisions.npz')}
    def audit(event,args):
        if event=='open' and isinstance(args[0],str):
            p=Path(args[0]).absolute()
            if p.parent.name=='__pycache__':
                p=p.parent.parent/(p.name.split('.')[0]+'.py')
            if HERE in p.parents and p not in allowed:
                raise RuntimeError('unexpected input to reader')
    sys.addaudithook(audit)
    from signals import Witness,guard
    with np.load(folder/(split+'.npz'),allow_pickle=False) as f:
        guard(set(f.files)=={'a','b','again','shiftA','shiftB','rough','tag','query'})
        source={k:f[k] for k in f.files}
    reader=Witness()
    decisions=consume(source,reader)
    with (folder/(split+'-decisions.npz')).open('wb') as f:
        np.savez(f,**decisions)
    return dict(weights=reader.weights(),split=split,source=digest(source),arms=digest(decisions))


if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),indent=1,sort_keys=True))
