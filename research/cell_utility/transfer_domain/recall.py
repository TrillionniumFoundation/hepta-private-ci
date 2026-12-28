"""Bounded episodic storage. Gate is a function of completed tasks only."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np

from moments import quantize, solve
from prefix import root
from .freeze import HERE
from .plastic import performance, tasks, weights
from .score import decide, readout


def statistic(x,y,strength):
    w = (1-strength)+strength*weights(y)
    return (x.T*w) @ np.c_[x,np.eye(2)[y]]


class Banks:
    def __init__(self,kind):
        if kind not in ("fifo16","fifo32","majority","parity"):
            raise ValueError("bank policy")
        self.kind = kind
        self.banks = [deque(maxlen=32 if kind=="fifo32" else 16)
                      for _ in range(1 if kind.startswith("fifo") else 2)]
        self.last = 0
        self.n = 0

    def commit(self,observed,stats):
        self.last = (int(observed.mean()>.5) if self.kind=="majority" else
                     self.n%2 if self.kind=="parity" else 0)
        self.banks[self.last].append(stats)
        self.n += 1

    def head(self):
        if not self.n:
            return None
        data = sum(self.banks[self.last])
        return quantize(solve(data[:,:65],data[:,65:]))

    def size(self):
        return sum(s.nbytes for q in self.banks for s in q)


def compare(parts,kind,strength,check):
    banks = Banks(kind)
    segments,used,seq = [],set(),[]
    for part in parts:
        scores = []
        for x,y in part:
            h = banks.head()
            if h is None:
                p = np.zeros(len(x),int)
            else:
                key = root(h)
                used.add(key)
                seq.append(key)
                check.setdefault(key,(h,[]))[1].append(x)
                p = decide(x @ np.asarray(h).T)
            scores.append((y,p))
            banks.commit(y,statistic(x,y,strength))
        segments.append(scores)
    return dict(overall=performance(sum(segments,[])),last=performance(segments[-1]),
                first8=performance(segments[-1][:8]),unique=len(used),order=root(seq),bytes=banks.size())


def run(folder,model,binary):
    frozen = json.loads(Path(model).read_bytes())
    if root(frozen)!=json.loads((HERE/"adapt_freeze.json").read_bytes())["payload"]:
        raise ValueError("exclusion drift")
    result = {}
    for agent in ("o4","gpt"):
        parts = tasks(folder,agent,set(frozen["keys"][:16]))
        op = parts["op"]
        ordered = list(parts.values())
        flat = sum(ordered,[])
        shuffled = [flat[i] for i in np.random.default_rng(24122605).permutation(len(flat))]
        alt = [op[:49],parts["no-user"],op[49:]]
        check = {}
        def verify(pair):
            h,batches = pair
            z = np.unique(np.concatenate(batches),axis=0)
            readout(binary,[h],z)
            return len(z)
        report = {}
        for name,s in (("regular",ordered),("return",alt),("shuffle",[shuffled])):
            report[name] = {f"{kind}_{alpha}":compare(s,kind,alpha,check)
                            for kind in ("fifo16","fifo32","majority","parity")
                            for alpha in (0,.5,1)}
        with ThreadPoolExecutor(max_workers=4) as pool:
            report["native"] = dict(unique=len(check),pairs=sum(pool.map(verify,check.values())))
        result[agent] = report
    return result


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
