"""Recompute timing and archive identities without repeating fits or timings."""
from pathlib import Path
from hashlib import sha256
import json,statistics,itertools,numpy as np
here=Path(__file__).resolve().parent
sha=lambda p:sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads((here/p).read_text())

def review():
    pin_counts={}
    for name in ['SOURCE_MANIFEST','DEPLOY_MANIFEST','TABLE_MANIFEST']:
        p=read(name+'.json')['files']
        for rel,h in p.items():assert sha(here.parent/rel)==h
        pin_counts[name]=len(p)
    runs={}
    for name in ['DEPLOY','TABLE']:
        source=read(name+'.json')
        rec=source['timing']
        assert source['manifest']==sha(here/(name+'_MANIFEST.json'))
        order=list(rec['rounds'][0])
        assert set(tuple(z) for z in rec['rounds'])==set(itertools.permutations(order))
        blocks=0
        checks=0
        for clock in ['wall_ms','process_ms']:
            stats=rec['summary'][clock]
            rows=[{m:d[clock] for m,d in r.items()} for r in rec['rounds']]
            for m in order:
                for r in rows:
                    w=r[m]
                    assert all(v>0 for v in w.values())
                    assert abs(sum(v for k,v in w.items() if k not in ['total','train','train_without_init'])-w['total'])<1e-9
                    assert abs(w['train']-w['initialization']-w['train_without_init'])<1e-9
                    assert w['total']>=w['train']
                    blocks+=1
                for k,median in stats['medians'][m].items():
                    assert statistics.median([r[m][k] for r in rows])==median
                    checks+=1
            for k,triple in stats['ratios'].items():
                numerator,tail=k.split('_over_')
                denominator,metric=tail.split('_',1)
                vals=[r[numerator][metric]/r[denominator][metric] for r in rows]
                assert [statistics.median(vals),min(vals),max(vals)]==triple
                checks+=3
        runs[name]=dict(timing_blocks=blocks//2,summary_values=checks)
    results=read('RESULT.json')
    assert results['weights_sha256']==sha(here/'WEIGHTS.npz')
    archive=np.load(here/'WEIGHTS.npz',allow_pickle=False)
    direct=archive['pred_direct']
    models=results['models']
    for key,row in models.items():
        pred=archive['pred_'+key]
        assert len(pred)==10992
        assert sum(row[s]['direct_diff'] for s in ['fit','validation','public'])==int((pred!=direct).sum())
    assert read('AUDIT.json')['passed'] and read('TABLE.json')['passed']
    from .table import approximate
    from .deploy import Lean
    H,V,c=approximate(Lean())
    proof=read('INTERPOLATION.json')
    for key,a in [('physical_centered',H),('normalized_cost',V)]:
        assert sha256(a.tobytes()).hexdigest()==proof['results'][key]['coefficient_hash']
        assert 0<proof['results'][key]['total_same_input']<3.58e-11
    return dict(passed=True,pins=pin_counts,timings=runs,models=len(models),
                coefficient_hashes_reproduced=True,py_sha=sha(Path(__file__)))
if __name__=='__main__':print(json.dumps(review(),indent=2))
