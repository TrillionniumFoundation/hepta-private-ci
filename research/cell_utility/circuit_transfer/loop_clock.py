"""Interleave all six orders. Include input encoding but no simulator or model selection."""
from itertools import permutations, product
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sys

from loop_compile import graphs, design, KINDS, save, plain, executor, tokens, require


def bench(path):
    g = graphs()["dedup"]
    # A full-cycle index multiplier followed by the same 512-item prefix for each method.
    space = list(product(range(4),repeat=6))
    batch = [space[(4051*i+2026)%4096] for i in range(512)]
    orders = list(permutations(("direct",*KINDS)))
    step = {"direct":lambda x:plain(g,x)}
    times = {k:[] for k in orders[0]}
    creation = {k:[] for k in KINDS}
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        stock = executor(path,folder)
        for n in range(len(orders)):
            for kind in KINDS[::(-1)**n]:
                name = kind+str(n)
                start = perf_counter_ns()
                cfg,w = design(g,kind)
                built = perf_counter_ns()
                save(folder,name,cfg,w)
                written = perf_counter_ns()
                net = stock.load(name)
                ready = perf_counter_ns()
                creation[kind].append([built-start,written-built,ready-written])
                step[kind] = lambda obs,k=kind,model=net:stock.generate(model,tokens(obs,4,k))[0]
        expected = bytes(map(step["direct"],batch))
        for fn in step.values():
            require(bytes(map(fn,batch))==expected,"warmup")
        for order in orders:
            for k in order:
                start = perf_counter_ns()
                out = bytes(map(step[k],batch))
                times[k].append(perf_counter_ns()-start)
                require(out==expected,"clock decisions")
    return dict(count=len(batch),orders=orders,ns=times,construction_ns=creation,
                median_ns={k:median(v) for k,v in times.items()},
                creation_medians_ns={k:list(map(median,zip(*v))) for k,v in creation.items()})


if __name__ == "__main__":
    print(json.dumps(bench(Path(sys.argv[1])),sort_keys=True,indent=2))
