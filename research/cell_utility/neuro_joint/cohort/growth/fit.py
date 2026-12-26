"""Fit and freeze the complete bank, receiving endpoints and support-time choices before evaluation."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from .model import (ARMS, DEPTH, HEIGHT, NODES, RANDOM, actions, build, final_heads,
                    reassignment, sequence, support_losses)
from .panels import ACTS, BLOCK, HERE, ORDERS, SPLITS, SUPPORT, batches
from .prepare import sources, unpack
from ..samples import check
from ..support.fit import stamp


def program():
    return {**sources(), **{k: sha256((HERE/k).read_bytes()).hexdigest()
                           for k in ("model.py", "fit.py", "scoring.py", "../support/fit.py")}}


def cost(q, clients, d=321):
    """Ideal payload, no transport framing. Upper triangular Gram and cross-products."""
    profile, moments = 26*8*len(ACTS), 8*(d*(d+1)//2+d*q)
    model = 8*d*q
    root_down = clients*model
    offer = NODES*root_down
    central = profile + 26*moments + offer
    # Dedicated aggregator per node. 26 input links + 14 upward links.
    # Root broadcasts its head downward. Each node passes a head to its children
    # and uploads its own head to root for unicast directory distribution.
    # Sending a node at level k back to the root takes k tree hops.
    descend, collect = (NODES-1)*model, int(DEPTH.sum())*model
    network = profile + (26+NODES-1)*moments + descend + collect + offer
    root = profile + 2*moments + 2*model + (NODES-1)*model + offer
    return dict(outputs=q, clients=clients, profile=profile, per_stat=moments, per_head=model,
                train_upload=26*moments, group_extra=(NODES-1)*moments,
                descend=descend, collect=collect, root_down=root_down,
                bank_down=offer, single_endpoint=NODES*model,
                central=central, global_only=26*moments+root_down,
                distributed=network, distributed_root=root,
                candidates_per_order=NODES*(SUPPORT//BLOCK),
                adaptations_per_order=NODES*(SUPPORT//BLOCK),
                decisions_per_order=SUPPORT//BLOCK)


def routes_for(group, models, si, k):
    orders = batches(si, k)
    paths, scores = zip(*(sequence(group, order, models) for order in orders), strict=True)
    fitted, local = final_heads(group, models)
    return np.array(paths), np.array(scores), fitted, local, orders


def diagnostics(paths, scores):
    traces, blocks = [], []
    for p0, s0 in zip(paths, scores, strict=True):
        for p, s in zip(p0, s0, strict=True):
            traces.append(actions(s, p))
            blocks.append(support_losses(s, p))
    events = {k: np.stack([a[k] for a in traces]) for k in traces[0]}
    a = {k: v.sum(axis=0).tolist() for k, v in events.items()}
    b = {k: np.mean([x[k] for x in blocks], axis=0).tolist() for k in blocks[0]}
    selected = paths[:, :, -1, 0]
    freq = np.stack([reassignment(chosen) for chosen in selected.T])
    unchanged = np.take_along_axis(freq, selected.T[..., None], axis=-1)[..., 0]
    match = np.eye(NODES)[selected].sum(axis=1)
    stability = (match*(match-1)).sum(axis=1)/(ORDERS*(ORDERS-1))
    changed = np.sum(selected != paths[:, :, -1, -2])
    return dict(actions=a, support=b, trials=len(traces),
                permutable=float(1.-unchanged.mean()), same_endpoint=float(stability.mean()),
                final_depth=np.bincount(DEPTH[selected].ravel(), minlength=HEIGHT+1).tolist(),
                changed_static=int(changed), decisions=selected.size*(SUPPORT//BLOCK),
                comparisons=int(sum(sum(1 + int(i > 0) + 2*int(DEPTH[i] < HEIGHT)
                                        for i in row) for row in paths[:, :, :-1, 0].reshape(len(traces), -1))))


def fit(work):
    folder = Path(work)
    base = json.loads((folder/"support.json").read_text())
    check(base["source"] == sources(), "support projection program")
    with np.load(folder/"support.npz", allow_pickle=False) as f:
        data = {k: f[k] for k in f.files}
    check(base["archive"] == stamp(data), "changed support")
    start = perf_counter()
    models, groups, drift = build(unpack(data, "train"))
    ready = perf_counter()
    archive = dict(labels=data["labels"], keys=data["keys"], groups=groups, pure_root=models[0, 0],
                   learned=models[0])
    inspect = {}
    n = 0
    for si, split in enumerate(SPLITS):
        people = unpack(data, split)
        n += len(people)
        paths, scores, heads, local, orders = (np.stack(a) for a in zip(*(
            routes_for(group, models, si, k) for k, group in enumerate(people)), strict=True))
        inspect[split] = diagnostics(paths, scores)
        for key, value in (("paths", paths), ("scores", scores), ("heads", heads),
                           ("local", local), ("orders", orders)):
            check(np.isfinite(value).all(), "non-finite")
            archive[split+"_"+key] = value
    done = perf_counter()
    np.savez(folder/"routes.npz", **archive)
    timing = json.loads((folder/"load.json").read_text())
    timing.update(train_s=ready-start, routing_s=done-ready)
    (folder/"training_time.json").write_text(json.dumps(timing, sort_keys=True))
    return dict(program=program(), prepared=base, archive=stamp(archive), regroup_error=drift,
                arms=ARMS, random_trees=RANDOM, diagnostics=inspect,
                cost={str(q): cost(q, n) for q in (len(ACTS), len(ACTS)+1)})


if __name__ == "__main__":
    print(json.dumps(fit(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
