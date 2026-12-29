"""Optional one-thread actual first-drive 0.1B replay. The full weights stream from disk."""
from argparse import ArgumentParser
from pathlib import Path
import resource
from time import perf_counter
import numpy as np
from .engine import encode,panel,need,sha
from ..standalone_20261228.hcsn import Model
from ..online_cell_20261228.replay import inputs,evaluate


def full(models,supplement,source,out):
    rows = panel(source)
    n = sum(len(s["y"]) for s in rows)
    started = perf_counter()
    net = Model(models,supplement,"0.1B",mode="first")
    mem = net.tensor("heads.MEM.weight")
    learn = net.tensor("heads.LEARN.weight")
    results = {"unmodified":[],"inside":[]}
    stages = []
    for key in ("first","second","reserve"):
        group = [r for r in rows if r["panel"]==key]
        x = inputs(group)
        counters = []
        for j in range(0,len(group),8):
            stamp = perf_counter()
            batch = group[j:j+8]
            h,y,_ = net.forward(x[j:j+8])
            need(net.used==set(net.tensors) and net.modified=={"blocks.0.drive.weight"},"full width")
            _,d = evaluate(h,y["PRED"],mem,learn,batch)
            for name in results:
                results[name].append(d[name])
            del h,y,d
            counters.append(perf_counter()-stamp)
        stages.append(dict(panel=key,batches=counters))
    elapsed = perf_counter()-started
    results = {k:np.concatenate(v) for k,v in results.items()}
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    need(peak<650000,"RSS cap")
    with out.open("xb") as f:
        np.savez(f,**results)
    return dict(size="0.1B",mode="first",cpu_seconds_wall=elapsed,peak_kib=int(peak),
                stages=stages,visible=n,scored=n-len(rows)*8,padded_positions=128*len(rows),
                hashes={k:sha(v.tobytes()) for k,v in results.items()},identity=net.identity)


if __name__=="__main__":
    p = ArgumentParser()
    for k in ("models","supplement","source","out"):
        p.add_argument(k,type=Path)
    args = p.parse_args()
    print(encode(full(**vars(args))).decode(),end="")
