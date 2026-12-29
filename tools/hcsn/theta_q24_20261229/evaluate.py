"""Single committed draw. This command refuses to reuse its output directory."""
import json
from pathlib import Path
import platform
import re
import resource
import sys
import tempfile
import time

import numpy as np
import scipy
from scipy.special import erfcx
from .kernels import F,Q,Native,need,sha
from .lock import inputs,lock,bits,PUB


def metric(y,truth,ref):
    residual=y-truth
    return dict(sse=float(residual@residual),max_abs=float(max(abs(residual))),
                peak_shift_from_selected=float(max(abs(y-ref))))


def measure(main,folder,pin):
    need(re.fullmatch("[0-9a-f]{40}",pin) is not None,"commit")
    src=(PUB/"LOCK.json").read_bytes()
    frozen=json.loads(src)
    need(lock(main)==frozen,"source or vector drift")
    m,u=inputs(main)
    init=np.rint(u*Q).astype("<i8")
    v=np.asarray(frozen["weights"],dtype="<u8")
    with tempfile.TemporaryDirectory() as temp:
        h=Native(temp)
        w=h.repair(init,v.astype("<i8")-init)
        need(h.report==frozen["built"] and sha(w.tobytes())==frozen["q24_le_u64"],"kernel and bytes")
        folder.mkdir(exist_ok=False)
        snap=dict(commit=pin,lock=sha(src),seed=29012027,n=4096)
        (folder/"DRAW.json").write_text(json.dumps(snap,indent=2)+"\n")
        generator=np.random.Generator(np.random.PCG64(snap["seed"]))
        t=np.power(10.,generator.uniform(-3.,3.,size=snap["n"]))
        truth=erfcx(np.sqrt(t))+.05*t*(t-.2)/(1+t)**3
        x=m.features(t)
        q=bits(x)
        start=time.perf_counter_ns()
        dots=h.run(w,q)
        seconds=(time.perf_counter_ns()-start)*1e-9
    reference=x@u
    ys={"original":x@m.weights,"selected":reference,"f32":x@u.astype("<f4"),
        "nearest":x@(init/Q),"balanced_f64_features":x@(w/Q),
        "balanced_hia":dots[:,0]/(Q*F),"term_truncation":dots[:,1]/Q,
        "final_truncation":(dots[:,0]//F)/Q}
    results={name:metric(y,truth,reference) for name,y in ys.items()}
    for name,y in ys.items():
        err=y-ys["balanced_hia"]
        results[name].update(peak_shift_from_hia=float(max(abs(err))),
                             sha256_f64=sha(y.astype("<f8").tobytes()))
    need(np.all(dots[:,0]//F>=dots[:,1]) and np.all(dots[:,0]//F-dots[:,1]<len(w)),
         "floor identity")
    baseline=results["original"]["sse"]
    got=results["balanced_hia"]
    doc=dict(**snap,python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
             dates=sha(t.tobytes()),truth=sha(truth.tobytes()),x=sha(x.tobytes()),q=sha(q.tobytes()),
             dots=sha(dots.tobytes()),read_and_check_seconds=seconds,
             peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             metrics=results,passes=got["sse"]<=baseline,
             sse_minus_selected=got["sse"]-results["selected"]["sse"],
             sse_vs_original=got["sse"]/baseline,
             ideal_feature_bound=frozen["ideal_feature_bound"],
             peak_floor_gap_units=int((dots[:,0]//F-dots[:,1]).max()))
    with (folder/"RESULT.json").open("x") as f:
        json.dump(doc,f,indent=2,allow_nan=False)
        f.write("\n")
    print(json.dumps(got))


if __name__=="__main__":
    measure(Path(sys.argv[1]).resolve(),Path(sys.argv[2]),sys.argv[3])
