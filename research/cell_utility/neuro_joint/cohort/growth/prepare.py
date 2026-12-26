"""Project discovery, donor fitting rows and receiving support only, into a local temporary archive."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np

from .panels import HERE, SPLITS, receivers, supply
from ..samples import check
from ..support.fit import stamp


def sources():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in (
        "PLAN.md", "panels.py", "prepare.py", "../hierarchy/panels.py", "../hierarchy/training.json",
        "../samples.py", "../support/panels.py", "../../../transfer_domain/dialogue/events.py",
        "../../../transfer_domain/freeze.py")}


def pack(groups, key):
    rows = [item for group in groups for item in group]
    return {key+"_sizes": np.array([[len(x) for x, y in g] for g in groups]),
            key+"_x": np.vstack([x for x, y in rows]), key+"_y": np.vstack([y for x, y in rows])}


def unpack(data, key):
    out = []
    x, y = data[key+"_x"], data[key+"_y"]
    start = 0
    for sizes in data[key+"_sizes"]:
        group = []
        for n in sizes:
            group.append((x[start:start+n], y[start:start+n]))
            start += n
        out.append(group)
    check(start == len(x) == len(y), "archive alignment")
    return out


def run(repo, work):
    path = Path(work)
    path.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    train, data, origin = supply(repo)
    local, _, meta = receivers(repo, data, False)
    data.update(pack(train, "train"))
    for split in SPLITS:
        data.update(pack(local[split], split))
    np.savez(path/"support.npz", **data)
    d = dict(source=sources(), train=origin, panels=meta, archive=stamp(data))
    (path/"support.json").write_text(json.dumps(d, sort_keys=True))
    (path/"load.json").write_text(json.dumps(dict(load_s=perf_counter()-start)))


if __name__ == "__main__":
    run(*sys.argv[1:])
