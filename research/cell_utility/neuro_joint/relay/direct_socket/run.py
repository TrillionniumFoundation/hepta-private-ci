"""Real byte transfers. All three paths under the same cap, no new target observations."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from prefix import DOMAINS
from ..direct_line.solver import PRIMARY
from ..direct_pcg.solver import partition
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .client import Cluster
from .lock import HERE,bind
from .oracle import reference
from .wire import METHODS,REPEATS


def measure(cluster,rows,panel,model,index):
    cap = panel["cap"]
    start = perf_counter_ns()
    oracle = reference(rows,cap,model,panel["variants"][PRIMARY])
    clock = dict(reference=perf_counter_ns()-start,runs={k:[] for k in METHODS})
    recorded = {}
    evidence = None
    for trial in range(REPEATS+1):
        for i in range(len(METHODS)):
            name = METHODS[(i+index+trial)%len(METHODS)]
            outcome,times = cluster.update(rows,cap,name,oracle)
            usage = outcome.pop("cost")
            if evidence is None:
                evidence = outcome
            check(evidence==outcome,"common state and charges")
            if trial==0:
                recorded[name] = usage
            check(recorded[name]==usage,"native path")
            clock["runs"][name].append(times)
    check(recorded["inline"]==recorded["c"],"same calls")
    return dict(**evidence,usage=recorded),clock


def run(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    start = perf_counter_ns()
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,models,old,records,build = bind(
            relay,reduction,compact,teacher,stack,direct,pcg,line,Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        panels,timing = {},{}
        project = 0
        with Cluster(records) as cluster:
            for domain in DOMAINS:
                tick = perf_counter_ns()
                rows,roster,audit = inventory(archive,domain,True)
                check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"roster")
                project += perf_counter_ns()-tick
                for target in TEACHERS:
                    tick = perf_counter_ns()
                    heading = domain+"_"+target
                    a,b = donors(target)
                    train,meta = matched(rows[a],rows[b])
                    check(meta==prior["panels"][heading]["training"],"matched rows")
                    ids = task_ids(rows[a],rows[b],meta)
                    project += perf_counter_ns()-tick
                    for arm in ARMS:
                        tick = perf_counter_ns()
                        key = heading+"_"+arm
                        local = partition(*train[arm],ids)
                        project += perf_counter_ns()-tick
                        panels[key],timing[key] = measure(cluster,local,old[key],models[key+"_"+PRIMARY],
                                                          len(panels))
    log = dict(total=perf_counter_ns()-start,binding=bound-start,build=build,cluster=cluster.clock,
               projection=project,panels=timing)
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=panels,repeats=REPEATS,handshake=cluster.cost,versions=cluster.version)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
