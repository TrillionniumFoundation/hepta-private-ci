"""Independent desktop comparison panel on another CPU, without device calls."""
import argparse
from pathlib import Path
import json
import numpy as np

from .device import prepare,CPU
from .emit import SIZES,basis,dig
from .margin import OFFSETS,active
from .package import pins


def local(record):
    size=record['size']
    params,_=prepare(size,record,basis(SIZES[size][0]))
    ids=np.repeat(np.arange(4),3)
    obs=np.tile([-1,0,1],4)
    fee=np.full(12,.5,'<f4')
    rounds=[]
    for j in range(2):
        fee=np.clip(active(size,params,CPU(),ids,obs,fee)['PRED'],0.,1.)
        rounds.append(fee.tolist())
    charges=np.clip(fee[:,None]+OFFSETS,0.,1.).ravel()
    a=active(size,params,CPU(),np.repeat(ids,13),np.repeat(obs,13),charges)
    scores=np.column_stack([charges,a['ACT'],a['VERIFY']]).astype('<f4')
    return dict(size=size,rounds=rounds,data=scores.tolist(),digest=dig(scores))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('models','drive','panel'):
        p.add_argument(k,type=Path)
    args=p.parse_args()
    for size in SIZES:
        print(json.dumps(local(pins(args.models,args.drive,args.panel,size)),allow_nan=False),flush=True)
