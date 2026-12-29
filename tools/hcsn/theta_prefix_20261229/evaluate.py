"""Compute and verify the prefix witness before any second draw."""
import json
from pathlib import Path
import re
import resource
import sys
import tempfile
import time

import numpy as np
from scipy.special import erfcx
from ..theta_q24_20261229.evaluate import metric
from .solve import (FIRST,PUB,FREEZE,sha,need,F,Q,N,inputs,search,certificate,bits,gate,Native)


def frozen(main):
    m,u=inputs(main)
    x=m.features(np.array([0.,.2]))
    target=x@m.weights
    old=(FIRST/"LOCK.json").read_bytes()
    need(sha(old)=="6a3e8799aa9b72c22c3a5b2752272532926d101ac4dc7cdbc3380b154bebc9ce","first edit")
    base=np.asarray(json.loads(old)["weights"],dtype="<i8")
    w,history=search(u,x,target)
    need(gate(w,m.weights,x,target) is not None,"both anchors on actual hardware")
    with tempfile.TemporaryDirectory() as d:
        h=Native(d)
        v=h.repair(base,w-base)
        observed=h.run(v,bits(x))[:,0]/(Q*F)
        need(h.report==json.loads(old)["built"],"program drift")
    files=[Path(__file__).with_name(n) for n in ("solve.py","evaluate.py","test_prefix.py")]
    files.extend(Path(__file__).parent.parent/"theta_q24_20261229"/n for n in
                 ("theta.hepta","kernels.py","abel.py","lock.py","evaluate.py"))
    return dict(protocol=FREEZE,old_sha256=sha(old),history=history,
                q24_u64_le=sha(v.tobytes()),weights=v.tolist(),changed=int((base!=w).sum()),
                absolute_change_units=int(sum(abs(base-w))),all_time=certificate(m,u,w),
                l2=float(np.linalg.norm(w/Q-m.weights)),built=h.report,
                drift_ordinary=(x@(w/Q)-target).tolist(),drift_integer=(observed-target).tolist(),
                sources={a.parent.name+"/"+a.name:sha(a.read_bytes()) for a in files})


def experiment(main,folder,pin):
    need(re.fullmatch("[0-9a-f]{40}",pin) is not None,"pin")
    seal=(PUB/"LOCK.json").read_bytes()
    data=frozen(main)
    need(data==json.loads(seal),"lock drift")
    m,u=inputs(main)
    base=np.asarray(json.loads((FIRST/"LOCK.json").read_bytes())["weights"],dtype="<i8")
    with tempfile.TemporaryDirectory() as d:
        h=Native(d)
        w=h.repair(base,np.asarray(data["weights"],dtype="<i8")-base)
        need(sha(w.tobytes())==data["q24_u64_le"],"materialized row")
        folder.mkdir(exist_ok=False)
        meta=dict(lock=sha(seal),pin=pin,seed=2912202602,n=8192)
        (folder/"DRAW.json").write_text(json.dumps(meta,indent=2)+"\n")
        g=np.random.Generator(np.random.PCG64(meta["seed"]))
        t=np.power(10.,g.uniform(-3.,3.,meta["n"]))
        target=erfcx(np.sqrt(t))+.05*t*(t-.2)/(1+t)**3
        x=m.features(t)
        q=bits(x)
        before=time.perf_counter_ns()
        old=h.run(base.astype("<u8"),q)
        new=h.run(w,q)
        seconds=(time.perf_counter_ns()-before)*1e-9
    ref=x@u
    outputs=dict(original=x@m.weights,selected=ref,f32=x@u.astype("<f4"),
                 nearest=x@(np.rint(u*Q)/Q),paired=old[:,0]/(Q*F),prefix=new[:,0]/(Q*F))
    scores={k:dict(**metric(v,target,ref),array_sha256=sha(v.tobytes())) for k,v in outputs.items()}
    summary={key:scores["prefix"][key]/scores["paired"][key] for key in
             ["peak_shift_from_selected","sse","max_abs"]}
    result=dict(**meta,digests={k:sha(v.tobytes()) for k,v in
                dict(t=t,x=x,features=q,target=target,paired=old,prefix=new).items()},
                scores=scores,ratios=summary,passes=summary["peak_shift_from_selected"]<1,
                target_sse_better=summary["sse"]<1,read_and_check_total_s=seconds,
                process_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (folder/"RESULT.json").open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print(json.dumps(summary))


if __name__=="__main__":
    root=Path(sys.argv[1])
    if len(sys.argv)==2:
        print(json.dumps(frozen(root),indent=2,allow_nan=False))
    else:
        experiment(root,Path(sys.argv[2]),sys.argv[3])
