from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ..direct_projection.rectangles import REPEATS
from ..direct_stream.reference import panels
from ..model import check
from .client import Cluster
from .lock import HERE,bind
from .protocol import ARMS
from .reference import reference_paths


def measure(cluster,waves,index,first,paths,repeats=REPEATS):
    clocks = {"_".join(arm):[] for arm in ARMS}
    outcomes = {}
    for t in range(repeats+1):
        for shift in range(len(ARMS)):
            arm = ARMS[(index+first+shift+t)%len(ARMS)]
            name = "_".join(arm)
            route,info = paths[arm[0]]
            frames,work,client,workers = (Counter() for _ in range(4))
            for phase,(blocks,expected) in enumerate(zip(waves,route,strict=True)):
                a,b,c,d = cluster.wave(blocks,phase,arm,first,expected)
                frames.update(a)
                work.update(b)
                client.update(c)
                workers.update(d)
            result = dict(info,frames=dict(frames),usage=dict(work))
            check(outcomes.setdefault(arm[0],result)==result,"repeated path or matched C cycle")
            if t:
                clocks[name].append(dict(client=dict(client),workers=dict(workers)))
    return outcomes,clocks


def run(archive,*args):
    start = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,training,older,prior,records = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        cases = dict(panels(archive,training))
        projected = perf_counter_ns()
        check(cases.keys()==older.keys()==prior.keys() and len(cases)==12,"streams")
        outcomes,times = {},{}
        with Cluster(records) as cluster:
            for i,(key,waves) in enumerate(cases.items()):
                prepared = perf_counter_ns()
                paths = reference_paths(waves,older[key]["natural"],prior[key])
                elapsed = perf_counter_ns()-prepared
                outcomes[key],times[key] = [],dict(reference=elapsed,starts=[])
                for first in range(8):
                    result,timing = measure(cluster,waves,i,first,paths[first])
                    outcomes[key].append(result)
                    times[key]["starts"].append(timing)
                print("complete",i+1,"streams",cluster.version,"versions",file=sys.stderr,flush=True)
    clock = dict(total=perf_counter_ns()-start,binding=bound-start,projection=projected-bound,
                 panels=times,cluster=cluster.clock)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=outcomes,arms=ARMS,repeats=REPEATS,versions=cluster.version,
                handshake=cluster.cost)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
