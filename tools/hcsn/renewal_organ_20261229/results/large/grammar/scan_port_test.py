"""Counterfactual bit flips on one deterministic witness per live transition."""
from pathlib import Path
import collections,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import scan_machine as m
import scan_port as port
from scan_predict import rows,keep,payload
from scan_hia import Engine,check
from scan_fetch import sha
from scan_eval import SEAL


def test(deps):
    engine=Engine(deps)
    table=m.weights()
    stream=port.pack_table(table)
    xs=rows()
    seal=(ROOT/'scan_predictions.json').read_bytes()
    check(sha(seal)==SEAL,'seal')
    target=json.loads(seal)['files']['direct']
    values=port.batch(engine,xs,table)
    check(sha(payload(values))==target,'HIA delivery')
    witness={}
    for x in sorted(xs,key=lambda a:(len(a),a)):
        s=0
        for e in x:
            i=s*16+e
            witness.setdefault(i,x)
            s=stream[i]>>11
    check(len(witness)==54,'reachable')
    bybit=collections.defaultdict(collections.Counter)
    cnt=collections.Counter()
    for i,x in witness.items():
        old=port.run(engine,x,stream.__getitem__)
        for j in range(16):
            def perturb(k):
                return stream[k]^(1<<(15-j)) if k==i else stream[k]
            y=port.run(engine,x,perturb)
            label='rejected'if y is None else 'unchanged'if y==old else'wrong_valid'
            cnt[label]+=1;bybit[j][label]+=1
    # Fail closed when a used row contains zero, NaN or infinity; no semantic fallback.
    for val in (0.,np.nan,-np.inf):
        changed=table.copy()
        changed[1,0]=val
        check(port.infer(engine,(1,0),changed.__getitem__)is None,'bad logit')
    # Check exact signed margin. Strictly sub-unit perturbation keeps every sign of the base table.
    amplitudes=np.linspace(-.999,.999,table.size).reshape(table.shape)
    check(stream==port.pack_table(table+amplitudes),'unit margin')
    return dict(n=len(xs),delivery=target,reach=len(witness),counts=dict(cnt),per_column={str(i):dict(v) for i,v in bybit.items()},
                malformed_floats=3,signed_margin=1,backend=engine.details())


if __name__=='__main__':
    result=test(Path(sys.argv[1]).resolve())
    b=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    keep(ROOT/'scan_port_result.json',b,'--check'in sys.argv)
    print(sha(b),result['counts'],result['backend'],flush=True)
