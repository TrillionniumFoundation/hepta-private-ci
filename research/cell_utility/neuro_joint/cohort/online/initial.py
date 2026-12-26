"""Reconstruct only local support statistics and audit donor domain membership."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..hierarchy.fit import combine
from ..links import summaries
from ..samples import check, source_prefix
from ..support.fit import HERE as PREVIOUS, program as old_program, stamp
from ..support.panels import SEED, documents, membership, screen, target, train_index

HERE = Path(__file__).resolve().parent


def program():
    return {k: sha256((HERE/k).read_bytes()).hexdigest()
            for k in ("PLAN.md", "initial.py", "paths.py", "scoring.py", "../support/scoring.py",
                      "../support/training.json", "../support/results.json", "../support/exposure.json")}


def archive(work):
    old = json.loads((PREVIOUS/"training.json").read_text())
    check(old_program() == old["program"], "previous code")
    with np.load(Path(work)/"heads.npz", allow_pickle=False) as f:
        arrays = {k: f[k] for k in f.files}
    check(stamp(arrays) == old["archive"], "support heads")
    return old, arrays


def kind(name):
    return name.rsplit("_", 1)[0]


def metadata(repo, panels, levels, domains):
    names = np.random.default_rng([SEED, 89]).permutation(sorted(set.union(*levels.values())))
    rows = []
    for key, panel in panels.items():
        order = np.random.default_rng([SEED, len(levels[key])]).permutation(sorted(levels[key]))
        records = []
        for _, _, batch in documents(repo, key):
            for row in batch:
                found = {kind(s) for s in set.union(*membership(row))}
                records.append((source_prefix(row)[0], bool(domains & found)))
        for name, support, held in zip(order, panel.local, panel.held, strict=True):
            check(all(records[i][0] == name for i in np.r_[support, held]), "service order")
            rows.append(dict(panel=key, service=names.tolist().index(name), related=kind(name) in domains,
                             held=len(held), support_domain=sum(records[i][1] for i in support),
                             held_domain=sum(records[i][1] for i in held)))
    check(len(rows) == 15 and len(names) == 13, "services")
    view = json.loads((PREVIOUS/"exposure.json").read_text())
    check(sum(kind(k) in domains for k in names) == view["domain_targets"], "domains")
    return rows


def initialize(repo, support, work):
    folder = Path(work)
    folder.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    old, models = archive(support)
    prior, keys, labels, masks = train_index(repo)
    panels, levels, seen = {}, {}, set(keys.values())
    for key in ("test", "dev"):
        panels[key], meta, levels[key] = target(repo, key, seen, set(labels.values()), False)
        check(meta == old["inputs"]["targets"][key], "panel")
    pool, summary = screen(labels, masks, set.union(*levels.values()),
                           set(prior.local.ravel()) | set(prior.held.ravel()))
    check(all(old["inputs"]["exposure"][k] == v for k, v in summary.items()), "supplier scope")
    domains = {kind(s) for group in pool.values() for i in group for s in set.union(*masks[i])}
    rows = metadata(repo, panels, levels, domains)
    local = combine([summaries(p.local, p.data) for p in panels.values()])
    check(models["weights"].shape[2] == len(local.gram), "receiver count")
    values = dict(gram=local.gram, rhs=local.rhs)
    np.savez(folder/"state.npz", **values)
    (folder/"setup_time.json").write_text(json.dumps(dict(prepare_s=perf_counter()-start)))
    return dict(program=program(), support_archive=old["archive"], initial=stamp(values),
                roster=rows, candidate_pool=summary)


if __name__ == "__main__":
    print(json.dumps(initialize(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
