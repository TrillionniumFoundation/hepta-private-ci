"""One post-freeze seed. The score remains an aggregate of simulated interactions."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from threadpoolctl import threadpool_limits

from ..profile_edit.train import mark, duration
from . import freeze, generator as data, study


def parse(raw):
    data.check(re.fullmatch(rb"[0-9a-f]{64}\n", raw) is not None)
    seed = raw[:-1].decode("ascii")
    data.check(seed != data.DEV)
    return seed


def run(repo):
    start = mark()
    frozen = (freeze.HERE/"lock.json").read_bytes()
    lock = json.loads(frozen)
    for k, v in freeze.assumptions().items():
        data.check(lock[k] == v)
    inputs = freeze.load(repo)
    data.check(study.risk_bounds(inputs[1], inputs[0]) == lock["exposure"])
    setup = duration(start)
    raw = (freeze.HERE/"seed.txt").read_bytes()
    seed = parse(raw)
    report = study.evaluate(repo, seed, data.N, *inputs)
    data.check(report["data"]["cases"] != lock["development"]["data"])
    data.check(report["exposure"] == lock["exposure"])
    return dict(report, setup=setup, elapsed=duration(start), lock=sha256(frozen).hexdigest(),
                seed=sha256(raw).hexdigest())


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
