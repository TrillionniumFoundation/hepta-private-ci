"""Check that fixing the duplicate archive key did not change any earlier result."""
import json
from pathlib import Path
import sys
from hashlib import sha256
import numpy as np
from .experiment import SIZES


def check(folder1,folder2,size):
    def read(p):
        obj=json.loads((p/(size+'.json')).read_bytes())
        del obj['seconds']
        return obj
    if read(folder1)!=read(folder2):
        raise ValueError('changed scores')
    path = size+'.npz'
    file = folder1/path
    new = folder2/path
    with np.load(file,allow_pickle=False) as x, np.load(new,allow_pickle=False) as y:
        if set(y.files)!=set(x.files)|{'dual_directions'}:
            raise ValueError('missing keys')
        for k in x.files:
            if x[k].dtype!=y[k].dtype or x[k].shape!=y[k].shape or x[k].tobytes()!=y[k].tobytes():
                raise ValueError('changed array '+k)
        return dict(size=size,original=sha256(file.read_bytes()).hexdigest(),
                    repaired=sha256(new.read_bytes()).hexdigest(),all_metrics_match_except_time=True,
                    equal_arrays=sorted(x.files),new_arrays=['dual_directions'])


if __name__=='__main__':
    print(json.dumps([check(Path(sys.argv[1]),Path(sys.argv[2]),s) for s in SIZES],indent=2))
