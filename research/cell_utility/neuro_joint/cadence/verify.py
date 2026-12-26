"""Post-run numerical check for reusing common stage predictions across batch boundaries."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..amplitude import optimizer as opt, signals as s
from . import stream as a

HERE = Path(__file__).parent


def predict(data, method, params):
    if method in a.WIDTHS:
        z = opt.augment(data.previous) if method == "lag" else data.wide(method == "expand")
        return z @ params
    h = data.transform(params[:320].reshape(64,5))[0]
    return h @ params[320:-1]+params[-1]


def verify(archive, targets, binaries):
    main = json.loads((HERE/"results.json").read_bytes())
    x, y, ends, edges, ids, _ = a.fixtures(archive,binaries/"adaptive")
    models = {}
    with a.backend() as (dll, _):
        for k in a.CADENCES:
            models[k] = {tag:a.process(dll,x,y,ends,tag,k)[0] for tag in a.METHODS}
    del x
    out = {}
    for teacher in ("o4","gpt"):
        seq, labels, keys = s.target(targets, teacher)
        s.check(not set(keys) & ids)
        v, _ = a.represent(binaries/"adaptive", seq, edges)
        data = opt.Inputs(*(v[:,j] for j in range(4)))
        worst, flips, n, smallest = 0., 0, 0, 1.e9
        for tag in a.METHODS:
            for i in range(9):
                ref = predict(data, tag, models[1][tag][i])
                ok = ref*(2*labels-1)>0.
                s.check(abs(float(ok.mean())-main["panels"][teacher]["rates"][tag][i][0]) < 1e-12)
                smallest = min(smallest,float(np.min(np.abs(ref))))
                for period in (2,4,8):
                    if i%period:
                        continue
                    score = predict(data, tag, models[period][tag][i])
                    worst = max(worst, float(np.max(np.abs(score-ref))))
                    flips += int(np.sum(np.sign(score) != np.sign(ref)))
                    n += len(ref)
        out[teacher] = dict(comparisons=n, max_difference=worst, minimum_margin=smallest,
                            flips=flips, rates_verified=9*len(a.METHODS))
        s.check(worst < smallest and flips == 0)
    return dict(panels=out, sources={k:sha256((HERE/k).read_bytes()).hexdigest()
                                     for k in ("results.json","verify.py","stream.py","extend.cpp")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False))
