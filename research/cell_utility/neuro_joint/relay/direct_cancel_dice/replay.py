"""No cross-round caching, no mixtures of held-out directions."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import query,account_split,digest
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import category
from ..direct_cancel_value.value import PRICES
from ..direct_cancel_value.replay import partition,q
from ..direct_cancel_dual.replay import select as predecessor
from ..direct_cancel_match.replay import panels,batching,WINDOWS
from ..direct_cancel_match.risk import moments,finish
from ..direct_cancel_cells.model import loss,classify
from .transport import exchange
from .law import ORDERS,examples


MODES = tuple(place+"/"+name for place in ("local","global") for name in ORDERS)


def select(fx,reverse,training):
    start = perf_counter_ns()
    anchor,archive,cost = predecessor(fx,reverse,training)
    path = Path(__file__).resolve().parent.parent/"direct_cancel_dual"/"selection.json"
    check(anchor==json.loads(path.read_bytes())["choice"],"prior choices")
    previous = perf_counter_ns()-start
    start = perf_counter_ns()
    groups = panels(fx,archive)
    prep = perf_counter_ns()-start
    elapsed = Counter()
    run = {}
    h = sha256()
    calls = Counter()
    assigned = Counter()
    for panel,group in sorted(groups.items()):
        for i,(row,c,order,record) in sorted(group.items()):
            if panel=="full":
                assigned[str(c)] += 1
        for window in WINDOWS:
            batches = batching(group,window)
            for price in PRICES:
                session = (panel,window,price)
                out = []
                for seq,ids in enumerate(batches):
                    seed = int.from_bytes(digest(f"slot-die-v1/{panel}/{window}/{price}/{seq}")[:8],"big")
                    selected = [i for i in ids if group[i][3][1]["lower"]>F(price)]
                    keys = {i:group[i][0] for i in selected}
                    owners = {i:group[i][1] for i in selected}
                    methods = {}
                    for mode in MODES:
                        def fetch(key):
                            return category(query(fx.tools,key))
                        t = perf_counter_ns()
                        place,rule = mode.split("/")
                        paths,laws,stats = exchange(keys,owners,rule,place=="global",seed,seq,fetch)
                        elapsed[mode] += perf_counter_ns()-t
                        encoded_laws = [[refs,[[[keys[i].index(x) for i,x in zip(refs,out,strict=True)],str(w)]
                                                for out,w in table.items()]] for refs,table in laws]
                        calls[mode] += stats["calls"]
                        h.update(encoded([session,seq,mode,encoded_laws,*[[i,keys[i].index(x),z]
                                  for i,(x,z) in sorted(paths.items())],
                                  {key:str(value) for key,value in stats.items()}])+b"\n")
                        methods[mode] = paths,laws,stats
                    for rule in ORDERS:
                        check(methods["global/"+rule][2]["expected_calls"]<=methods["local/"+rule][2]["expected_calls"],"dedup")
                    out.append((ids,selected,methods))
                run[session] = out
    return (dict(theory=examples(),commitment=h.hexdigest(),prior=anchor["commitment"],prior_calls=anchor["calls"],
                 assigned=assigned,details=sum(assigned.values()),status=calls),
            (groups,run),dict(prior_ns=previous,panels_ns=prep,dispatch_ns=elapsed))


def evaluate(group,out,labels,price):
    scores = {k:Counter() for k in MODES}
    for ids,selected,methods in out:
        values = {}
        for i in selected:
            row = group[i][0]
            prior,record,_ = group[i][3]
            answers,y = labels[i]
            values[i] = {x:loss(prior,y)-loss(record["policy"][category(answers[x])],y)-F(price) for x in row}
        summary,_,_ = moments(values)
        for mode,(paths,laws,stats) in methods.items():
            c = scores[mode]
            c.update(stats)
            c.update(summary)
            for i in ids:
                prior,record,_ = group[i][3]
                answers,y = labels[i]
                pred = prior
                if i in paths:
                    x,z = paths[i]
                    check(category(answers[x])==z,"status")
                    pred = record["policy"][z]
                    c["sample"] += values[i][x]
                    c["losses"] += int(values[i][x]<0)
                c["hits"] += int(classify(pred)==y)
                c["tasks"] += 1
            # The variance of a sum over one group sharing the draw
            # replaces its independent variance. Count unordered losses.
            for refs,table in laws:
                check(bool(table),"law")
                v = {i:values[i] for i in refs}
                base,_,_ = moments(v)
                square = pairs = F(0)
                totals = []
                for path,w in table.items():
                    gain = [values[i][x] for i,x in zip(refs,path,strict=True)]
                    n = sum(g<0 for g in gain)
                    totals.append(sum(gain))
                    square += w*sum(gain)**2
                    pairs += w*F(n*(n-1),2)
                c["minimum"] += min(totals)
                c["variance"] += square-base["expected"]**2-base["variance"]
                c["loss_covariance"] += pairs-(base["loss_mass"]**2-base["loss_squares"])/2
    return scores


def pack(records,price):
    merged = {k:Counter() for k in MODES}
    for scores in records:
        for mode,c in scores.items():
            merged[mode].update(c)
    for c in merged.values():
        finish(c)
        c.setdefault("minimum",F(0))
    for rule in ORDERS:
        ref,root = merged["local/"+rule],merged["global/"+rule]
        check(ref["expected"]==root["expected"],"expectation")
        root["saved"] = (ref["expected_calls"]-root["expected_calls"])*F(price)
        root["break_even"] = str(root["saved"]/root["expected_bytes"])
        root["existing"] = str(root["saved"]/(root["expected_bytes"]-root["seed"]))
    return {mode:{k:q(v) if isinstance(v,F) else v for k,v in c.items()} for mode,c in merged.items()}


def score(fx,reverse,numbers,data):
    groups,run = data
    _,held = account_split(fx.accounts)
    labels,audit = {},Counter()
    roster = list(enumerate(sample(fx,held,False)))
    for i,(k,u) in reversed(roster) if reverse else roster:
        why,case,issue,answers,label = inspect(fx,u,k)
        check(not issue,"audit")
        tag = partition(case.keys)
        if tag!="mixed":
            check(not numbers[tag]&{flight for flight,day in answers},"disjoint")
        audit["details"] += 1
        audit["status"] += len(answers)
        audit[tag] += 1
        labels[i] = (answers,label)
    panels = {"all":{},"unseen":{}}
    for window in WINDOWS:
        for price in PRICES:
            items = {k:evaluate(group,run[k,window,price],labels,price) for k,group in groups.items()}
            key = f"{window}/{price}"
            panels["all"][key] = pack([items["full"]],price)
            panels["unseen"][key] = pack([items["0"],items["1"]],price)
    return dict(audit=audit,panels=panels)
