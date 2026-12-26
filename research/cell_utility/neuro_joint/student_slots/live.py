"""Post-freeze blind protocol. A new seed is required in a separate commit."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from ..profile_edit.train import mark, duration
from . import freeze, study as st


def run(repo):
    start = mark()
    frozen = (freeze.HERE/"lock.json").read_bytes()
    lock = json.loads(frozen)
    for k, v in freeze.assumptions().items():
        st.check(lock[k] == v)
    previous, learned, base, summary, inputs = freeze.prepare(repo)
    st.check(json.loads(json.dumps(summary)) == lock["fit"])
    raw = (freeze.HERE/"seed.txt").read_bytes()
    seed = freeze.prior.parse(raw)
    st.check(seed[:24] != previous[:24] and seed[:24] != st.gen.DEV[:24])
    report = st.execute(repo, seed, st.gen.N, previous, learned, base, inputs)
    st.check(report["inventory"]["cases"] != lock["development"]["data"])
    st.check(report["proof"] == lock["proof"])
    return dict(report, elapsed=duration(start), lock=sha256(frozen).hexdigest(),
                seed=sha256(raw).hexdigest())


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
