"""Independent chain reconstruction. Does not require CUDA or the HIA compiler."""
import argparse
from pathlib import Path
import json
import zlib
import base64
import numpy as np
from .prepare import recheck,decoded
from ..device_readout_20261228.guard import reference,UNIT
from ..device_readout_20261228.emit import SIZES


def verify(research,sizes):
    def read(p):
        entries=list(map(json.loads,p.read_text().splitlines()))
        data={r['size']:r for r in entries}
        if len(data)!=len(entries):
            raise ValueError('duplicate model')
        return data
    folder=research/'hcsn_role_contract_20261228'
    logits,inputs,rust=[read(folder/(key+'.jsonl')) for key in ('logits','inputs','rust')]
    parent=read(research/'hcsn_rust_consume_20261228/forward.jsonl')
    result=[]
    for k in sizes:
        x=decoded(logits[k],parent[k])
        row=inputs[k]
        raw=zlib.decompress(base64.b64decode(row['payload'],validate=True))
        header=b''.join(bytes.fromhex(logits[k][key]) for key in ['weight','output','inputs'])
        if raw[:96]!=header:
            raise ValueError('header')
        block=np.frombuffer(raw[128:],'<i8').reshape(16,37)
        if not np.array_equal(block[:,:28],x):
            raise ValueError('source logits')
        if not np.isin(block[:,32:36],[0,1]).all() or not ((block[:,28:32]>=0)&(block[:,28:32]<=UNIT)).all():
            raise ValueError('illegal covariates')
        q=np.column_stack([block[:,20:24],block[:,16:20],block[:,32:36]])
        if not np.array_equal(reference(q),block[:,36]):
            raise ValueError('different action')
        if not np.array_equal(block[:,36],parent[k]['decisions']):
            raise ValueError('changed prior')
        result.append(recheck(row,rust[k]['lines']))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('research',type=Path)
    p.add_argument('sizes',nargs='*')
    a=p.parse_args()
    print(json.dumps(verify(a.research,a.sizes or SIZES),indent=2))
