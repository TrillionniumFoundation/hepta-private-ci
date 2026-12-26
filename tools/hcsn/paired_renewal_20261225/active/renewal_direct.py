"""Frozen SHD front ends and one-shot class weights, all channels share the same protocol."""

import torch
from torch.nn import functional as F
from shd_reversible import inputs
from vocab_model import timer, digest
from hit_label import lookup
from orbit_write import scale, dense
from renewal_speech import ARMS, axes, batch, report, sources
import sys, json


def run(path):
    torch.set_num_threads(1)
    data = inputs(path)
    (x, y), (u, v), (a, b, s) = data
    common = {}
    with timer(common, "table"):
        co = lookup().double()
    Y = F.one_hot(y, 20).double()
    base = Y.mean(0)
    rows = []
    with torch.no_grad():
        for method in ["pca", "weighted"]:
            with timer(common, method):
                p = axes(x, y, method)
            for arm in ARMS:
                print(method, arm, file=sys.stderr, flush=True)
                seconds = {}
                with timer(seconds, "train_features"):
                    raw = batch(x, p, arm, co)
                with timer(seconds, "head"):
                    z, avg, sd = scale(raw)
                    obj, w, e = dense(z, Y - base)

                def score(t):
                    return ((batch(t, p, arm, co) - avg) / sd) @ w + base

                with timer(seconds, "valid"):
                    z1 = score(u)
                with timer(seconds, "test"):
                    z2 = score(a)
                valid = report(z1, v)
                test = report(z2, b, s)
                rows.append(
                    dict(
                        method=method,
                        arm=arm,
                        p=digest(p),
                        weights=digest(w),
                        features=digest(raw),
                        objective=obj,
                        residual=e,
                        min_scale=float(sd.min()),
                        valid=valid,
                        test=test,
                        seconds=seconds,
                    )
                )
    return dict(
        source=sources("renewal_direct.py", "orbit_write.py", "time_rank.py"),
        version=str(torch.__version__),
        common=common,
        rows=rows,
    )


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), allow_nan=False, separators=(",", ":")))
