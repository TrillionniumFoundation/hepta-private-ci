"""Rebuild the child row blocks with no sensor, target, or training data."""
import argparse
import json
from pathlib import Path
from hashlib import sha256
import numpy as np

if __package__:
    from .motion2 import DIMS,HERE,edit,require
else:
    from motion2 import DIMS,HERE,edit,require

BOUND = ['motion2.py','v1.json','witness.py','kernel.py','parent.json','sources.json','seal.py','PROTOCOL_ZH.md']


def seal(patch,output=None):
    record = dict(inputs={name:sha256((HERE/name).read_bytes()).hexdigest() for name in BOUND},sizes={})
    for size in DIMS:
        _,child,ev = edit(patch,size)
        _,_,shared = edit(patch,size,'shared_clock')
        record['sizes'][size] = dict(main=ev,shared_clock=shared)
        if output is None:
            continue
        folder = output/size
        folder.mkdir(exist_ok=True,parents=True)
        for name,v in child.items():
            target = folder/(name+'.f32')
            require(not target.exists(),'would overwrite a row block')
            with target.open('xb') as f:
                f.write(v.tobytes())
    return json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+'\n'


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('patch',type=Path)
    p.add_argument('--emit',type=Path)
    args = p.parse_args()
    print(seal(args.patch,args.emit),end='')
