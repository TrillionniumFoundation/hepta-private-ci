"""Reuse the unaltered training/evaluation harness with bounded.forward."""
import sys,traceback,time,json
from unittest.mock import patch
import numpy as np
from . import network as B,bounded as A,corrected as C
from .network_qualify import here,hashfile,evaluate,check


def stability(row):
    w=np.array(row['history'][-1]['raw'])
    cfg=B.decode(w,channels=row['channels'])
    runs,qs=A.find(cfg)
    stats=[A.diagnostics(cfg,q) for q in qs]
    e=[min([float(np.linalg.norm(np.array(s['final_q'])-q)) for q in qs],default=None)
       for s in row['stress']['rows']]
    return dict(runs=runs,solutions=stats,nearest_tail_q=e,
           passed=bool(len(stats)>0 and all(r['passed'] for r in stats)))


def run():
    pin=here/'BOUNDED_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    prior=json.loads((here/'CORRECTED_RESULT.json').read_text())
    (train,y),(X,t)=B.dataset()
    results=[]
    checked=[]
    with patch.object(B,'forward',A.forward):
        for old in prior['arms']:
            channel=old['channels']
            derivative=check(channel)
            checked.append(derivative)
            orig=np.array(old['history'][-1]['raw'])
            hold=evaluate(orig,channel,X,t)[0]
            stress=C.stability(orig,channel,X)
            fit=C.fit(channel,train,y,X,t)
            diag=stability(fit)
            gate=min(q['min_mobility'] for q in [*fit['stress']['rows'],*stress['rows']])
            results.append(dict(channels=channel,prev_weights=hold,prev_stress=stress,
                           trained=fit,stationary=diag,min_mobility=gate,
                           passed=bool(gate>=.06299 and fit['passed'] and diag['passed'])))
    return dict(manifest=hashfile(pin),arms=results,derivative=checked,dimension=A.WIDTH,
            passed=bool(all(x['passed'] for x in [*checked,*results])))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'BOUNDED_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

