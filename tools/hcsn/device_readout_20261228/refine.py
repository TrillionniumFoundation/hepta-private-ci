"""Second, independent grid around the driver's actual ACT zero, no training."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import zlib
import numpy as np
from .device import CPU,prepare
from .emit import SIZES,basis,dig
from .margin import active,cases,OFFSETS
from .package import pins


def refine(record,initial):
    size=record['size']
    params,_=prepare(size,record,basis(SIZES[size][0]))
    points=np.array(initial['data'],dtype='<f4')
    if initial['size']!=size or points.shape!=(156,3) or dig(points)!=initial['digest']:
        raise ValueError('prior grid')
    lane=np.repeat(np.arange(4),3)
    y=np.tile([-1,0,1],4)
    fee=np.clip(points[::13,0]+points[::13,1],0.,1.)
    prior=active(size,params,CPU(),lane,y,fee)
    revised=np.clip(fee+prior['ACT'],0.,1.)
    prices=np.clip(revised[:,None]+OFFSETS,0.,1.).reshape(-1)
    lanes,obs=np.repeat(lane,13),np.repeat(y,13)
    a=active(size,params,CPU(),lanes,obs,prices)
    grid=np.column_stack([lanes,obs,prices,a['ACT'],a['VERIFY']]).astype('<f4')
    return dict(size=size,inputs=dig(cases(lanes,obs,prices)),source=initial['digest'],
                corrected=fee.tolist(),delta=prior['ACT'].tolist(),
                rows=grid.tolist(),digest=dig(grid))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('models','drive','panel','previous'):
        p.add_argument(k,type=Path)
    p.add_argument('sizes',nargs='+',choices=SIZES)
    a=p.parse_args()
    orig={r['size']:r for r in map(json.loads,a.previous.read_text().splitlines())}
    for s in a.sizes:
        row=refine(pins(a.models,a.drive,a.panel,s),orig[s])
        print(json.dumps(row,allow_nan=False),flush=True)
