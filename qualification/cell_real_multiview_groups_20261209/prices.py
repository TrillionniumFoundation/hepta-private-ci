"""Finite exact deployment-price intervals using already recorded development scores."""
from fractions import Fraction
import gzip
import hashlib
import itertools
import json
import sys
from pathlib import Path


def rational(x):
    return f"{x.numerator}/{x.denominator}"


def main(root):
    blob=(root/"mfeat-checkpoint.json.gz").read_bytes()
    checkpoint=json.loads(gzip.decompress(blob))
    out=[]
    for stage in checkpoint["stages"]:
        rows=stage["selected_by_k"]
        mse={i+1:Fraction.from_float(t[2]) for i,t in enumerate(rows)}
        def winner(t):
            return min(mse,key=lambda k:(mse[k]+(k-1)*t,k))
        events={Fraction(0)}
        for i,j in itertools.combinations(mse,2):
            cross=(mse[i]-mse[j])/(j-i)
            if cross>=0:
                events.add(cross)
        events=sorted(events)
        regimes=[]
        for i,t in enumerate(events):
            end=events[i+1] if i+1<len(events) else None
            mid=(t+end)/2 if end is not None else t+1
            at,inside=winner(t),winner(mid)
            if at!=inside or not regimes or regimes[-1]["group_above"]!=inside:
                regimes.append(dict(fee=rational(t),fee_approx=float(t),group_at=at,group_above=inside))
            assert at==min(mse,key=lambda k:(mse[k]+(k-1)*t,k))
        for f,k in stage["selections"]:
            assert winner(Fraction.from_float(float(f)))==k
        out.append(dict(examples=stage["examples"],regimes=regimes,
                        all_intersection_points=len(events),minimum_dev_mse=[float(v) for v in mse.values()]))
    result=dict(posthoc=True,new_fits=0,condition="binary64 archived development risks treated as exact rationals; all nonnegative fees",checkpoint_sha256=hashlib.sha256(blob).hexdigest(),stages=out)
    (root/"PRICE_INTERVALS.json").write_text(json.dumps(result,indent=2)+"\n")
    print([(k["examples"],[(s["fee_approx"],s["group_above"]) for s in k["regimes"]]) for k in out])


if __name__=="__main__":
    main(Path(sys.argv[1]))
