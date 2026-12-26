"""Pool the same labels once, then train half-size experts on each source partition."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..fit import SEEDS,stamp
from ..model import check
from ..native_edit.native import Native
from ..native_edit.update import mixed_moment
from ..reduction.edit.compact.update import estimate
from ..reduction.range.codecs import contract
from ..teacher_transfer.fit import params
from ..teacher_transfer.streams import TEACHERS,donors,inventory,matched
from .lock import HERE,bind
from .mix import NAMES


def heads(core,x,y,p,hi,prior):
    contract(x)
    check(len(x)%2==0,"parity")
    start = perf_counter_ns()
    z,q = core.features(x,p,hi)
    split = perf_counter_ns()
    r = y-q
    pooled = estimate(mixed_moment(z,r))
    middle = perf_counter_ns()
    left = estimate(mixed_moment(z[::2],r[::2]))
    right = estimate(mixed_moment(z[1::2],r[1::2]))
    end = perf_counter_ns()
    check(np.array_equal(pooled,prior),"pooled coefficients")
    return np.column_stack((left,right,pooled)),dict(features=split-start,
                                                      pooled=middle-split,extra=end-middle)


def fit(archive,relay,reduction,compact,teacher,folder):
    source,saved,constants,prior,data = bind(relay,reduction,compact,teacher)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    start = perf_counter_ns()
    core = Native()
    clock,states,panels = {},{},{}
    for domain in DOMAINS:
        rows,roster,audit = inventory(archive,domain,True)
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"projection")
        for target in TEACHERS:
            panel = domain+"_"+target
            a,b = donors(target)
            train,meta = matched(rows[a],rows[b])
            check(meta==prior["panels"][panel]["training"],"budget")
            x,y = train["pair"]
            for parity,name in enumerate(("first","second")):
                for d,u in enumerate((x,y)):
                    check(np.array_equal(train[name][d][parity::2],u[parity::2]),"partition")
            panels[panel] = dict(rows=len(y),projection_bytes=35*len(y),heads=len(NAMES),
                                 half_rows=len(y)//2,bytes=len(NAMES)*241*8)
            for seed in SEEDS:
                k = f"{panel}_{seed}"
                p,hi = params(saved,constants,seed)
                states[k],clock[k] = heads(core,x,y,p,hi,data[k+"_pair_beta"])
    signature = stamp(states)
    np.savez(folder/"experts.npz",**states)
    log = dict(total=perf_counter_ns()-start,panels=clock)
    (folder/"train.json").write_text(json.dumps(log,sort_keys=True,indent=1))
    return dict(source=source,stamp=signature,panels=panels)


if __name__=="__main__":
    print(json.dumps(fit(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
