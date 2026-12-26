"""Score marginal actions separately from probabilities implied by their first-order conditions."""
from pathlib import Path
import json
import math
import os
import numpy as np
from bounded_risk import curve, PRIMARY
from ewt_data import TIMES, panel
from resource_opt import require

LEVEL = math.log(27.)


def corpus():
    x, meta = panel(Path(os.environ["EWT_ROOT"]))
    require(meta == json.loads(Path("ewt-data.json").read_bytes()), "original panel")
    return x


def undo(action):
    require(np.isfinite(action).all() and action.min() >= 0 and
            np.max(abs(action.sum(-1)-1)) < 1.e-10, "risk simplex")
    y = 1.+np.log(np.maximum(action, np.finfo(float).tiny))/LEVEL
    g = curve(y, .5, PRIMARY)[1]
    implied = action/g
    return implied/implied.sum(-1, keepdims=True)


def rows(p, target):
    require(p.shape == (len(target), 4, 8, 27) and target.shape == (len(p), 8)
            and np.isfinite(p).all() and p.min() > 0 and abs(p.sum(-1)-1.).max() < 1.e-10, "prediction")
    q = np.take_along_axis(p, target[:, None, :, None], -1)[..., 0]
    z = p.argmax(-1) == target[:, None, :]
    return dict(log=-np.log(q).mean(-1), brier=(.5+.5*(p*p).sum(-1)-q).mean(-1),
                accuracy=z.mean(-1), exact=z.all(-1).astype(float),
                risk=curve(1.+np.log(q)/LEVEL, .5, PRIMARY)[0].mean(-1))


def summary(raw, novel):
    out = {}
    for name, sel in (("all", np.ones(len(novel), bool)), ("novel", novel)):
        out[name] = dict(n=int(sel.sum()), means={k: float(v[sel].mean()) for k, v in raw.items()},
                         dates={k: v[sel].mean(0).tolist() for k, v in raw.items()})
    return out


def letters(p, data, key):
    return summary(rows(p, data[key][:, 8:]), data[key+"_novel"])
