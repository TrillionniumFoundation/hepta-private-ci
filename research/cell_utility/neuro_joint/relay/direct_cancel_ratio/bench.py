"""Invoke both native verifiers on normalized first replies without side effects."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_value.replay import q
from ..direct_cancel_exact.bench import inputs
from ..direct_cancel_exact.compare import normalize
from ..direct_cancel_gate.gate import policy
from .compare import resolve,FRAME
from .native import build,Trial


def verify(data):
    groups = defaultdict(Counter)
    histogram = Counter()
    times = Counter()
    h = sha256()
    with TemporaryDirectory() as d:
        fns,metadata,construction = build(Path(d))
        for i,(tag,args,coarse,control,minimum) in enumerate(inputs(data)):
            prior,base,r,p,s,mode = args
            tick = now()
            x = normalize(*args)
            times["normalize"] += now()-tick
            wire,expected,steps,answer = resolve(x)
            ok,w,v = answer
            check(ok==(control is not None),"decision")
            if ok:
                check(control==policy(prior,base,r,F(w,v)),"posterior")
            status = 104 if wire is None else expected[0]
            if wire is not None:
                tick = now()
                raw = FRAME.pack(*x)
                times["encode"] += now()-tick
                check(raw==wire,"encode")
                tick = now()
                guard = Trial(wire)
                times["marshal"] += now()-tick
                for name in (("hia","c") if i%2 else ("c","hia")):
                    times[name] += guard.invoke(fns[name],expected)
            histogram[str(steps)] += 1
            h.update(encoded([tag,x,status,steps,ok,str(w),str(v)])+b"\n")
            for name in ("combined",tag,"paid" if p else "free","service_"+str(mode)):
                row = groups[name]
                row["n"] += 1
                row["buys"] += int(ok)
                row["fee"] += p*ok
                row["width_retry"] += int(status==103)
                row["input_retry"] += int(status==104)
                row["retry_buy"] += int(status>=103 and ok)
                row["walks"] += int(steps>0)
                row["largest_field"] = max(row["largest_field"],max(x).bit_length())
                row["max_b"] = max(row["max_b"],x[2])
                row["max_output_bits"] = max(row["max_output_bits"],max(v,w).bit_length() if ok else 0)
    for v in groups.values():
        v["fee"] = q(v["fee"])
    report = dict(groups=dict(groups),walks=histogram,commitment=h.hexdigest(),binding=metadata)
    return report,dict(times,**construction)
