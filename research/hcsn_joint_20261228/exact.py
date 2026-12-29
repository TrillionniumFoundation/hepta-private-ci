"""Lossless control consumer: frozen original first-drive edit and caller-owned recurrent state."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import numpy as np
from research.hcsn_route_20261228.fusion import SIZES
from research.hcsn_route_20261228.hia import Native
from research.hcsn_route_20261228.fusion import snap
from tools.hcsn.retain_20261228.protocol import operations
if __package__:
    from .joint import Joint,WideOuter,original,digest,require,Q24,merge
    from .control import events
else:
    from joint import Joint,WideOuter,original,digest,require,Q24,merge
    from control import events


class Controller:
    """Same dense first-drive policy as the installed parent. One streamed tensor at a time."""
    def __init__(self,models,drives,size):
        self.size = size
        self.model = m = original.Model(models,drives,size,'base')
        parent,body,fac = original.PINS[size]
        metadata = json.loads(original.pinned(drives/size/'body.json',body))
        factors = np.load(BytesIO(original.pinned(drives/size/'factors.npy',fac)),allow_pickle=False)
        first = metadata['edited'][0]
        require(first['block']=='blocks.0.drive.weight' and metadata['parent']==parent and
                metadata['width']==m.width and metadata['layers']==m.layers and
                metadata['factors_sha256']==digest(factors),'first-drive policy')
        m.factors = factors
        m.edited = {first['block']:first}
        m.mode = 'first'
        m.identity.update(mode='first',drive=body)

    def consume(self,xq,previous=None):
        require(xq.ndim==3 and xq.shape[2]==32 and xq.dtype=='<i8' and
                np.all((xq>=-Q24)&(xq<=Q24)),'control packet format')
        x = xq.astype('<f4')/np.float32(Q24)
        return self.model.forward(x,previous=previous)


def joint_batch(j,controller,native,carrier,previous=None):
    """Internal prevalidated (B,T,D) carriers only. Does not authorize or dispatch any actions."""
    require(j.size==controller.size and carrier.ndim==3 and carrier.shape[2]==j.d and
            0<carrier.shape[0]*carrier.shape[1]<=192,'single tile')
    batch,ticks,d = carrier.shape
    h,q = j.decode(carrier.reshape(-1,d))
    roles,mem,slots,margin,live_margin = j.unpack(j.affine(h))
    require(margin>0 and live_margin>0,'ambiguous memory')
    scores = native.read([snap(pair,k) for k,pair in enumerate(roles)])
    hidden,heads,terminal = controller.consume(q.reshape(batch,ticks,32),previous)
    return dict(scores=[z.reshape(batch,ticks,-1) for z in scores],mem=mem.reshape(batch,ticks,4),
                slots=slots.reshape(batch,ticks,3),hidden=hidden,heads=heads,terminal=terminal)


def verify(args,size,expected):
    start = perf_counter()
    native = Native()
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        j = Joint(size,args.models,args.drives,args.patch,WideOuter(tmp))
    for rev,(_,source,k,op,val) in enumerate(operations()):
        if rev==240:
            break
        j.write(source,k,op,val,rev)
    control = Controller(args.models,args.drives,size)
    q,legal = events()
    b,t,_ = q.shape
    n = b*t
    rng = np.random.default_rng(601)
    a = rng.integers(0,2,size=(n,73),dtype=np.int32)
    p,r = [rng.integers(-16,17,size=(n,length),dtype=np.int32) for length in (12,23)]
    p[:,0] = r[:,0] = 16
    ids = np.arange(n)*17%733
    key = np.arange(n)*19%80
    carrier = j.synthesize(a,p,r,ids,key,q.reshape(-1,32)).reshape(b,t,j.d)
    install = perf_counter()-start
    start = perf_counter()
    out = joint_batch(j,control,native,carrier)
    seconds = perf_counter()-start
    require(np.array_equal(out['mem'].reshape(n,4),j.legacy[ids]),'old memory')
    require(all(np.array_equal(y,j.single_read(k)) for y,k in zip(out['slots'].reshape(n,3),key)),'slots')
    proposals = original.proposals(out['heads'],legal)
    got = dict(hidden=digest(out['hidden']),states=digest(out['terminal']),
               actions=digest(proposals.astype('u1')),heads={k:digest(v) for k,v in out['heads'].items()})
    checks = {k:value==expected[k] for k,value in got.items()}
    require(checks['actions'],'original action receipt')
    # Independently run the untransported controls at the identical batch geometry.
    raw_h,raw_heads,raw_terminal = control.consume(q)
    targets = dict(hidden=digest(raw_h),states=digest(raw_terminal),
                   actions=digest(original.proposals(raw_heads,legal).astype('u1')),
                   heads={k:digest(v) for k,v in raw_heads.items()})
    require(got==targets,'independent equal-geometry byte check')
    # To measure sensitivity to batching, repeat the original input five times.
    tall,wide,trunk = control.consume(np.tile(q,(5,1,1)))
    wide_views = {k:v[:2] for k,v in wide.items()}
    wide_report = dict(hidden=digest(tall[:2]),states=digest(trunk[:,:,:2]),
        actions=digest(original.proposals(wide_views,legal).astype('u1')),
        heads={k:digest(v) for k,v in wide_views.items()})
    def peak(a,b):
        return float(abs(a.astype(float)-b.astype(float)).max())
    batching = dict(heads=max(peak(wide_views[k],raw_heads[k]) for k in raw_heads),
                    hidden=peak(tall[:2],raw_h),states=peak(trunk[:,:,:2],raw_terminal),
                    changed=int(np.sum(original.proposals(wide_views,legal)!=proposals)),
                    matches_archive={k:v==expected[k] for k,v in wide_report.items()})
    return dict(size=size,samples=n,match_archive=checks,replayed=got,install_seconds=install,seconds=seconds,
                same_geometry=bool(got==targets),batch_change=batching,
                receipt=control.model.receipt())


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ['models','drives','patch']:
        p.add_argument(name,type=Path)
    p.add_argument('--size',nargs='+',choices=SIZES,default=list(SIZES))
    args = p.parse_args()
    baseline = {s['size']:s['control']['reference'] for s in map(json.loads,
        Path(__file__).with_name('results.jsonl').read_text().splitlines())}
    for k in args.size:
        print(json.dumps(verify(args,k,baseline[k]),sort_keys=True,allow_nan=False),flush=True)
