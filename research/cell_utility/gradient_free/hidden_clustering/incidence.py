"""Post hoc counts of small initial code cells. Never reconstruct specific real rows."""
import argparse
import json

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_federated import server, study as previous
from . import protocol as a, reference, run_workers as run, study


def count(y, client, membership):
    key = (y.argmax(axis=1)*a.M+membership)*4+client
    size = np.bincount(key)
    return dict(nonempty=int((size > 0).sum()), singleton=int((size == 1).sum()),
                rows_below_eight=int(size[size < a.THRESHOLD].sum()),
                min_positive=int(size[size > 0].min()))


def inspect(repo):
    historical = json.loads((previous.HISTORY/"freeze.json").read_bytes())["identity"]
    x, y, *_ = previous.prepare(repo, historical)
    owners = run.partition(y)
    output = {}
    for name, active in (("joined", run.FOUR), ("reduced", run.THREE)):
        keep = np.isin(owners, active)
        values = {}
        for seed in h.SEEDS:
            member = {"exact": server.assignments(x[keep], y[keep], seed)[0]}
            for mode in ("restricted", "static"):
                member[mode] = reference.assign_public(x[keep], y[keep], seed, owners[keep],
                                                       mode == "restricted")[0]
            values[str(seed)] = {k: count(y[keep], owners[keep], m) for k, m in member.items()}
        output[name] = values
    output["sources"] = {k: c.digest((study.HERE/k).read_bytes()) for k in
                         ("incidence.py", "results.json", "run_workers.py", "reference.py", "protocol.py")}
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(inspect(parser.parse_args().repo)).decode())
