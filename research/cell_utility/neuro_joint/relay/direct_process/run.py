"""Replay all assignments and methods with fresh worker state for each four-wave trajectory."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ..direct_projection.rectangles import METHODS,REPEATS
from ..direct_shrink.schedule import roster
from ..direct_stream.protocol import WAVES
from ..direct_stream.reference import panels
from ..model import check
from .client import Cluster
from .lock import HERE,bind
from .reference import replay


def measure(cluster,waves,proofs,index,root,repeats=REPEATS):
    slots = roster(root)
    blocks = [[wave[i] for i in slots] for wave in waves]
    times = {k:[] for k in METHODS}
    evidence,usage = None,{}
    for trial in range(repeats+1):
        for i in range(len(METHODS)):
            method = METHODS[(i+index+root+trial)%len(METHODS)]
            before = 0
            frames,cost,client,workers = (Counter() for _ in range(4))
            for phase,(rows,proof) in enumerate(zip(blocks,proofs,strict=True)):
                before,traffic,work,clock,process = cluster.wave(rows,phase,before,method,proof)
                frames.update(traffic)
                cost.update(work)
                client.update(clock)
                workers.update(process)
            if evidence is None:
                evidence = dict(frames)
            check(dict(frames)==evidence,"traffic matched")
            if trial==0:
                usage[method] = dict(cost)
            else:
                check(dict(cost)==usage[method],"coverage")
                times[method].append(dict(client=dict(client),workers=dict(workers)))
    check(usage["inline"]==usage["c"],"native counts")
    digest = sha256(b"".join(e.digest() for e in proofs)).hexdigest()
    result = dict(frames=evidence,usage=usage,waves=len(proofs),takes=sum(e.take for e in proofs),
                  terminal=proofs[-1].ledger[2],digest=digest)
    return result,times


def run(archive,*args):
    start = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old,records = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        cases = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(cases.keys()==old["panels"].keys() and len(cases)==12,"cases")
        result,timing = {},{}
        with Cluster(records) as cluster:
            for index,(name,waves) in enumerate(cases.items()):
                begin = perf_counter_ns()
                expected = replay(waves,old["panels"][name]["natural"])
                result[name] = []
                timing[name] = dict(reference=perf_counter_ns()-begin,roots=[])
                for root,proofs in enumerate(expected):
                    data,times = measure(cluster,waves,proofs,index,root)
                    result[name].append(data)
                    timing[name]["roots"].append(times)
        check(cluster.version==len(cases)*8*WAVES*len(METHODS)*(REPEATS+1),"all versions")
    clock = dict(total=perf_counter_ns()-start,binding=bound-start,projection=projected-bound,
                 cluster=cluster.clock,panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=result,repeats=REPEATS,
                handshake=cluster.cost,versions=cluster.version)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
