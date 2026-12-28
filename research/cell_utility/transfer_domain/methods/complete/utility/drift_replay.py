"""Private re-evaluation of the three original policies on one common local extraction."""
from unittest.mock import patch
import json
import numpy as np

from .. import screen,expand,repair
from .aggregate import require,HERE,digest
from . import group_run as old

PLAN = "a1f9be2b3c3b978acd981548a975194ff151b99a"
PINS = {
    "DRIFT_PLAN.md":"daab660d789e3d6629b95565d667632eb975f3d489937b89585e622033e9181c",
    "group_run.py":"84d636b15c2887382577764ee593e774f64c5fc5e0f1571ff5df938b34707c57",
    "group_bounds.py":"84521e9d565b17e76cd26870a60b6200d1d936bb1474dccd518929d39b45b70f",
    "../EXPAND_PLAN.md":"1b56bdfbefe1f6e1c477e574b23ec151952f21a00c135cb9a73f0f650ae48672",
    "../expand.py":"d271d7a53ce6f1c131ce5a337d9fc77066f8da7438dec5b93d9324a66d7c9df4",
    "../expand.json":"2b2832253227b1787cfd425dd370b206a43205b650095f42602ee0d4e20dd689",
    "../REPAIR_PLAN.md":"430c5d4541cb262a3a8febbbf7fa8711a2afb33cd6c6ea5a542343be44aa91b2",
    "../repair.py":"00fccceda78fa7f54f1d7b91cbb28a5b839dc844dcb682dd26a548dd287b298b",
}


def locks():
    require(all(digest(HERE/k)==v for k,v in PINS.items()),"changed private replay")
    return {**old.locks(),**PINS,"drift_replay.py":digest(HERE/"drift_replay.py")}


def capture(take,y,g,n,fold,steps,answer):
    h = fold=="assess"
    require(np.bincount(steps,weights=take).max()<=1 and not (take&~h[g]).any(),
            "proposal collision or changed split")
    grouped = old.capture(take,y,g,n,h)
    old.check_count(grouped,answer["assessment"])
    return grouped


def replay_screen(data):
    x,y,g,n,fold,steps,base = data
    train = (fold=="train")[g[base]]
    values = x[base,:55]
    labels = y[base]
    methods = {"simple":(values[:,:3].mean(axis=1),3),
               "linear":screen.scores(values,labels,train,False),
               "products":screen.scores(values,labels,train,True)}
    ref = json.loads((HERE.parent/"screen.json").read_bytes())["policies"]
    result = {}
    for name,(s,width) in methods.items():
        scores = np.zeros(len(y))
        scores[base] = s
        take,report = expand.report(scores,base,y,g,n,fold)
        require(dict(width=width,**report)==ref[name],"screen mismatch")
        result[name] = capture(take,y,g,n,fold,steps,report)
    return result


def measure(repo,repair_lock):
    sources = locks()
    require(digest(HERE.parent/"repair.json")==repair_lock,"wrong repair result")
    data = expand.collect(repo,expand.prepare(repo))
    x,y,g,n,fold,steps,base = data
    require((fold=="assess").sum()==977 and len(np.unique(steps[base]))==int(base.sum()),
            "changed extraction")
    baseline = replay_screen(data)
    original = expand.report
    captured = []
    def report(*args):
        take,out = original(*args)
        captured.append(capture(take,y,g,n,fold,steps,out))
        return take,out
    with patch.object(expand,"report",report):
        expanded = expand.compare(*data)
    require(expanded==json.loads((HERE.parent/"expand.json").read_bytes()) and
            captured[0]==baseline["products"],"expansion or original baseline mismatch")
    expansion = dict(zip(expanded["policies"],captured[1:],strict=True))
    captured = []
    prior = repair.assess
    def overlay(take,labels,groups,actual,eligible):
        answer = prior(take,labels,groups,actual,eligible)
        rows = old.capture(take,labels,groups,actual,eligible)
        old.check_count(rows,answer)
        captured.append(rows)
        return answer
    with patch.object(repair,"report",report),patch.object(repair,"assess",overlay):
        corrected = repair.study(*data)
    del corrected["cpu_ns"]
    require(corrected==json.loads((HERE.parent/"repair.json").read_bytes()) and
            captured[0]==baseline["products"],"correction or original baseline mismatch")
    corrections = dict(zip(corrected["policies"],captured[1:],strict=True))
    records = {"screen":baseline,"expand":expansion,"repair":corrections}
    registered = tuple(int(a) for a,q in zip(n,fold) if q=="assess")
    for stage in records.values():
        for rows in stage.values():
            require(tuple(r[3] for r in rows)==registered,"different assessment groups")
    require(locks()==sources and digest(HERE.parent/"repair.json")==repair_lock,"scope changed")
    return records
