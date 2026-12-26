"""Post-commit replay on a third sample of synthetic accounts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from ..profile_edit.train import mark, duration
from . import freeze as f


def run(repo):
    begin = mark()
    frozen = (f.HERE/"lock.json").read_bytes()
    lock = json.loads(frozen)
    for k, v in f.stamp().items():
        f.check(v == lock[k])
    inputs = f.load(repo)
    f.check(f.root(inputs[1:3]) == lock["evidence"])
    raw = (f.HERE/"seed.txt").read_bytes()
    seed = f.slots.prior.parse(raw)
    result = f.st.execute(repo, seed, f.st.q.gen.N, inputs)
    f.check(result["inventory"]["requests"] != lock["development"]["inputs"])
    return dict(result, lock=sha256(frozen).hexdigest(), seed=sha256(raw).hexdigest(), elapsed=duration(begin))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
