"""No scorer imports. Recompute powers and the entire prefix ledger in Decimal."""
from decimal import Decimal,localcontext
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

D = Decimal
one = D(1)
two = D(2)
zero = D(0)


def verify(folder,replay,panel_file,size):
    card = json.loads((folder/(size+'.json')).read_bytes())
    raw = panel_file.read_bytes()
    ref = json.loads((replay/(size+'.json')).read_bytes())
    assert sha256(raw).hexdigest()==card['panel']==ref['panel']
    assert card['source']==ref['parent'] and card['first_drive']==ref['pin']
    panel = json.loads(raw)
    archive = folder/(size+'.npz')
    assert sha256(archive.read_bytes()).hexdigest()==card['artifact_sha256']
    with np.load(archive,allow_pickle=False) as f:
        w,x,theta,preds,events = [f[k] for k in ('weights','features','source','experts','events')]
    assert w.shape==theta.shape==x.shape==(len(events),3) and w.dtype==np.float32
    assert np.array_equal(x[:,2],np.ones(len(x)))
    assert preds.shape==(len(w),5) and np.isfinite(preds).all()
    names = ('unmodified','inside','compact_mix','no_stem','ema')
    with np.load(replay/(size+'.npz'),allow_pickle=False) as f:
        for j,name in enumerate(names):
            arr = f[name]
            assert sha256(arr.tobytes()).hexdigest()==ref['outputs'][name]
            np.testing.assert_array_equal(arr,preds[:,j])
    count = 0
    max_error = peak_gap = peak_rounding = max_budget_gap = zero
    recomputed = (w*x).sum(1,dtype='<f4').clip(0,1)
    np.testing.assert_array_equal(recomputed,events[:,0])
    with localcontext() as ctx:
        ctx.prec = 60
        cap = D(5).ln()/two
        for s in panel:
            expert = [zero]*5
            mix = cumulative = zero
            for y in s['y'][8:]:
                values = [D(float(v)) for v in preds[count]]
                prev = sum((-two*v).exp() for v in expert)
                # Compute both counterfactual potential increments from scratch.
                def potential(bit):
                    updated = [v+(bit-a)**2 for v,a in zip(expert,values)]
                    phi = sum((-two*v).exp() for v in updated)
                    return -(phi/prev).ln()/two
                g0,g1 = potential(0),potential(1)
                lo = one-g1.sqrt()
                hi = g0.sqrt()
                assert lo<=hi+D('1e-50')
                p = D(float(recomputed[count]))
                excess = max(zero,p**2-g0,(one-p)**2-g1)
                max_error = max(max_error,abs(excess-D(float(events[count,5]))))
                src = sum(D(float(a))*D(float(b)) for a,b in zip(x[count],theta[count]))
                selected = min(hi,max(lo,src))
                assert abs(selected-D(float(events[count,9])))<D('1e-11')
                feat = [D(float(a)) for a in x[count]]
                scale = (selected-src)/sum(a*a for a in feat)
                original = [D(float(a)) for a in theta[count]]
                for a,b,v in zip(feat,original,w[count]):
                    ideal = b+scale*a
                    assert abs(ideal-D(float(v)))<=D('1e-11')+abs(ideal)*D('1e-7')
                cumulative += excess
                mix += (p-y)**2
                expert = [v+(y-a)**2 for v,a in zip(expert,values)]
                gap = mix-min(expert)
                max_budget_gap = max(max_budget_gap,gap-cumulative)
                assert gap<=cap+cumulative
                peak_gap = max(peak_gap,gap)
                count += 1
            peak_rounding = max(peak_rounding,cumulative)
        assert len(events)==count==card['score_count'] and max_error<D('1e-12')
        return dict(size=size,panel=card['panel'],digits=ctx.prec,prefixes=count,
                    outcome_checks=count*2,corrected_coordinates=count*3,streams=len(panel),
                    max_recomputed_excess_difference=float(max_error),max_cumulative_excess=float(peak_rounding),
                    max_prefix_regret=float(peak_gap),headroom=float(cap-max_budget_gap))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    for size in sys.argv[4:]:
        print(json.dumps(verify(*map(Path,sys.argv[1:4]),size),allow_nan=False),flush=True)
