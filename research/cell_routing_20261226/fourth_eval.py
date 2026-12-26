"""Compare the receiver to full retraining after removal. The encoder stays fixed."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import RIDGE, batch, development, score
from construct import WIDTH, extend, fit_output
from construct_fit import digest
from optimizers import infer
from prefix import DOMAINS, HERE, TEACHERS, load, require

PINS = ("c452202d5bc9eb96e52da591097e521ffbed6e7bc09292c60440d8aa603aca00",
        "d6dd7afa5812099568f7731f7e0ced3af8bddcdfde975a29def3109ed8743930")


def verify():
    def read(i, pin):
        raw = (HERE/f"fourth_fit{i}.json").read_bytes()
        require(sha256(raw).hexdigest()==pin, "receiver")
        data = json.loads(raw)
        for d in DOMAINS:
            data[d].pop("ns")
        return data
    first,second = [read(i,p) for i,p in enumerate(PINS,1)]
    require(first==second,"repeat")
    for k,h in first["code"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==h,"training")
    return first


def objective(x,y,p):
    w,u,v = p
    err = x@w+np.maximum(x@u,0)@v-y
    return float(np.sum(err**2)+RIDGE*(np.sum(w**2)+np.sum(v**2)))/2


def compare(data, test, stored, row, t):
    x = data.x[data.teacher!=t].astype(float)
    y = np.eye(data.actions)[data.y[data.teacher!=t]]
    require(len(y)==row["rows"], "sample count")
    full = [stored[f"all_{j}"] for j in range(3)]
    fixed = [stored[f"{t}_fixed_{j}"] for j in range(3)]
    rebuilt = [stored[f"{t}_rebuild_{j}"] for j in range(3)]
    require(digest(fixed)==row["fixed"] and digest(rebuilt)==row["rebuild"], "snapshot")
    _,expected = list(extend(x,y,WIDTH))[-1]
    require(digest(rebuilt)==digest(expected), "reconstruction")
    cold = fit_output(x,y,full[1])
    require(digest(fixed)==digest(cold), "fixed features")
    before,hold,after = [infer(test.x,m) for m in (full,fixed,rebuilt)]
    columns = lambda u:set(v.tobytes() for v in u[1].T)
    require(len(columns(full)&columns(rebuilt))==row["retained"],"support")
    return dict(exact=True, same=digest(fixed)==digest(rebuilt),
                objective_fixed=objective(x,y,fixed), objective_rebuild=objective(x,y,rebuilt),
                compared=len(after), different=int(np.sum(hold!=after)),
                vote_changes=int(np.sum(before!=after)),
                by_source={k:[int(np.sum(test.teacher==i)),
                              int(np.sum((hold!=after)&(test.teacher==i)))]
                           for i,k in enumerate(TEACHERS)},
                fixed=score(test,hold), rebuild=score(test,after))


def main(tau,folder):
    record = verify()
    report = dict(pins=PINS,code=sha256(Path(__file__).read_bytes()).hexdigest())
    for d in DOMAINS:
        cols,data,_ = development(tau,d)
        test = batch(load(tau,d,("score",)),cols)
        with np.load(folder/(d+".npz"),allow_pickle=False) as f:
            stored = {k:f[k] for k in f.files}
        report[d] = [compare(data,test,stored,record[d]["ablation"][str(t)],t)
                     for t in range(3)]
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
