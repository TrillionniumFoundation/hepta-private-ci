"""Replay frozen task streams on independent workers, including all timing and audit traffic."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ..direct_socket.wire import METHODS,REPEATS
from ..model import check
from .client import Cluster
from .lock import HERE,bind
from .reference import panels,replay


def measure(cluster,waves,expected,index):
    clocks = {k:[] for k in METHODS}
    evidence = None
    recorded = {}
    for trial in range(REPEATS+1):
        for i in range(len(METHODS)):
            name = METHODS[(i+index+trial)%len(METHODS)]
            balance = 0
            logs,usage,clock = [],[],[]
            for phase,(blocks,reference) in enumerate(zip(waves,expected,strict=True)):
                result,times = cluster.wave(blocks,phase,balance,name,reference)
                balance = result["bill"]["balance"]
                usage.append(result.pop("usage"))
                logs.append(result)
                clock.append(times)
            clocks[name].append(clock)
            if evidence is None:
                evidence = logs
            check(evidence==logs,"bills")
            if trial==0:
                recorded[name] = usage
            check(recorded[name]==usage,"kernel calls")
    check(recorded["inline"]==recorded["c"],"native coverage")
    return dict(waves=evidence,usage=recorded),clocks


def run(archive,*args):
    start = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,records,build = bind(*args[:-1],Path(tmp))
        identity = (HERE/"frozen.json").read_bytes()
        frozen = json.loads(identity)
        check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        cases = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(cases.keys()==frozen["panels"].keys() and len(cases)==12,"cases")
        results,timing = {},{}
        with Cluster(records) as cluster:
            for key,waves in cases.items():
                tick = perf_counter_ns()
                record,expected = replay(waves)
                check(record==frozen["panels"][key],"reference")
                ref = perf_counter_ns()-tick
                results[key],clock = measure(cluster,waves,expected,len(results))
                timing[key] = dict(reference=ref,runs=clock)
    log = dict(total=perf_counter_ns()-start,binding=bound-start,build=build,cluster=cluster.clock,
               projection=projected-bound,panels=timing)
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=results,frozen=sha256(identity).hexdigest(),repeats=REPEATS,
                handshake=cluster.cost,versions=cluster.version)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
