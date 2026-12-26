"""Counterbalance cache order on identical optimizer runs. Counters include heap construction."""
from collections import Counter
import gc
import json
from pathlib import Path
import platform
import sys
from time import perf_counter_ns,process_time_ns

from gepa_index import Indexed,Machine,METHODS,SEEDS,Search,comparable,verify_gepa
from sense_prepare import HERE,check,digest


def timed(root,kernel,packet):
    framework,_ = verify_gepa(root)
    reference = json.loads((HERE/"gepa_A.json").read_bytes())
    data = json.loads(packet.read_bytes())["groups"]
    check(digest(packet)==json.loads((HERE/"gepa_input_A.json").read_bytes())["packet"],"A")
    machine = Machine(kernel)
    blocks = []
    try:
        for order in range(4):
            times = {m:{"rebuild":Counter(),"indexed":Counter()} for m in METHODS}
            for label,rows in sorted(data.items()):
                for j,seed in enumerate(SEEDS):
                    offset = (order+j)%len(METHODS)
                    for method in METHODS[offset:]+METHODS[:offset]:
                        group = ((Search,"rebuild"),(Indexed,"indexed"))
                        if (j+order)%2:
                            group = group[::-1]
                        for cls,k in group:
                            gc.collect()
                            start = perf_counter_ns()
                            clock = process_time_ns()
                            agent = cls(rows,seed,machine,framework)
                            trial = agent.fit(method)
                            del agent
                            cpu = process_time_ns()-clock
                            elapsed = perf_counter_ns()-start
                            check(comparable(trial)==comparable(reference["results"][label][method][seed]),
                                  "same stream")
                            times[method][k].update(cpu_ns=cpu,wall_ns=elapsed,
                                scans=trial["cost"]["scans"],runs=1)
            blocks.append(times)
    finally:
        machine.close()
    return dict(repeats=blocks,architecture=platform.machine(),python=platform.python_version(),
                source={k:digest(HERE/k) for k in
                        ("gepa_clock.py","gepa_search.py","gepa_index.py","gepa_A.json")})


if __name__=="__main__":
    print(json.dumps(timed(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
