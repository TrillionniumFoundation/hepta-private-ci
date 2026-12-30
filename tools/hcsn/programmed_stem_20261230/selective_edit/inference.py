"""Batch Q24 interval input, immutable old and augmented readouts, no data import."""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent
LOCK = 'dff526a41dd5a3692399e2e670a4e10cd6f6e95b199429973b4531aaa553b6ba'


def load(archive):
    raw = (HERE/'LOCK.json').read_bytes()
    if sha256(raw).hexdigest()!=LOCK:
        raise ValueError('profile')
    for name,pin in json.loads(raw)['sources'].items():
        if sha256((HERE/name).read_bytes()).hexdigest()!=pin:
            raise ValueError('rule')
    if __package__:
        from .design import build,encoded,MODES
        from .gate import scores,fuse
    else:
        from design import build,encoded,MODES
        from gate import scores,fuse
    weights,profile = build(archive)
    if encoded(profile)!=raw:
        raise ValueError('archive')
    limits = [profile['modes'][m]['threshold'] for m in MODES]
    for tables in weights.values():
        for w,y in tables:
            w.flags.writeable = y.flags.writeable = False

    def predict(pen,optical,voice):
        features = (pen,optical,voice)
        if any(not isinstance(x,np.ndarray) or x.ndim!=2 or not len(x) for x in features):
            raise ValueError('three nonempty batches')
        if len({x.shape for x in features})!=1:
            raise ValueError('same shape')
        p,q = [[scores(x,*weights[m][i]) for m,x in zip(MODES,features,strict=True)] for i in (0,1)]
        return fuse(p,q,limits)['selective']
    return predict
