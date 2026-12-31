"""Post-hoc comparison with the same HIA kernel consuming a clamped linear start."""
from pathlib import Path
from fractions import Fraction as F
import base64
import hashlib
import json
import math
import sys
import zlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from entry_runtime import D,save,check,exact_step
from entry_native import build
from entry_common import (M,Q,K,T,CAP,Bridge,DRIFTS,inputs,matrix,backward,save_records,
                          carry_bound,sha)
from dynamic import GRID,SPLITS


def select(key):
    target = F(key,100000)
    if target<GRID[0]:
        return 0,0,F(0)
    if target>GRID[-1]:
        return 51,51,F(0)
    j = next(i for i,x in enumerate(GRID) if x>target)
    return j-1,j,(target-GRID[j-1])/(GRID[j]-GRID[j-1])


def evaluate(bridge,p,r,back,key):
    left,right,v = select(key)
    # Largest remainder on two ordered coordinates, left wins ties.
    units = v*Q
    n = math.floor(units)
    n += int(units-n>F(1,2))
    state = [0]*M
    state[right] += n
    state[left] += Q-n
    init = abs(F(n,Q)-v)
    check(init<=F(1,2*Q))
    oracle = list(state)
    hi = lo = expected = 0
    span = max(r)-min(r)
    tv = bound = 0
    trace = hashlib.sha256()
    results = {}
    for k in range(1,36):
        actual = bridge.activate(state,hi,lo)
        exact,local,_,_ = exact_step(oracle,p,r,expected)
        check(actual==exact)
        trace.update(bridge.dst.raw)
        state,hi,lo = actual[:M],actual[-2],actual[-1]
        oracle = exact[:M]
        expected = exact[-2]*Q+exact[-1]
        bound += tv*span
        tv += local
        reference = ((1-v)*back[k][left]+v*back[k][right])/(Q**k)
        error = abs(F(expected,Q*Q)-reference)
        upper = F(bound,Q**3)+k*init*span/Q
        check(error<=upper)
        if k in T:
            results[k] = (expected,math.ceil(error*K),math.ceil(upper*K))
    return results,trace.hexdigest()


def audit(fn):
    receipt = json.loads((D/"ENTRY.json").read_bytes())
    raw = zlib.decompress(base64.b64decode((D/"ENTRY_POINTS.z.b64").read_bytes()))
    check(sha(raw)==receipt["points"])
    primary = json.loads(raw)
    verified = {(u,key,k):row for values in primary.values() for row in values for u,key,k in [row[:3]]}
    fields,_,_ = inputs()
    records = {name:[] for name in SPLITS}
    signatures = []
    for i,u in enumerate(DRIFTS):
        b,p,r = matrix(fields,"quadratic",i)
        bridge = Bridge(fn,b,M,1)
        back = backward(p,r)
        for mode,distances in SPLITS.items():
            for d in distances:
                values,code = evaluate(bridge,p,r,back,d)
                signatures.append([u,d,code])
                for k,(value,error,upper) in values.items():
                    row = verified[u,d,k]
                    a,bound = row[5:7]
                    lo,hi,guard = carry_bound(a,bound,error,upper)
                    # Compare two possible *rounded* maximum deviations. Strict
                    # inequalities certify direction despite unknown endpoints.
                    comparison = 1 if row[13]<lo else -1 if row[12]>hi else 0
                    records[mode].append([u,d,k,value,error,upper,lo,hi,guard,comparison])
    summary = {}
    for key,points in records.items():
        summary[key] = dict(total=len(points),linear_passed=sum(v[8]<=CAP for v in points),
                 linear_max_bound=max(v[8] for v in points),linear_max_lo=max(v[6] for v in points),
                 linear_max_hi=max(v[7] for v in points),linear_sum_lo=sum(v[6] for v in points),
                 linear_sum_hi=sum(v[7] for v in points),entry_smaller=sum(v[-1]==1 for v in points),
                 entry_larger=sum(v[-1]==-1 for v in points),uncertain=sum(v[-1]==0 for v in points))
    return records,summary,signatures


if __name__=="__main__":
    with build() as (fn,direct,receipt):
        rows,summary,traces = audit(fn)
    code = save_records("LINEAR_POINTS.z.b64",rows)
    save("LINEAR.json",dict(post_hoc=True,build=receipt,scale=K,points=code,
                            summary=summary,traces=traces))
    print(json.dumps(summary,sort_keys=True))
