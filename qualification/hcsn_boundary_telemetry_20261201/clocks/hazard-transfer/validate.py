"""Cross-check raw outcome totals, every stored aggregate, and the batched root inversion."""
import gzip
import json
import sys
from pathlib import Path
import numpy as np
from study import brownian_cdfs
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from clock_inverse import first_passage, invert_finite

def check(root):
    result=json.loads(Path(__file__).with_name('results.json').read_bytes())
    largest=0.
    datafiles={'reserve8':root/'coherent-path/reserve8-paths.json.gz',
               'new24':root/'new-allen-panel/landmarks.json.gz'}
    for name,datafile in datafiles.items():
        raw=json.load(gzip.open(datafile))
        direct={d:sum(int(row[4]) for row in obj['rows']) for d,obj in raw.items()}
        predicted=result['held_by_donor'][name]
        assert len(predicted)==36
        for arm,out in predicted.items():
            t=np.array(out['scores'])
            np.testing.assert_equal(t[:,3],[direct[d] for d in sorted(raw)])
            joined=np.r_[np.mean(t[:,:2],axis=0),np.sum(t[:,2:],axis=0)]
            aggregate=result['measurements'][name]['estimates'][arm]
            largest=max(largest,float(np.max(abs(joined-aggregate))))
            assert out['floored_outcomes']==0
    g=np.random.default_rng(4512304)
    early=np.exp(g.uniform(-12,-.02,size=80))
    conditional=np.exp(g.uniform(-12,-.02,size=80))
    later=early+(1-early)*conditional
    calc=brownian_cdfs(early,later)
    exact=np.array([first_passage([5.,10.,15.,20.],*invert_finite(5.,a,15.,b)) for a,b in zip(early,later)])
    delta=float(np.max(abs(calc-exact)))
    assert delta<3e-9 and largest<1e-12
    return dict(separate_scalar_inversion_max_abs=delta,stress_pairs=80,group_aggregate_max_abs=largest,
                verified_score_floors=0,verified_models_per_external_cohort=36)

if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
