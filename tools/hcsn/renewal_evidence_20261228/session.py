"""A local, read-only advisory Cell consuming the frozen HCSN weights and patches."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .program import encode
from .runtime import Reader, linear


def load_policy(reader, path, expected):
    from io import BytesIO
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("policy bytes changed")
    with np.load(BytesIO(data), allow_pickle=False) as saved:
        if set(saved.files) != {"ACT","CTRL","prices","parent"} or str(saved["parent"]) != reader.identity:
            raise ValueError("policy schema or parent")
        prices = saved["prices"]
        if prices.shape != (4,) or not ((prices >= 0) & (prices <= 2)).all():
            raise ValueError("invalid price schedule")
        result = {}
        for k in ("ACT","CTRL"):
            w = saved[k]
            original, bias = reader.pair("heads."+k)
            if w.shape != original.shape or w.dtype != original.dtype or not np.isfinite(w).all():
                raise ValueError("invalid replacement")
            result[k] = w.copy(), bias
    return result


class Cell:
    """Single writer, one event stream. No owner grants, distributed fencing or side effects."""
    def __init__(self, model, expected, source):
        if model.identity != expected or type(source) is not str or not source:
            raise ValueError("model or stream identity")
        self.model, self.source = model, source
        self.policy, self.heads = "base", {}
        self.state, self.generation, self.cursor = None, 0, 0

    def adopt(self, generation, path=None, digest=None):
        if type(generation) is not int or generation != self.generation:
            raise ValueError("stale policy")
        if path is None and digest is None:
            checked, version = {}, "base"
        else:
            checked, version = load_policy(self.model,path,digest), digest
        if version == self.policy:
            raise ValueError("no change")
        self.heads, self.policy = checked, version
        self.generation += 1

    def run(self, events, source, start, generation):
        if (source != self.source or type(start) is not int or start != self.cursor or
                type(generation) is not int or generation != self.generation):
            raise ValueError("wrong source, generation or cursor")
        data = np.asarray(events)
        if data.ndim != 2 or data.shape[1] != 16 or data.shape[0] == 0 or data.dtype.kind not in "fiu":
            raise ValueError("expect nonempty [time,16] numeric observations")
        outcome, mask, price, legal = np.split(data,4,axis=-1)
        if not (np.isin(legal,[0,1]).all() and np.isin(outcome,[-1,0,1]).all()
                and np.array_equal(mask,abs(outcome)) and ((price>=0)&(price<=1)).all()):
            raise ValueError("invalid event")
        x = encode(outcome[None],mask[None],price[None],legal[None])
        h, y, state = self.model.forward(x,self.state)
        for name, params in self.heads.items():
            y[name] = linear(h,*params)
        if not all(np.isfinite(v).all() for v in y.values()):
            raise ArithmeticError("invalid score")
        score = np.where((legal==1) & (y["VERIFY"][0]>0),y["ACT"][0],-np.inf)
        candidates = np.column_stack([np.zeros(len(data)),score])
        result = dict(model=self.model.identity, source=self.source, policy=self.policy,
                      generation=self.generation, start=start, next=start+len(data),
                      proposal=np.argmax(candidates,axis=1).tolist(),
                      signals={k:v[0].tolist() for k,v in y.items()})
        self.state = state
        self.cursor = result["next"]
        return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("request", type=Path)
    p.add_argument("--patch", type=Path)
    p.add_argument("--patch-digest")
    a = p.parse_args()
    job = json.loads(a.request.read_text())
    with Reader(a.model) as m:
        cell = Cell(m,job["manifest_sha256"],job["source"])
        if a.patch is not None or a.patch_digest is not None:
            cell.adopt(0,a.patch,a.patch_digest)
        print(json.dumps(cell.run(job["events"],job["source"],0,cell.generation),allow_nan=False))
