"""No cross-round caching, no mixtures of held-out directions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import query,account_split,acquire,reason,digest
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import category
from ..direct_cancel_value.value import PRICES
from ..direct_cancel_value.replay import partition,q
from ..direct_cancel_dual.replay import select as predecessor
from .wire import MODES,exchange
from .risk import update,finish

WINDOWS = (1,32,0)


def panels(fx,archive):
    _,held = account_split(fx.accounts)
    groups = defaultdict(dict)
    for i,(k,u) in enumerate(sample(fx,held,False)):
        tag,found = archive[k]
        case,error = acquire(fx.tools,u,k,reason(k))
        check(not error and partition(case.keys)==tag,"task")
        owner = digest("match-cell-v1/"+u)[0]%8
        order = digest("match-order-v1/"+k)
        for panel,record in found.items():
            groups[panel][i] = (case.keys,owner,order,record)
    return groups


def batching(group,window):
    ids = sorted(group,key=lambda i:(group[i][2],i))
    width = window or len(ids)
    return [ids[start:start+width] for start in range(0,len(ids),width)]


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
                    seed = int.from_bytes(digest(f"match-v1/{panel}/{window}/{price}/{seq}")[:8],"big")
                    selected = [i for i in ids if group[i][3][1]["lower"]>F(price)]
                    keys = {i:group[i][0] for i in selected}
                    owners = {i:group[i][1] for i in selected}
                    methods = {}
                    for mode in MODES:
                        def fetch(key):
                            return category(query(fx.tools,key))
                        t = perf_counter_ns()
                        paths,pairs,stats = exchange(mode,keys,owners,seed,seq,fetch)
                        elapsed[mode] += perf_counter_ns()-t
                        if mode in ("local","independent"):
                            for i,(x,z) in paths.items():
                                idx,val,pred = group[i][3][2][price]
                                check(keys[i][idx]==x and z==val,"independent parity")
                        calls[mode] += stats["calls"]
                        h.update(encoded([session,seq,mode,pairs,*[[i,keys[i].index(x),z]
                                  for i,(x,z) in sorted(paths.items())],
                                  {key:str(value) for key,value in stats.items()}])+b"\n")
                        methods[mode] = paths,pairs,stats
                    check(methods["local"][0]==methods["independent"][0],"same draw")
                    for mode in ("pair","rank"):
                        check(methods[mode][2]["expected_calls"]<=methods["independent"][2]["expected_calls"],
                              "weak reduction")
                    out.append((ids,selected,methods))
                run[session] = out
    return (dict(commitment=h.hexdigest(),prior=anchor["commitment"],prior_calls=anchor["calls"],
                 assigned=assigned,details=sum(assigned.values()),status=calls),
            (groups,run),dict(prior_ns=previous,panels_ns=prep,dispatch_ns=elapsed))


def evaluate(group,out,labels,price):
    scores = {k:Counter() for k in MODES}
    for ids,selected,methods in out:
        profiles = {i:(group[i][0],group[i][3][0],group[i][3][1]["policy"]) for i in ids}
        for mode,(paths,pairs,stats) in methods.items():
            scores[mode].update(stats)
            update(scores[mode],mode,profiles,paths,pairs,selected,labels,F(price))
    return scores


def pack(records,price):
    merged = {k:Counter() for k in MODES}
    for scores in records:
        for mode,c in scores.items():
            merged[mode].update(c)
    for c in merged.values():
        finish(c)
    ref = merged["independent"]
    local = merged["local"]
    out = {}
    for mode,c in merged.items():
        check(c["expected"]==ref["expected"],"individual baseline")
        c["saved"] = (ref["expected_calls"]-c["expected_calls"])*F(price)
        c["saved_local"] = (local["expected_calls"]-c["expected_calls"])*F(price)
        extra = c["expected_bytes"]-ref["expected_bytes"]
        c["delta_bytes"] = extra
        c["break_even"] = str(c["saved"]/extra) if extra>0 else None
        c["break_local"] = str(c["saved_local"]/c["expected_bytes"]) if c["expected_bytes"]>0 else None
        if mode=="rank":
            reduced = extra-c["seed"]
            c["without_order"] = str(c["saved"]/reduced) if reduced>0 else None
        out[mode] = {k:q(v) if isinstance(v,F) else v for k,v in c.items()}
    return out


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
