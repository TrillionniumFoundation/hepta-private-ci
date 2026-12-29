"""Reconstruct edited rows from the recorded Bike experiment and optionally export a private F32 row."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from audit import validate
from transport import (OUT,PINS,LANES,STARTS,STEPS,HIA,Q,selected,row,sha,np,check)
from bike import FIELDS,LEADS

ARMS=('direct','reset','physical')


def address(origin,lead,feature,arm):
    blocks=[i for i,v in enumerate(STARTS) if v<=origin<v+STEPS]
    check(len(blocks)==1,'origin outside recorded blocks')
    i=blocks[0]
    return origin-STARTS[i],ARMS.index(arm),21*i+7*LEADS.index(lead)+FIELDS.index(feature)


def build(repo,weights,inputs,private,size,request=None):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.stem_host_20261228.model import Stem
    from tools.hcsn.standalone_20261228.hcsn import dct_modes
    raw=(OUT/'RESULT.json').read_bytes()
    experiment=json.loads(raw)
    validate(experiment)
    reference=experiment['sizes'][size]
    frames=selected(inputs,private)
    n,_,parent=PINS[size]
    model=Stem(weights,size,'first')
    check(model.expected==parent and model.width==n,'host')
    U=model.tensor('input_projection.weight')[:,4:16].astype(float)
    L=math.sqrt(n)/8
    D=dct_modes(n,range(32,40)).T
    initial=row([1]*12)[0]
    lanes=[initial]*LANES
    masses=sha256()
    patch=sha256()
    payload=None
    if request:
        key=address(request.origin,request.lead,request.feature,request.arm)
    with TemporaryDirectory() as tmp:
        api=HIA(repo,Path(tmp))
        check(api.winfo==reference['hia']['write'],'writer')
        for j,(_,target,_,_,reset,beta,_) in enumerate(frames):
            for i in range(LANES):
                lanes[i]=api.move(lanes[i],tuple(map(int,target[i])))
            q=np.array(lanes,dtype='<u8')
            masses.update(q.tobytes())
            blocks=np.full((3,LANES,n+1),.5,dtype='<f4')
            base=(q.astype(float)/Q@U.T)/(2*L*L)
            blocks[0,:,:-1]=base
            blocks[1,:,:-1]=base+(reset@D.T)/L
            blocks[2,:,:-1]=base+(beta@D.T)/L
            patch.update(blocks.tobytes())
            if request and j==key[0]:payload=blocks[key[1],key[2]].tobytes()
        check(dict(api.stats)==reference['hia']['update'],'all writes')
        api.stats.clear()
        for i,v in enumerate(lanes):lanes[i]=api.move(v,initial)
        check(lanes==[initial]*LANES and dict(api.stats)==reference['hia']['restore'],'restore')
    check(masses.hexdigest()==reference['hashes']['q48'] and patch.hexdigest()==reference['hashes']['rows'],'byte identity')
    report=dict(result=sha(raw),size=size,parent=parent,dtype='<f4',width=n,one_row_bytes=(n+1)*4,
                hash_all=patch.hexdigest(),rows=STEPS*LANES*3,reran_backbone=False,exported=False)
    if request:
        check(payload is not None and len(payload)==(n+1)*4,'requested row')
        # Do not overwrite any existing checkpoint or path.
        with request.output.open('xb') as f:
            check(f.write(payload)==len(payload),'write')
            f.flush()
            os.fsync(f.fileno())
        check(request.output.read_bytes()==payload,'readback')
        report.update(exported=True,row=sha(payload),origin=request.origin,lead=request.lead,
                      feature=request.feature,arm=request.arm,indices=key)
    return report


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private'):cli.add_argument(name,type=Path)
    cli.add_argument('size',choices=PINS)
    cli.add_argument('--origin',type=int)
    cli.add_argument('--lead',type=int,choices=LEADS)
    cli.add_argument('--feature',choices=FIELDS)
    cli.add_argument('--arm',choices=ARMS)
    cli.add_argument('--output',type=Path)
    a=cli.parse_args()
    flags=[v is not None for v in (a.origin,a.lead,a.feature,a.arm,a.output)]
    if any(flags) and not all(flags):cli.error('export requires origin, lead, feature, arm and output')
    print(json.dumps(build(a.repo,a.weights,a.inputs,a.private,a.size,a if all(flags) else None),
                     sort_keys=True,indent=2,allow_nan=False))
