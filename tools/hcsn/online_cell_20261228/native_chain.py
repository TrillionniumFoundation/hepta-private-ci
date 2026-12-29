"""Consume one actual all-layer HIA stream with eight native forecasting experts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import numpy as np

from .check_native_stream import verify_record,directions,digest,PANEL
from .expert_replay import execute,ExpertCore,Switch,NativeAffine,WIDTH,ensure


def analyze(res,pins,replays,native,receipts,out,size):
    raw = (res/'panel.json').read_bytes()
    ensure(sha256(raw).hexdigest()==PANEL,'wrong panel')
    panel = json.loads(raw)
    receipt, = (r for r in receipts if r['size']==size)
    j = receipt['stream']
    lane = j%4
    y = panel[j]['y']
    d = WIDTH[size]
    basis = np.stack([directions(d)[k][0][lane] for k in ('MEM','LEARN')])
    with tempfile.TemporaryDirectory() as tmp:
        core,switch,affine = ExpertCore(tmp),Switch(tmp),NativeAffine(tmp)
        card = verify_record(size,receipt,panel,replays,native,pins[size],affine)
        contents = (native/(size+'.npz')).read_bytes()
        ensure(card['artifact_sha256']==sha256(contents).hexdigest(),'changed native array')
        from io import BytesIO
        with np.load(BytesIO(contents),allow_pickle=False) as f:
            h = f['h'][0,:-1]
            heads = np.stack([f[k][0,:-1,lane] for k in ('MEM','LEARN')],axis=1)
        affine.reset()
        rows,p,signals,masses,base,pair = execute(core,switch,affine,y[:-1],h,basis)
        ensure(np.array_equal(pair,heads),'different native expert inputs')
        ensure(len(rows)==len(y)-1 and core.factor_count==len(rows)
               and switch.calls==len(rows)-1 and np.isfinite(p).all(),'incomplete updates')
        score = p[7:].clip(0,1)
        truth = np.array(y[8:])
        pos = sum(len(s['y'])-8 for s in panel[:j])
        with np.load(replays/(size+'.npz'),allow_pickle=False) as f:
            ref = f['inside'][pos:pos+len(score)]
        def stats(q):
            return dict(brier=float(np.mean((q-truth)**2)),
                    missed=int(np.sum((q>=.5)&(truth==0))),false_positive=int(np.sum((q<.5)&(truth==1))),
                    alerts=int(np.sum(q<.5)),low=float(q.min()),high=float(q.max()))
        np.savez_compressed(out/(size+'.npz'),coefficients=rows,predictions=p,signals=signals,
                            posterior=masses,features=pair,conventional=base)
        return dict(size=size,stream=j,parent=receipt['parent'],drive=receipt['drive_manifest'],
                native_sha=card['artifact_sha256'],positions=len(y),scored=len(score),
                rows=len(rows),words_sha=digest(rows),payload=rows.nbytes,
                prior_updates=switch.calls,experts=core.factor_count,
                hazard_candidates=core.candidates,exact_feature_pairs=len(heads),
                hia=stats(score),baseline=stats(ref),
                max_diff=float(abs(score-ref).max()),flips=int(sum((score>=.5)!=(ref>=.5))),
                artifact=sha256((out/(size+'.npz')).read_bytes()).hexdigest(),
                cores=[v.report['core_sha256'] for v in (core,switch,affine)])


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for key in ('res','ledger','replay','native','receipts','out'):
        p.add_argument(key,type=Path)
    p.add_argument('sizes',choices=tuple(WIDTH),nargs='+')
    a = p.parse_args()
    pins = {r['size']:r for r in map(json.loads,a.ledger.read_text().splitlines())}
    receipts = list(map(json.loads,a.receipts.read_text().splitlines()))
    a.out.mkdir(exist_ok=True)
    for s in a.sizes:
        print(json.dumps(analyze(a.res,pins,a.replay,a.native,receipts,a.out,s),
                         allow_nan=False),flush=True)
