"""No new target reads. Recompute each public training panel and match its locked updates."""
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
from .bench import benchmark,REPEATS
from .lock import HERE,bind


def run(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    start = perf_counter_ns()
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,center,models,old,calls,times = bind(
            relay,reduction,compact,teacher,stack,direct,pcg,line,Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        build = perf_counter_ns()
        panels,timing = {},{}
        project = 0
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
                    panels[key],timing[key] = benchmark(local,len(panels),center[key+"_center"],old[key],
                                                        models[key+"_"+PRIMARY],calls)
    log = dict(total=perf_counter_ns()-start,binding=build-start,setup=times,projection=project,panels=timing)
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=panels,repeats=REPEATS)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
