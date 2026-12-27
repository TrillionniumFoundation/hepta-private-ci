"""Fixed and adaptive call order, in-memory framing and audit bounds."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
from struct import pack,unpack

from prefix import read,split,root,task_root
from ..direct_repeated.study import check,serialize,TEACHERS
from ..direct_compose_rank.candidate import describe,visible,frame
from ..direct_compose_rank.rank import predict
from .force import Controller,RULES,STATE,PAIRS,raw


def cohort(archive,d,engine,training,reverse):
    pool = {}
    for name in (TEACHERS[::-1] if reverse else TEACHERS):
        tasks,episodes = read(archive,d,name)
        keys = split(tasks)[0 if training else 1]
        for ep in episodes:
            k = task_root(d,ep["task_id"])
            if k in keys:
                pool[k,ep["trial"],name] = describe(engine,d,visible(ep["messages"]))
    return {key:tuple(pool[*key,n] for n in TEACHERS)
            for key in ((k,i) for k in keys for i in range(4))}


def dispatch(rule,controller,order,provider):
    meta = {}
    exact,short = {},{}
    sent = Counter()
    for i in order:
        check(i not in meta,"duplicate sender")
        meta[i] = unpack(">BBB",provider(i,"meta"))
        sent["calls"] += 1
        sent["writes"] += meta[i][0]
        sent["dispatch"] += 1
        sent["metadata"] += 3
        if rule in STATE:
            for peer in meta:
                count = meta[peer][1]
                if count and peer not in exact and sum(x[1]==count for x in meta.values())>1:
                    payload = provider(peer,"payload")
                    size, = unpack(">I",payload[:4])
                    check(size==len(payload)-4,"length")
                    exact[peer] = payload[4:]
                    short[peer] = sha256(payload[4:]).digest()
                    sent["query"] += 1
                    sent["length"] += 4
                    sent["delta"] += size
                    sent["proxy"] += 32
        status = []
        for a,b in PAIRS:
            if rule not in STATE or a not in meta or b not in meta:
                status.append(-1)
            elif meta[a][1]!=meta[b][1]:
                status.append(0)
            elif not meta[a][1]:
                status.append(1)
            else:
                equal = exact[a]==exact[b]
                check(equal==(short[a]==short[b]),"digest partition disagreement")
                status.append(int(equal))
        winner = controller.forced(rule,meta,tuple(status))
        if winner is not None:
            check(winner in meta,"inactive")
            sent["replies"] += len(meta)
            sent["exact_bytes"] = sum(sent[k] for k in ("dispatch","metadata","query","length","delta","replies"))
            sent["proxy_bytes"] = sent["exact_bytes"]-sent["length"]-sent["delta"]+sent["proxy"]
            sent["count/"+str(len(meta))] += 1
            return winner,sent
    raise ValueError("incomplete")


def replay(group,rule,controller,order):
    activated = set()
    def provide(i,stage):
        if stage=="meta":
            check(i not in activated,"activation")
            activated.add(i)
            return frame(group[i],"local")
        check(stage=="payload" and i in activated,"payload before metadata")
        return frame(group[i],"exact")[3:]
    return dispatch(rule,controller,order,provide)


def exhaustive(groups,old):
    ctrl = Controller(old)
    orders = tuple(permutations(ctrl.order))
    fits = {mode:dict(normal=tuple(map(F,v["normal"])),gradient=v["gradient"])
            for mode,v in old["models"].items()}
    ref = {key:predict(group,ctrl.order,fits) for key,group in groups.items()}
    data = {}
    for rule in RULES:
        options = data[rule] = {}
        for order in orders:
            options[order] = {}
            for key,group in groups.items():
                winner,usage = replay(group,rule,ctrl,order)
                check(winner==ref[key][0][rule],"route diverged")
                options[order][key] = usage
    return data,root(serialize(list(ref.values()))),dict(certificates=len(ctrl.certificates),
                                                        examined=ctrl.examined)


def signature(c):
    return pack(">BBB",*raw(c)).hex()


def order_cost(options):
    count = Counter()
    for stats in options.values():
        count.update(stats)
    return count


def fit(groups,opts):
    """All costs are calls. Tie by prior permutation order."""
    totals = {order:sum(item["calls"] for item in rows.values()) for order,rows in opts.items()}
    fixed = min(totals,key=totals.get)
    lower = sum(min(rows[key]["calls"] for rows in opts.values()) for key in groups)
    buckets = {}
    for first in dict.fromkeys(o[0] for o in opts):
        forks = [o for o in opts if o[0]==first]
        by_meta = defaultdict(Counter)
        for key,group in groups.items():
            if opts[forks[0]][key]["calls"]==1:
                check(opts[forks[1]][key]["calls"]==1,"first certificate")
                continue
            for order in forks:
                by_meta[signature(group[first])][order[1]] += opts[order][key]["calls"]-1
        decision = {m:min(choices,key=choices.get) for m,choices in by_meta.items()}
        total = len(groups)+sum(min(values.values()) for values in by_meta.values())
        buckets[first] = dict(cost=total,second=decision)
    first = min(buckets,key=lambda i:buckets[i]["cost"])
    adaptive = buckets[first]
    check(lower<=adaptive["cost"]<=totals[fixed],"lower bounds")
    return dict(pointwise=lower,fixed=fixed,minimum=totals[fixed],first=first,
                adapt=adaptive["cost"],table=adaptive["second"],
                table_bytes=1+4*len(adaptive["second"]))


def apply(groups,opts,rule,solution):
    prior = next(iter(opts))
    fixed = tuple(solution["fixed"])
    first = solution["first"]
    state = rule in STATE
    out = dict(prior=order_cost(opts[prior]),fixed=order_cost(opts[fixed]),adaptive=Counter())
    eager = Counter()
    for key,group in groups.items():
        a = out["adaptive"]
        rest = tuple(i for i in prior if i!=first)
        init = opts[(first,*rest)][key]
        if init["calls"]==1:
            a.update(init)
        else:
            meta = signature(group[first])
            a["seen" if meta in solution["table"] else "unseen"] += 1
            second = solution["table"].get(meta,rest[0])
            a.update(opts[first,second,3-first-second][key])
        eager["calls"] += 3
        eager["writes"] += sum(c.count for c in group)
        eager["dispatch"] += 3
        eager["metadata"] += 9
        eager["replies"] += 3
        if state:
            eager["query"] += 3
            eager["length"] += 12
            eager["delta"] += sum(len(c.delta) for c in group)
            eager["proxy"] += 96
    eager["exact_bytes"] = sum(eager[k] for k in ("dispatch","metadata","query","length","delta","replies"))
    eager["proxy_bytes"] = eager["exact_bytes"]-eager["length"]-eager["delta"]+eager["proxy"]
    out["eager"] = eager
    return out


def study(archive,d,engine,old,training,reverse,seals=None,scores=None):
    groups = cohort(archive,d,engine,training,reverse)
    options,fingerprint,audit = exhaustive(groups,old)
    key = "train" if training else "held"
    check(len(groups)==old["stats"][key]["counts"]["groups"],"group size")
    out = dict(audit=audit,groups=len(groups),choices=fingerprint,rules={})
    if not training:
        check(fingerprint==old["outputs"],"earlier held fingerprint")
    for rule,opts in options.items():
        solution = fit(groups,opts)
        check(apply(groups,opts,rule,solution)["adaptive"]["calls"]==solution["adapt"],"routing table")
        row = out["rules"][rule] = dict(optimum=solution)
        row["orders"] = {"".join(map(str,o)):order_cost(x)["calls"] for o,x in opts.items()}
        if not training:
            trained = seals["rules"][rule]["optimum"]
            row["deployed"] = apply(groups,opts,rule,trained)
            gain = scores[rule]-scores["prior"]
            row["success"] = scores[rule]
            row["gain"] = gain
            row["ceilings"] = {}
            for name,item in row["deployed"].items():
                extra = item["calls"]-len(groups)
                row["ceilings"][name] = dict(extra=extra,
                    call=F(gain,extra) if extra else None,byte=F(gain,item["exact_bytes"]))
    return out
