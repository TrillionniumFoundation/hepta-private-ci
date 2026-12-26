"""Price every encoded frame against several physical topologies, keeping the same registrations."""
from collections import defaultdict
import json
from pathlib import Path
from .panel import logical,source
from .topology import Scheme,GRAPHS,cost,combine
from .book import MODES as INDEX
from ..policy import EPOCHS,MODES
from ...directory.routing import need

HERE = Path(__file__).parent


def evaluate(folder,model,repo):
    from ...replay import timed
    old = json.loads((HERE.parent/"budget"/"results.json").read_bytes())
    seed,make = source(folder,model,repo)
    graphs = {k:Scheme(k) for k in GRAPHS}
    data = defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    ledgers,identity,clock = [],[],[]
    for e in range(1,EPOCHS):
        def replay():
            gates,rows = make(e)
            exact = {}
            seen = set()
            for key,mode,sizes,packets,digest in logical(gates,rows,seed,e):
                seen.add(digest)
                for name,scheme in graphs.items():
                    out = cost(scheme,sizes,packets)
                    data[mode][key][name].append(out)
                    if key=="short24" and name=="four":
                        exact[mode] = out
            need(len(seen)==1)
            return exact,seen.pop()
        (record,digest),elapsed = timed(replay)
        ledgers.append(record)
        identity.append(digest)
        clock.append(elapsed)
        print("batch",e,flush=True)
    network = {k:g.metrics() for k,g in graphs.items()}
    report = {}
    for mode,group in data.items():
        cases = {key:{g:combine(stats) for g,stats in x.items()} for key,x in group.items()}
        need(set(cases)==set(INDEX))
        parent = old["results"][mode]["protocols"]
        for k in ("full","first"):
            ref = parent[k+"_all"]
            wired = cases[k]["complete"]
            need(wired["hops"]["query"]==ref["total"]["queries"] and wired["total"]==ref["all_bytes"])
        main = cases["short24"]["four"]
        checks = dict(links=(EPOCHS-1)*network["four"]["links"]<=1579,
                      traffic=main["total"]<cases["full"]["complete"]["total"],
                      peak=main["busiest"]*2<=cases["short24"]["star"]["busiest"])
        report[mode] = dict(cases=cases,checks=checks,conditional_pass=all(checks.values()),
                            logical_layout=parent["full_all"]["total"]["edges"])
    need(set(report)==set(MODES))
    return dict(network=network,panels=report,source=old["parent"],ledgers=ledgers,
                output_digests=identity,workers_replayed=False,adoptions=0),clock


if __name__=="__main__":
    from ..train import args
    from ...replay import timed,save
    f,m,r,o = args()
    (value,clock),bill = timed(lambda:evaluate(f,m,r))
    save(o/"results.json",value)
    save(o/"time.json",dict(bill,batches=clock))
    print({m:r["checks"] for m,r in value["panels"].items()})
