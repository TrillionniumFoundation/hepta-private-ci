"""Count all offline training uploads on exactly the old partitions."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from prefix import DOMAINS
from ..direct_blocks.solver import METHODS
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import ARMS,TEACHERS,donors,inventory,matched
from .codec import KINDS
from .lock import HERE,bind
from .measure import panel


def overview(panels):
    entries = list(panels.values())
    choices = Counter(v["choice"] for p in entries for v in p["owners"])
    totals = {k:sum(p["total"][k] for p in entries) for k in KINDS
              if all(k in p["total"] for p in entries)}
    limits = {}
    for method in METHODS:
        data = [p["limits"][method] for p in entries]
        rows = {k:sum(v[k] for v in data) for k in ("first_fits","cached_fits","strict_fits")}
        for mode in ("standalone","path"):
            feasible = [v[mode] for v in data if v[mode] is not None]
            rows[mode] = dict(feasible=len(feasible),no_step=feasible.count(0),
                              minimum=min(feasible,default=None),maximum=max(feasible,default=None))
        limits[method] = rows
    return dict(count=len(entries),choices=dict(choices),total=totals,limits=limits,
                cap=sum(v["cap"] for v in entries),
                one_codec=sum(v["total"][v["one_codec"]] for v in entries),
                average=sum(v["average"] for v in entries),
                average_fits=sum(v["average"]<=v["cap"] for v in entries),
                maximum_drift=max(v["drift"] for v in entries))


def run(archive,relay,reduction,compact,teacher,stack,direct,pcg,folder):
    source,prior,reference,models,frozen = bind(relay,reduction,compact,teacher,stack,direct,pcg)
    check(source==json.loads((HERE/"source.json").read_text()),"binding")
    start = perf_counter_ns()
    panels,timing = {},{}
    for domain in DOMAINS:
        rows,roster,audit = inventory(archive,domain,True)
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"roster")
        for target in TEACHERS:
            heading = domain+"_"+target
            a,b = donors(target)
            train,meta = matched(rows[a],rows[b])
            check(meta==prior["panels"][heading]["training"],"matched rows")
            ids = task_ids(rows[a],rows[b],meta)
            for arm in ARMS:
                key = heading+"_"+arm
                x,y = train[arm]
                panels[key],timing[key] = panel(x,y,ids,reference["panels"][key],
                                                models[key+"_center"],frozen["panels"][key])
    elapsed = dict(total=perf_counter_ns()-start,panels=timing)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    (folder/"timing.json").write_text(json.dumps(elapsed,sort_keys=True,indent=1))
    return dict(source=source,panels=panels,all_arms=overview(panels),
                mixtures=overview({k:v for k,v in panels.items() if k.endswith("_pair")}))


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
