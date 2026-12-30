"""Internal row edits for a seven-class temporal reader. No data or targets in this file."""
from dataclasses import replace,asdict
from pathlib import Path
from hashlib import sha256
import importlib
import json,math,sys,shutil
import numpy as np
HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/'PINS.json').read_bytes())
SIZES=('smoke','0.1B','0.5B','1B')
AMPLITUDE=.25
TAUS=(.35,.90)


def require(ok):
    if not ok:
        raise ValueError('invalid programmed tier')


def digest(b):
    return sha256(b).hexdigest()


def sources(repo,cache):
    for f,h in PINS['source'].items():
        b=(Path(repo)/f).read_bytes()
        require(digest(b)==h)
        out=cache/'program_v2'/Path(f).relative_to('tools/hcsn')
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(b)
    sys.path.insert(0,str(cache))
    try:
        prog=importlib.import_module('program_v2.direct_stem_20261227.program')
        store=importlib.import_module('program_v2.foundation_20261227.artifacts')
    finally:
        sys.path.pop(0)
    require(Path(prog.__file__).resolve().is_relative_to(cache.resolve()))
    require(prog.CURRENT_PROFILE=='direct-renewal-stable-gap-3e9df1af-v2')
    require(prog.check_upstream_source()==prog.UPSTREAM['normalized_sha256'])
    return prog,store


def rows(prog,base):
    cfg=base.config
    d,L=cfg.width,cfg.layers
    # Seven physical coordinates accumulate boundary differences. The rest carry the sensor.
    basis=prog.dct_basis(d-7)[:,:32].copy()
    lift=np.zeros((d,32))
    lift[7:]=basis*(math.sqrt(d)/8)
    read=np.zeros((14,d))
    read[:7,7:]=.8*math.sqrt(7/64+cfg.rms_eps)*(8/math.sqrt(d))*basis[:,:7].T
    read[7:]=-read[:7]
    out=np.zeros((7,d))
    out[:,:7]=np.eye(7)*(4*AMPLITUDE/(3*math.sqrt(L)))
    out[:,7:14]=-out[:,:7]
    head=np.zeros((8,d))
    head[:7,:7]=np.eye(7)/AMPLITUDE
    head[7,:7]=1/(7*AMPLITUDE)
    assign={'input_projection.weight':lift,'heads.PRED.weight':head[:4],
            'heads.CTRL.weight':head[4:]}
    for i in range(L):
        k=f'blocks.{i}.'
        t=TAUS[i%len(TAUS)]
        time=math.log((t-cfg.dt_min)/(cfg.dt_max-t))
        assign.update({k+'drive.weight':read,k+'drive.bias':np.zeros(14),
                       k+'time.weight':np.zeros((14,d)),k+'time.bias':np.full(14,time),
                       k+'gate.weight':np.zeros((14,d)),k+'gate.bias':np.zeros(14),
                       k+'out.weight':out})
    return {k:v.astype('<f4').reshape(-1) for k,v in assign.items()}


def materialize(prog,store,size,path):
    base=prog.DirectProgram(size)
    edits=rows(prog,base)
    specs={s.name:s for s in base.specs}
    require(set(edits)<=set(specs))
    candidate=[replace(s,assignment='seven_intent_renewal_v1') if s.name in edits else s
               for s in base.specs]
    require(shutil.disk_usage(path.parent).free>sum(s.numel for s in candidate)*4+(384<<20))
    changed={}
    def fill(spec,offset,count):
        old=base.fill(specs[spec.name],offset,count)
        if spec.name in edits:
            x=edits[spec.name]
            n=min(len(x)-offset,count)
            if n>0:
                new=x[offset:offset+n]
                changed[spec.name]=changed.get(spec.name,0)+int(np.count_nonzero(old[:n].view('u4')!=new.view('u4')))
                old[:n]=new
        return old
    meta=dict(schema='hepta.research.seven-intent.hidden.v1',size=size,
       origin=prog.CURRENT_PROFILE,compiler=base.compiler_hash,source=PINS['head'],
       upstream=prog.UPSTREAM,rewrite=digest(Path(__file__).read_bytes()),config=asdict(base.config),
       amplitude=AMPLITUDE,time_steps=list(TAUS),role='PRED[0:4], CTRL[0:3]; CTRL[3] is the mean',
       consumed_roles=['PRED','CTRL'],activation='research_only',training=False,labels=False)
    m=store.write_checkpoint(path,candidate,fill,metadata=meta,max_chunk_bytes=8<<20)
    require(set(changed)==set(edits))
    counts={}
    for name,n in changed.items():
        kind=name.split('.')[2] if name.startswith('blocks.') else name.split('.')[0]
        counts[kind]=counts.get(kind,0)+n
    return base.config,dict(size=size,parameters=m['counts']['materialized_scalars'],
        tensors=len(candidate),assigned=sum(map(len,edits.values())),changed=sum(changed.values()),
        changed_by_site=counts,edited_tensors=len(edits),
        manifest=digest((path/'manifest.json').read_bytes()),
        payloads=digest(json.dumps([(v['name'],v['payload_sha256']) for v in m['tensors']]).encode()))
