"""Run both whole-model trajectories and protected phrase probes after the edit."""
import argparse
from pathlib import Path
import json
import numpy as np
from ..device_readout_20261228.device import prepare,CPU,forward,compare,panel_input
from ..device_readout_20261228.package import pins
from .field import SIZES,basis,ROWS,apply,require,dig
from .write import open_patch


def replay(record,manifest,folder):
    size=record['size']
    x,legal=panel_input(record['outcomes'])
    require(dig(x)==record['inputs'],'panel changed')
    c=basis(SIZES[size][0])
    params,_=prepare(size,record,c)
    cpu=CPU()
    before=forward(size,params,cpu,x,c)
    base={k:params['blocks.0.'+k] for k in ('drive','time')}
    originals={k:w[ROWS].copy() for k,(w,b) in base.items()}
    require(all(dig(w)==manifest[k]['parent_tensor'] for k,(w,b) in base.items()),'parent')
    apply(base,open_patch(folder,size,manifest))
    require(all(dig(w)==manifest[k]['post_tensor'] for k,(w,b) in base.items()),'post')
    after=forward(size,params,cpu,x,c)
    result=compare(before,after,legal)
    apply(base,originals)
    require(all(dig(w)==manifest[k]['parent_tensor'] for k,(w,b) in base.items()),'restore')
    return dict(size=size,restored=True,**result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['models','drive','panel','patch','installed']:
        p.add_argument(k,type=Path)
    a=p.parse_args()
    rows=json.loads(a.installed.read_bytes())
    for k in SIZES:
        print(json.dumps(replay(pins(a.models,a.drive,a.panel,k),rows[k],a.patch),
                         allow_nan=False),flush=True)
