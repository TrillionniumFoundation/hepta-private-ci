"""Regenerate a requested F32 PRED row privately through HIA, without a dense forward pass."""
import argparse
import gzip
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from packer import Native,OUT,TR,GRID,Q,LANES,check,np,sha,state_masses
from audit_words import audit
sys.path.insert(0,str(TR))
from materialize import address,ARMS
from transport import selected,PINS,row
from bike import LEADS,FIELDS


def render(repo,weights,inputs,private,size,origin,lead,feature,arm,destination):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.stem_host_20261228.model import Stem
    from tools.hcsn.standalone_20261228.hcsn import dct_modes
    raw=(OUT/'RESULT.json').read_bytes()
    report=json.loads(raw)
    audit(report)
    expected=report['sizes'][size]
    step,index,lane=address(origin,lead,feature,arm)
    n,_,parent=PINS[size]
    model=Stem(weights,size,'first')
    check(model.width==n and model.expected==parent,'projection')
    U=model.tensor('input_projection.weight')[:,4:16].astype(float)
    L=math.sqrt(n)/8
    D=dct_modes(n,range(32,40)).T
    ub=np.ascontiguousarray(np.rint(U/(2*L*L)*GRID),dtype='<i8')
    db=np.zeros((n,12),dtype='<i8')
    db[:,:8]=np.rint(D/L*GRID)
    start=row([1]*12)[0]
    fixed=[start]*LANES
    correction=[start]*(3*LANES)
    digests={k:sha256() for k in ('q48','state_masses','directions','packed','grid')}
    payload=None
    neutral=None
    with TemporaryDirectory() as d:
        directory=Path(d)
        source=inputs
        if not (inputs/'hour.csv').exists():
            source=directory
            for name in ('hour.csv','lf.csv'):
                with gzip.open(inputs/(name+'.gz'),'rb') as f:
                    binary=f.read(2*1024**2)
                    check(not f.read(1),'input length')
                (directory/name).write_bytes(binary)
        frames=selected(source,private)
        program=Native(repo,directory)
        check(program.artifact==report['native'] and program.api.rinfo==report['prior_mix'] and
              program.api.winfo==report['writer'],'linked functions')
        for t,(_,q,_,_,reset,beta,_) in enumerate(frames):
            target,signs=state_masses(np.stack([np.zeros_like(reset),reset,beta]))
            for i,w in enumerate(q):fixed[i]=program.api.move(fixed[i],tuple(map(int,w)))
            for i,w in enumerate(target.reshape(-1,12)):
                correction[i]=program.api.move(correction[i],tuple(map(int,w)))
            main=np.array(fixed,dtype='<u8')
            extra=np.array(correction,dtype='<u8').reshape(3,LANES,12)
            words,reference=program.materialize(ub,db,main,extra,signs)
            for key,value in [('q48',main),('state_masses',extra),('directions',signs),
                              ('packed',words),('grid',reference)]:
                digests[key].update(value.tobytes())
            if t==0:
                neutral=words[0,0].tobytes()
                check(all(v.tobytes()==neutral for v in words[:,:21].reshape(-1,n+1)),'initial prior')
            if t==step:payload=words[index,lane].tobytes()
        for source_rows in (fixed,correction):
            for i,v in enumerate(source_rows):source_rows[i]=program.api.move(v,start)
            check(all(v==start for v in source_rows),'restore')
    for key,value in digests.items():check(value.hexdigest()==expected['hashes'][key],key)
    check(payload is not None and len(payload)==4*(n+1),'serialized row')
    with destination.open('xb') as f:
        check(f.write(payload)==len(payload),'write')
        f.flush()
        os.fsync(f.fileno())
    check(destination.read_bytes()==payload,'readback')
    return dict(issue=sha(raw),size=size,parent=parent,origin=origin,lead=lead,feature=feature,arm=arm,
                bytes=len(payload),row=sha(payload),initial_row=sha(neutral),hash_all=digests['packed'].hexdigest(),
                dtype='<f4',reran_network=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','weights','inputs','private'):cli.add_argument(k,type=Path)
    cli.add_argument('size',choices=PINS)
    cli.add_argument('--origin',required=True,type=int)
    cli.add_argument('--lead',required=True,type=int,choices=LEADS)
    cli.add_argument('--feature',required=True,choices=FIELDS)
    cli.add_argument('--arm',required=True,choices=ARMS)
    cli.add_argument('--output',required=True,type=Path)
    x=cli.parse_args()
    receipt=render(x.repo,x.weights,x.inputs,x.private,x.size,x.origin,x.lead,x.feature,x.arm,x.output)
    print(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False))
