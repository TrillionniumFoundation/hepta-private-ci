"""Conditional finite-panel sampling calculations. Never construct held-out forecasts."""
from contextlib import closing
from fractions import Fraction as F
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from host import Controller
from host.adapter.receiver import Endpoint
from host.native_cell.owner import Native
from prefix import DOMAINS, Q
from stream_owner import require
from ...reader import catalog
from ...support.dataset import Approval, load
from ..samples import Training
from .exhaust import exercise
from .moments import calculations, parts

K = 16


def diagnostics(a,b):
    h = len(a)
    exact = calculations(a,b,K)
    repeats = [calculations(a[:i]+a[i+1:],b[:i]+b[i+1:],K) for i in range(h)]
    # McDiarmid with replacement in one whole task bounded by 1/H on the coefficient.
    slack = math.sqrt(math.log(2*6/.05)/(2*h))
    scale = F(K,(K+2)**2)
    result = {}
    for name,pair in exact.items():
        loo = [float(case[name].gain) for case in repeats]
        g = float(pair.gain)
        summary = dict(average_prediction=float(pair.narrow.p), variance_narrow=float(pair.narrow.variance),
                       variance_wide=float(pair.wide.variance), coefficient=float(pair.coefficient),
                       gain_exact=str(pair.gain), gain=g,
                       leave_one=[min(loo),max(loo)],
                       joint_bound=[g-slack*float(scale),g+slack*float(scale)])
        if name != "cross":
            _,_,v,_,u = parts(a if name == "even" else b)
            summary.update(task_variance=float(v),within_correction=float(u))
        result[name] = summary
    return dict(tasks=h,available_rows=[sum(m for m,_ in table) for table in (a,b)],
                simultaneous_coefficient_radius=slack,designs=result)


def domain(owner, archive, d, expected):
    permit = Approval(owner,width=True,feedback=True)
    _,groups,report,_ = load(archive,d,"gpt",permit)
    sample = Training(d,groups)
    require(report == expected["dataset"] and len(sample.eligible) == expected["eligible"], "training subset")
    tables = []
    for port in (0,1):
        table = []
        for task in sample.eligible:
            idx,_ = sample.block_candidates[task,port]
            table.append((len(idx),int(sample.rows.y[idx].sum())))
        tables.append(table)
    result = diagnostics(*tables)
    permit.check()
    permit.close()
    return result


def run(worker, archive):
    here = Path(__file__).parent
    require(exercise() == json.loads((here/"exhaust.json").read_bytes()), "small exact design")
    prior = json.loads((here.parent/"development.json").read_bytes())["training"]
    panels = {}
    for d in DOMAINS:
        with TemporaryDirectory() as folder, closing(Controller(Path(folder)/d,d,create=True)) as host:
            owner = Native(Endpoint(host,catalog(d)),worker)
            panels[d] = domain(owner,archive,d,prior[d])
    return dict(budget=K,panels=panels,withdrawals=2,quantization_gain_bound=2/Q,
                held_out_projections=0,external_calls=0)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=1, sort_keys=True, allow_nan=False))
