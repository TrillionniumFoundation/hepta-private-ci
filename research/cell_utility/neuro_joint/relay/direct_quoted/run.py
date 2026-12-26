"""Alternate two price controllers and two kernels on the same eight processes."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ..direct_bids.bids import PRIMARY
from ..direct_projection.rectangles import REPEATS
from ..direct_shrink.schedule import roster
from ..direct_stream.protocol import SCHEDULE,WAVES
from ..direct_stream.reference import panels
from ..model import check
from .client import Cluster
from .lock import HERE,bind
from .reference import digest,expected
from .stream import ARMS


def measure(cluster,waves,proofs,index,root,repeats=REPEATS):
    slots = roster(root)
    blocks = [[wave[i] for i in slots] for wave in waves]
    timing = {"_".join(k):[] for k in ARMS}
    evidence,usage = {},None
    for trial in range(repeats+1):
        for i in range(len(ARMS)):
            arm = ARMS[(i+index+root+trial)%len(ARMS)]
            mode,method = arm
            before = 0
            frames,cost,client,workers = (Counter() for _ in range(4))
            for phase,(rows,proof) in enumerate(zip(blocks,proofs,strict=True)):
                before,traffic,work,clock,process = cluster.wave(rows,phase,before,arm,proof)
                frames.update(traffic)
                cost.update(work)
                client.update(clock)
                workers.update(process)
            if mode not in evidence:
                evidence[mode] = dict(frames=frames,balance=before)
            if usage is None:
                usage = dict(cost)
            check(evidence[mode]==dict(frames=dict(frames),balance=before),"matched fees")
            check(dict(cost)==usage,"kernel coverage")
            if trial:
                timing["_".join(arm)].append(dict(client=dict(client),workers=dict(workers)))
    a,b = evidence["client"],evidence["peer"]
    check(a["balance"]+SCHEDULE*WAVES==b["balance"],"schedule savings")
    check(all(a["frames"][k]-b["frames"][k]==(SCHEDULE*WAVES if k in ("training","total") else 0)
              for k in a["frames"]),"same client traffic outside schedule")
    return dict(evidence=evidence,usage=usage,digest=digest(proofs)),timing


def run(archive,*args):
    start = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old,bids,records = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        cases = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(cases.keys()==old["panels"].keys()==bids["panels"].keys() and len(cases)==12,"cases")
        result,timing = {},{}
        with Cluster(records) as cluster:
            for index,(name,waves) in enumerate(cases.items()):
                begin = perf_counter_ns()
                proofs = expected(waves,old["panels"][name]["natural"],bids["panels"][name][PRIMARY])
                result[name] = []
                timing[name] = dict(reference=perf_counter_ns()-begin,roots=[])
                for root,entries in enumerate(proofs):
                    data,times = measure(cluster,waves,entries,index,root)
                    result[name].append(data)
                    timing[name]["roots"].append(times)
                print("complete",index+1,"streams",cluster.version,"versions",file=sys.stderr,flush=True)
        check(cluster.version==len(cases)*8*WAVES*len(ARMS)*(REPEATS+1),"all versions")
    clock = dict(total=perf_counter_ns()-start,binding=bound-start,projection=projected-bound,
                 cluster=cluster.clock,panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=result,repeats=REPEATS,
                handshake=cluster.cost,versions=cluster.version)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
