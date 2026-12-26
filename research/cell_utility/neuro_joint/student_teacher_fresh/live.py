"""Exactly one independently released seed, after a byte-verified rehearsal and policy lock."""
from hashlib import sha256
import json
import sys

from . import freeze as f


def run(repo,archives):
    frozen = (f.HERE/"lock.json").read_bytes()
    lock,fit = f.build(repo,archives)
    f.check(lock==json.loads(frozen))
    raw = (f.HERE/"seed.txt").read_bytes()
    seed = f.d.parse(raw)
    result = f.r.replay(repo,archives,fit,seed,lock["n"])
    for k in ("tasks","database"):
        f.check(result["inventory"][k]!=lock["development"]["inventory"][k])
    f.check(f.stamp()["files"]==lock["files"])
    return dict(result,lock=sha256(frozen).hexdigest(),seed=sha256(raw).hexdigest())


if __name__=="__main__":
    print(json.dumps(run(*f.paths(sys.argv)),sort_keys=True,indent=2,allow_nan=False))
