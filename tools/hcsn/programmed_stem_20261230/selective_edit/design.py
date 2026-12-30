"""Freeze from only the original synthetic key archive. No panel imports or evaluation."""
from pathlib import Path
from hashlib import sha256
import json
from math import isqrt
import sys
import numpy as np
if __package__:
    from .gate import high,scores,top_margin,require
else:
    from gate import high,scores,top_margin,require

HERE = Path(__file__).resolve().parent
PINS = {
    "knowledge_distill/compress.py": "84391dc1c2e2d1d297c65b44ddb8d696b36ab8dedf179ddf6cba1737c41f0fbf",
    "knowledge_distill/LOCK.json": "17a93ec55ffdb3a55d7091f4dd1e7c0c9ada1a9e6434a5eeebd896cef47ee133",
    "knowledge_distill/readout.py": "6adde61b06d7826ab0e3dee686808d4e9ac282684c4050261d31d996ec6ba6e8",
    "knowledge_stem/WEIGHTS.json": "224b575342696dc9e5855e40869e12f908c2dfe243d56da19df83d94385ef5fb",
    "knowledge_stem/direct.py": "c97494319f6197538c55c6b77d989a81e19f427b5fb58a19688ced9712562718"
}
for file,pin in PINS.items():
    require(sha256((HERE.parent/file).read_bytes()).hexdigest()==pin,'source drift '+file)
sys.path.insert(0,str(HERE.parent))
from knowledge_distill.compress import compress,MODES


def encoded(v):
    return json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n'


def norm_bound(w):
    square = int(np.max((w*w).sum(1)))
    return isqrt(square-1)+1


def build(archive):
    full,ids,_,_ = compress(archive)
    result,tables = {},{}
    for name in MODES:
        x,y = full[name]
        require(x.dtype==np.int64 and np.array_equal(high(scores(x,x,y)),y),'synthetic labels')
        initial = np.asarray(ids[name]['gain']).T.ravel().tolist()
        p = scores(x,x[initial],y[initial])
        good = high(p)==y
        radius_scale = 2*norm_bound(x)
        smallest = int(top_margin(p)[good].min())
        radius = (smallest-1)//radius_scale
        tau = radius*radius_scale
        require(np.all(high(p,tau)[good]==y[good]),'prototype retention')
        require(np.any(high(p,tau+radius_scale)[good]!=y[good]),'radius not maximal')
        q = p.copy()
        extra = []
        steps = []
        while True:
            keep = high(q)==y
            wrong = np.flatnonzero(~keep)
            if not len(wrong):
                break
            projected = x@x[wrong].T
            favorite = q.max(1)[:,None]
            own = y[:,None]==y[wrong]
            gain = (own&~keep[:,None]&(projected>favorite)).sum(0)
            damage = (~own&keep[:,None]&(projected>=favorite)).any(0)
            net = np.where(damage,0,gain)
            if net.max()==0:
                break
            j = int(net.argmax())
            k = int(wrong[j])
            extra.append(k)
            q[:,y[k]] = np.maximum(q[:,y[k]],projected[:,j])
            improved = high(q)==y
            require(not np.any(keep&~improved) and np.sum(improved&~keep)==net[j],
                    'nonmonotonic replay')
            steps.append(int(net[j]))
        final = initial+extra
        require(len(set(final))==len(final) and np.array_equal(q,scores(x,x[final],y[final])),
                'replay')
        tables[name] = ((x[initial],y[initial]),(x[final],y[final]))
        result[name] = dict(base=initial,extra=extra,gains=steps,templates=len(x),
                first=int(good.sum()),last=int((high(q)==y).sum()),
                R=radius_scale//2,min_gap=smallest,radius=radius,threshold=tau,
                keys_sha256=sha256(x[final].astype('<i4').tobytes()).hexdigest(),
                labels_sha256=sha256(y[final].astype('i1').tobytes()).hexdigest())
    sources = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in ('gate.py','design.py')}
    profile = dict(schema='hepta.selective-edit.v1',sources=sources,earlier=PINS,
                   scope='authored-templates-only',modes=result,authority='DENY_ALL',external_actions=0)
    return tables,profile


if __name__=='__main__':
    _,profile = build(Path(sys.argv[1]))
    sys.stdout.buffer.write(encoded(profile))
