"""Private application readback against the Chain research V2 profile."""
from contextlib import closing
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from types import SimpleNamespace

from ..run import inputs, require, pin, save
from ..restart.run import SUCCESS, EDGE, DIRECTIONS
from .ledger import state
from .source import project

PINS = {
    "public_step.py": "3c8051015b55070d8539d779d06dd89b21e4c0d1b424f399a0e05a2765573f94",
    "checkpoint_transport.py": "2466f8da4590e61b32ea077f023f9bc443e06cec3f161776fcd667e31664f743",
    "capacity_v3_owner_probe.rs": "7484648e91c7040c2b6c572e68e4f12a63a2ff7d1e0bff2877e2ab906a08707f",
    "capacity_v3_owner_experiment.py": "e6a55c67f59ed01a656733f8fa86e1880bfefdf478ced0956fe1c415f1d44c6f",
}


def run(checkpoint,services,ledgers,chain,binary,out):
    chain = chain.resolve()
    require(all(pin((chain/f).read_bytes())["sha256"]==digest for f,digest in PINS.items()),"Chain pins")
    sys.path.insert(0,str(chain))
    from capacity_v3_owner_experiment import Probe
    from checkpoint_transport import ImmutableObjects, identity
    from public_step import Trial,Consumer
    x,y = inputs(SimpleNamespace(checkpoint=checkpoint))
    out.mkdir()
    records,cost = {},{}
    for point in (*SUCCESS,*EDGE):
        t = monotonic_ns()
        ops,waiting = project(services/point/"service",x,y)
        n,words,rows = state(ledgers/(point+".db"))
        require(rows==[(op,i+1) for i,op in enumerate(ops)] and n==len(rows),"local version history")
        require((waiting is None)==(n==2) and words==(x if n!=1 else y),"current bytes")
        # Fixed local fixture boundaries. Both trials run in distinct temporary stores.
        ep = identity(["ordered-m24",point])
        trial = Trial(identity(["local-audit",ep]),ep,pin(x)["sha256"],pin(y)["sha256"])
        with TemporaryDirectory(dir=out) as td:
            base = Path(td)
            Probe(binary,base).register()
            def cold(fn):
                with closing(ImmutableObjects(base/"objects")) as store:
                    return fn(Consumer(trial,Probe(binary,base),store))
            requests = []
            for i,(op,version) in enumerate(rows):
                req = trial.request(i,identity([ep,DIRECTIONS[i]]),op["origin"])
                require(req["before"]==pin(bytes.fromhex(op["before"]))["sha256"] and
                        req["after"]==pin(bytes.fromhex(op["after"]))["sha256"],"inline identity")
                require(cold(lambda c:c.apply(req))==("applied",version),"advance")
                requests.append(req)
            if waiting is not None:
                require(waiting==DIRECTIONS[n],"pending")
            for i,req in reversed(list(enumerate(requests))):
                require(cold(lambda c:c.apply(req))==("duplicate",i+1),"readback")
            history = cold(lambda c:c.history())
            status = cold(lambda c:c.status())
            require([r for r,_ in history]==requests,"exact complete prefix")
            require(n==status["steps"]==Probe(binary,base).count() and
                    status["model"]==pin(words)["sha256"],"frontier")
            require(all(status[k] is False for k in ("execution_authenticated","independent_benefit",
                    "disclosure","reward","consensus","activation")),"no authority")
            records[point] = dict(steps=n,duplicates=len(requests),pending=waiting,
                                  history_bytes=sum(len(cp.raw) for _,cp in history))
        cost[point] = monotonic_ns()-t
    save(out,"chain.json",dict(cases=records,chain_sources=PINS,authority=False,payments=0))
    save(out,"chain_time.json",cost)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
