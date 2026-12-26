"""Create the graph and fitted-head lock. No held-out labels are projected here."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import scipy

from prefix import root
from .links import ARMS, coefficients, connect, known_identity, summaries, traffic
from .samples import POOLS, ROUNDS, SOURCES, check, materialize, roster

HERE = Path(__file__).parent


def program():
    names = ("PLAN.md", "samples.py", "links.py", "fit.py", "../../prefix.py",
             "../../transfer_domain/freeze.py", "../../transfer_domain/dialogue/events.py")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in names}


def stamp(arrays):
    return root({k: [v.shape, v.dtype.str, sha256(v.tobytes()).hexdigest()]
                 for k, v in arrays.items()})


def train(split, data):
    shape = ROUNDS, len(POOLS), len(ARMS), SOURCES
    graph = np.full((*shape, 2), -1, dtype=np.int16)
    weights = np.empty((*shape, 321))
    own = summaries(split.local, data)
    steps = {k: [] for k in ARMS}
    index = ARMS.index
    for r in range(ROUNDS):
        peers = summaries(split.donor[r], data)
        sizes = np.array([sum(len(data[i][1]) for i in ids) for ids in split.donor[r]])
        rows = {k: [] for k in ARMS}
        for level, n in enumerate(POOLS):
            links = connect(own.profile, peers.profile[:n], r)
            links["identity"] = known_identity(split.targets, split.providers[:n], r)
            for arm in ARMS:
                pair = links.get(arm)
                if pair is not None:
                    check((pair[:, 0] != pair[:, 1]).all() and pair.min() >= 0 and pair.max() < n, "graph")
                    graph[r, level, index(arm)] = pair
                    if arm == "copies":
                        pair = pair % SOURCES
                rows[arm].append(float(sizes[pair].sum(axis=1).mean()) if pair is not None
                                 else int(sizes[:n].sum()) if arm == "all" else 0)
                target = weights[r, level, index(arm)]
                if arm == "local" and (level or r):
                    target[:] = weights[0, 0, index(arm)]
                elif level and arm == "fixed":
                    target[:] = weights[r, 0, index(arm)]
                elif arm == "dedup" or (level == 0 and arm == "copies"):
                    target[:] = weights[r, 0, index("joint")]
                else:
                    target[:] = coefficients(own, peers, n, pair, arm == "all")
        for k, row in rows.items():
            steps[k].append(row)
    check(np.isfinite(weights).all(), "nonfinite")
    check(np.array_equal(weights[:, 1, index("copies")], weights[:, 2, index("copies")]), "duplicates")
    check(np.all(graph[:, :, index("dedup")] == graph[:, :1, index("joint")]), "merge")
    check(np.all(weights[:, :, index("dedup")] == weights[:, :1, index("joint")]), "merge weights")
    return dict(graph=graph, weights=weights), {k: np.mean(v, axis=0).tolist() for k, v in steps.items()}


def fit(repo, folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    split = roster(repo)
    data = materialize(repo, split)
    loaded = perf_counter()
    arrays, steps = train(split, data)
    done = perf_counter()
    np.savez(folder/"heads.npz", **arrays)
    clock = dict(load_s=loaded-start, fit_s=done-loaded)
    (folder/"fit_time.json").write_text(json.dumps(clock, indent=1, sort_keys=True))
    return dict(program=program(), split=split.meta, arms=list(ARMS), rounds=ROUNDS, pools=list(POOLS),
                training_dialogues=len(data), training_rows=sum(len(y) for _, y in data.values()),
                receiver_steps=sum(len(data[i][1]) for i in split.local.ravel()),
                mean_donor_steps=steps, weights=stamp(arrays), numpy=np.__version__, scipy=scipy.__version__,
                traffic={str(k): {a: traffic(k, a) for a in ARMS} for k in POOLS})


if __name__ == "__main__":
    print(json.dumps(fit(*sys.argv[1:]), indent=1, sort_keys=True, allow_nan=False))
