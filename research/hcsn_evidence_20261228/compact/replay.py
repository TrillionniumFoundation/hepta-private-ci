"""Offline compact readout. Inputs are a frozen numeric record per row, a fixed table and xy."""
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

if __package__:
    from .profiles import Link, current, decode, support
else:
    from profiles import Link, current, decode, support


def readout(folder,xy,report):
    x = np.asarray(xy,dtype=float)
    info = json.loads(Path(report).read_bytes())
    def checked(name,ref):
        raw = (Path(folder)/name).read_bytes()
        if sha256(raw).hexdigest()!=ref['sha256'] or len(raw)!=ref['bytes']:
            raise ValueError('numeric artifact mismatch')
        return raw
    w = decode(checked('records.bin', info['methods']['HCSNCF01_quadratic_bias']), info['rows'])
    link = Link.decode(checked('lookup.bin',info['adjusted']))
    if x.shape != (len(w),2) or not np.isfinite(x).all():
        raise ValueError('aligned finite xy')
    return link(current(w,x,support(x)))
