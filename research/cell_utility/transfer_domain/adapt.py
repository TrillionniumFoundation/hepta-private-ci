"""Locally centered edits after the source-only comparison. No workflow reads."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from moments import quantize, solve
from prefix import Q, root, task_root
from .freeze import HERE, TEACHERS, empty_audit, matrix, project
from .score import read_target

LEVELS = (4, 16, 64, 76)
WORKFLOW = dict(o4="502833b9fac89307a5d2d151bf4377b0cb215082",
                gpt="8d04499576a660637f15dfbaf90e90106da6c014")


def group(folder):
    data = {}
    for name in TEACHERS:
        episodes, _ = read_target(folder, name)
        ids = [task_root("telecom", e["task_id"]) for e in episodes]
        if data and set(ids) != data.keys():
            raise ValueError("missing source task")
        for k, ep in zip(ids, episodes, strict=True):
            rows = data.setdefault(k, [])
            if ep["reward_info"]["reward"] == 1:
                rows.extend(project(ep, empty_audit()))
    return data


def blocks(rows):
    if not rows:
        return np.zeros((2,65,67), dtype=np.int64)
    x,y = matrix(rows)
    return np.array([x[x[:,0] == r].T @ np.c_[x,y][x[:,0] == r] for r in (0,1)])


def centered(block, prior):
    p = np.asarray(prior, dtype=np.int64)
    if p.shape != (2,65):
        raise ValueError("prior shape")
    return quantize(solve(block[:,:65], block[:,65:] + 4*p.T/Q))


def update(total, source):
    pooled = total.sum(axis=0)
    w = np.array(source["pooled"][0])
    # Exact constrained solution in the two intercept coordinates, rounded once.
    bias = w.copy()
    bias[:,-1] += np.rint((Q*pooled[-1,65:] - pooled[-1,:65] @ w.T)
                          / (pooled[-1,64]+4)).astype(np.int64)
    zero = np.zeros((2,65), dtype=np.int64)
    return dict(source=[w.tolist()], intercept=[bias.tolist()],
                local=[centered(pooled,zero)], centered=[centered(pooled,w)],
                local_split=[centered(b,zero) for b in total],
                centered_split=[centered(b,v) for b,v in zip(total,source["routed"],strict=True)])


def prepare(folder, model):
    source = json.loads(Path(model).read_bytes())
    if root(source) != json.loads((HERE / "freeze.json").read_bytes())["model"]:
        raise ValueError("prior changed")
    data = group(folder)
    keys = sorted(data)
    if len(keys) != 114:
        raise ValueError("source task count")
    pieces = [blocks(data[k]) for k in keys[:max(LEVELS)]]
    total = np.zeros_like(pieces[0])
    models, audit, rows = {}, {}, []
    for count, piece in enumerate(pieces, 1):
        total += piece
        rows.extend(data[keys[count-1]])
        if count not in LEVELS:
            continue
        w = update(total, source)
        if not np.array_equal(total, blocks(rows)):
            raise ValueError("group update mismatch")
        x,y = matrix(rows)
        direct = np.linalg.lstsq(np.vstack([x, 2*np.eye(65)]),
            np.vstack([y, 2*np.array(source["pooled"][0]).T/Q]),rcond=None)[0]
        if quantize(direct) != w["centered"][0]:
            raise ValueError("direct least squares disagrees")
        # Withdrawing the first four groups has to affect the center-dependent edit too.
        without = total - sum(pieces[:4])
        reduced = blocks(sum((data[k] for k in keys[4:count]), []))
        if not np.array_equal(without, reduced) or update(without,source) != update(reduced,source):
            raise ValueError("withdrawal drift")
        if count == 4 and update(without,source)["centered"] != source["pooled"]:
            raise ValueError("prior recovery")
        models[str(count)] = w
        audit[str(count)] = dict(task_set=root(keys[:count]), rows=len(rows),
            no_success=sum(not data[k] for k in keys[:count]), blocks=root(total.tolist()),
            roles=total[:,-1,65:].tolist(), model=root(w), after_removing_four=root(update(without,source)))
    payload = dict(models=models, keys=keys)
    return payload, dict(registered=WORKFLOW, prior=root(source), payload=root(payload),
                         checkpoints=audit, code={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in [HERE / s for s in ("adapt.py","ADAPT_PLAN.md",
                                                        "freeze.py","score.py","workflow.py")]})


if __name__ == "__main__":
    fitted, report = prepare(sys.argv[1],sys.argv[2])
    Path(sys.argv[3]).write_text(json.dumps(fitted))
    print(json.dumps(report,sort_keys=True,indent=2))
