"""Use the HIA V8 kernel for the adaptive arm and every rule swap."""
from itertools import product
import json
import os
from pathlib import Path
import sys

import numpy as np

from quarter_bare import mapped
from splitrisk_offer import G, N, PENALTY, SEED, check, run

PIN = "41575953cd20324b250cc9ddfb644c70859b7b6c7c28d4e8b5885af0e9eb04e4"


def measure(folder,mode):
    check(mode in ("smoke","full"))
    n,seed = (32,82756) if mode=="smoke" else (N,SEED)
    owned = []
    trials = 0
    cases = 0
    rejected = 0
    try:
        fn = mapped(folder,PIN,"splitrisk",owned)["downside_rank"]
        cap = 2**22
        sentinel = 2**64-1
        for a,b,k in product((0,1,2,3,4,5,cap-1,cap,cap+1,sentinel),repeat=3):
            invalid = max(a,b)>cap or k>4
            expected = sentinel if invalid else max(0,a-(1+k)*b)
            check(fn(a,b,k)==expected)
            cases += 1
            rejected += int(invalid)

        def native(pos,neg,score):
            nonlocal trials
            actual = []
            for k,target in zip(PENALTY,score,strict=True):
                values = (fn(int(a),int(b),k) for a,b in zip(pos.flat,neg.flat,strict=True))
                got = np.fromiter(values,dtype=np.int64,count=pos.size).reshape(pos.shape)
                check(np.array_equal(target,got))
                trials += got.size
                actual.append(got)
            return actual

        result = run(n,seed,native=native)
        check(trials==(2*G-1)*n*25*3)
        if mode=="smoke":
            check(run(n,seed)==result)
        return dict(result=result,manifest=PIN,calls=trials,edge_cases=cases,rejections=rejected)
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(measure(Path(sys.argv[1]),sys.argv[2]),allow_nan=False,sort_keys=True))
