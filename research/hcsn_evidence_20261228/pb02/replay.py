"""Replay only the three-block composition from frozen numbers and event coordinates."""
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

if __package__:
    from .convert import append_one,decode,evaluate
else:
    from convert import append_one,decode,evaluate


def readout(folder,xy,report):
    meta = json.loads(Path(report).read_bytes())
    n = sum(r['count'] for r in meta['order'])
    def load(name,shape):
        record = meta['numeric'][name]
        raw = (Path(folder)/(name+'.bin')).read_bytes()
        if (record['shape']!=list(shape) or len(raw)!=record['bytes']
                or sha256(raw).hexdigest()!=record['sha256']):
            raise ValueError('numeric record mismatch')
        return decode(raw,*shape)
    x = np.asarray(xy,dtype=float)
    if (x.shape!=(n,2) or not np.isfinite(x).all() or
            not np.array_equal(x.astype('<f4'),x)):
        raise ValueError('aligned finite F32 xy')
    def stage(w,x):
        y = evaluate(w,x).astype('<f4')
        if not np.isfinite(y).all():
            raise ValueError('F32 range')
        return y.astype(float)
    terms = stage(load('terms',(n,3,3)),append_one(x))
    part = stage(load('mix',(1,3,2)),terms)
    y = stage(load('sum2',(1,3,2)),append_one(part))
    return np.clip(y,0.,1.).astype('<f4')
