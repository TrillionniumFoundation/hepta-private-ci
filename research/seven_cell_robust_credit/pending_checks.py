"""Verify the integer program via a full attainable-outcome table and direct scans on the boundaries."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys
import numpy as np
from pending import INVALID,LIMIT,LOCK,Span,liability
from pending_device import LIMIT as MAX_SCALE,result
from sense_prepare import check,digest


def loss(d,s):
    u,v = divmod(16*abs(d),s)
    return min(1024,(u+(2*v>=s))**2//4)


def slow(r,s):
    # Independent search for the first integer distance that incurs each attainable loss.
    lo,hi = 0,4*s
    points = {0,r,4*s}
    for j in range(2,65):
        lo,hi = 0,4*s
        while lo<hi:
            mid = (lo+hi)//2
            if loss(mid,s)>=j*j//4:
                hi = mid
            else:
                lo = mid+1
        points.add(lo)
        points.add(lo-1)
    return max(loss(x,s)-loss(x-r,s) for x in points)


def run(h):
    invalids = [(0,0),(1,LIMIT+1),(LIMIT+1,1),(INVALID,LIMIT),(LIMIT,INVALID)]
    for r,s in invalids:
        check(h.raw(r,s)==INVALID,"reject")
    rows = []
    continuations = 0
    for s in range(1,MAX_SCALE+1):
        # Precompute all losses for distances in [-8s, 8s].
        values = np.asarray([loss(x,s) for x in range(-8*s,8*s+1)],dtype=np.int16)
        view = np.lib.stride_tricks.sliding_window_view(values,12*s+1)[::-1]
        row = [h(r,s) for r in range(4*s+1)]
        for j in range(0,len(row),256):
            block = view[0]-view[j:j+256]
            continuations += block.size
            check(block.max(axis=1).tolist()==row[j:j+256] and
                  (-block.min(axis=1)).tolist()==row[j:j+256],"full grid")
        check(row[0]==0 and row[-1]==1024 and row==sorted(row),"endpoints")
        rows.append(row)
    rng = Random(500125)
    tests = {(LIMIT,LIMIT),(0,LIMIT),(LIMIT,1),(LIMIT,3),(1,LIMIT)}
    for s in [1,3,5,31,32,33,512,1000000,1<<48,LIMIT//4,LIMIT-1,LIMIT]:
        for j in range(1,65):
            offset = (2*j-1)*s//32
            for dx in (-1,0,1,2):
                if 0<=offset+dx<=LIMIT:
                    tests.add((offset+dx,s))
    tests.update((rng.randrange(LIMIT+1),rng.randrange(1,LIMIT+1)) for _ in range(1600))
    transcript = sha256()
    for r,s in sorted(tests):
        b = h(r,s)
        check(b==slow(r,s),"large distance")
        check(0<=liability(1,b)<=1088 and 0<=liability(-1,b)<=960,"floor")
        transcript.update(b.to_bytes(2,"little"))
    return dict(program=LOCK,code=digest(Path(__file__)),bounds=result(rows),continuations=continuations,
                wider=len(tests),digest=transcript.hexdigest(),rejected=len(invalids))


if __name__=="__main__":
    h = Span(Path(sys.argv[1]))
    try:
        print(json.dumps(run(h),indent=2,sort_keys=True))
    finally:
        h.close()
