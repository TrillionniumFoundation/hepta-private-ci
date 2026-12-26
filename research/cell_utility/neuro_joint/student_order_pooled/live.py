"""One post-lock draw, with no changes between the receipt and this replay."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from . import freeze as f


def run(repo):
    start = f.r.a.mark()
    raw = (f.HERE/"lock.json").read_bytes()
    lock,fit = f.build(repo,json.loads(raw))
    inputs = (f.HERE/"seed.txt").read_bytes()
    seed = f.r.a.base.slots.prior.parse(inputs)
    report = f.r.simulate(repo,seed,lock["n"],fit,lock["proof"])
    f.check(report["inventory"]["requests"]!=lock["development"]["requests"])
    f.check(f.assumptions()["files"]==lock["files"])
    return dict(report,elapsed=f.r.a.duration(start),
                lock=sha256(raw).hexdigest(),seed=sha256(inputs).hexdigest())


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
