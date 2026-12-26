"""Five whole-dialogue folds for residual targets. Frozen train services supply the providers."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import solve

from prefix import root
from ..samples import check
from ..support.fit import stamp
from .records import K, SEED, TASKS, adjust, levels, load, profile, targets

HERE = Path(__file__).resolve().parent


def program():
    files = ("PLAN.md", "fit.py", "records.py", "scoring.py", "../samples.py", "../hierarchy/panels.py",
             "../../../transfer_domain/dialogue/events.py")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def fit(x, y, w, penalty, prior=0.):
    z = x*w[:, None]
    return solve(z.T @ x+penalty*np.eye(x.shape[1]), z.T @ y+penalty*prior,
                 assume_a="pos", check_finite=False)


def cross(x, y, w, fold):
    out = np.empty_like(y)
    for k in range(5):
        used = fold != k
        h = fit(x[used], y[used], w[used], .5)
        out[~used] = np.clip(x[~used] @ h, 0., 1.)
    return out


def residual(x, y, w, groups):
    common = fit(x, y, w, 8.)
    parents = []
    for j in range(K):
        use = groups == j
        parents.append(fit(x[use], y[use], w[use], 8., common))
    return np.stack([*parents, common])


def learn(batch):
    probability = levels(batch)
    y, _ = targets(batch, probability, "train")
    f = np.array([int(root([SEED, str(k)])[:12], 16) % 5 for k in batch.keys])
    x, w = batch.x, batch.w
    global_head = fit(x, y, w, .5)
    base = cross(x, y, w, f[batch.group])
    p = adjust(base, y, batch.reset)
    small = np.stack([residual(np.column_stack([np.ones(len(p)), 2*p[:, j]-1]), y[:, j]-p[:, j],
                               w, batch.service) for j in range(len(TASKS))])
    full = residual(x, y-p, w, batch.service)
    router = fit(profile(x, batch.reset), np.eye(K)[batch.service], w, 8.)
    state = dict(global_head=global_head, small=small, full=full, router=router, levels=probability,
                 names=batch.names, keys=batch.keys)
    check(all(np.isfinite(a).all() for a in (small, full, global_head, router)), "finite training")
    return state, dict(folds=np.bincount(f).tolist(), assignment=root(f.tolist()))


def run(repo, work):
    path = Path(work)
    path.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    batch = load(repo, "train", set())
    ready = perf_counter()
    state, folds = learn(batch)
    done = perf_counter()
    np.savez(path/"model.npz", **state)
    (path/"prepare.json").write_text(json.dumps(dict(load_s=ready-start, train_s=done-ready)))
    return dict(program=program(), metadata=batch.info, folds=folds, archive=stamp(state), tasks=TASKS)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
