from pathlib import Path
import json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from sensor_tiers import scan as F,onescan as O
from digit_pipeline.pipeline import check,tag
from run_stem import authored


def run(data,weights):
    panels,_=F.data_panels(data)
    records=[r for a,_ in panels for r in a]
    truth=np.array([r[0] for _,meta in panels for r in meta])
    q=O.features(records)
    refs=json.loads((HERE/'AUDIT.json').read_bytes())['versions']
    metrics={}
    ticks=0
    op=O.PulseGate()
    seq=O.progress(weights,q)
    for _ in range(3):
        start=time.perf_counter_ns()
        tier,scores,read=next(seq)
        ticks+=time.perf_counter_ns()-start
        decisive,_=O.statuses(scores,O.E64)
        check(decisive.all())
        rows,leaders=F.score(scores,panels,truth,op)
        old=refs[tier]['decisions']['f64']
        check(all(p['rank_digest']==r['rank'] and
            {k:v['sha256'] for k,v in p['controls'].items()}==r['outcomes'] for p,r in zip(rows,old,strict=True)))
        metrics[tier]=dict(**read,fraction=read['refined']/read['full'],matches_f64=True,
            min_gap=float(np.diff(np.sort(scores),axis=-1).min()),wall_ns=ticks)
        print(tier,read,flush=True,file=sys.stderr)
    check(next(seq,None) is None)
    demo=O.infer(weights,authored())
    return dict(versions=metrics,hia=op.op.calls,authored=demo,authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
