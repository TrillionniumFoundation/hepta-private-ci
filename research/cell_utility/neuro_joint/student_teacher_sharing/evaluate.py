"""Population scoring after the worker, aggregate and winner records have been locked."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json

from . import train as tr

d,check = tr.d,tr.check
old,t = tr.i.old,tr.t
LENGTHS = (2048,65536)
GROUPS = ("homogeneous","mixed","random")


def decode(encoded):
    policies = tuple(bytes.fromhex(encoded))
    check(len(policies)==d.COUNT and max(policies)<tr.n.ARMS)
    return policies


def mean(rows):
    return sum(rows,F(0))/len(rows)


def resolve(locked):
    raw = locked["choices"]
    actors = set(range(len(old.c.FAMILY),len(old.c.POLICIES)))
    for text in locked["local"].values():
        actors.update(decode(text))
    for mode in raw.values():
        for layer in mode.values():
            for text in layer.values():
                actors.update(decode(text))
    latent = tr.i.p.build()
    tables,reference = {},{}
    ids = range(len(old.c.FAMILY),len(old.c.POLICIES))
    for name in d.CONDITIONS:
        upper,scores = old.exact(old.population(latent,name),actors)
        table = {int(k):{v:F(row[v]) for v in ("net","unclear")} for k,row in scores.items()}
        tables[name] = table
        reference[name] = dict(known=upper["net"],fixed=max(ids,key=lambda k:table[k]["net"]),
                               unclear=max(ids,key=lambda k:table[k]["unclear"]))
    return tables,reference


def bills(reference):
    # Evaluate the same first k events with the best fixed rule for this law's ambiguous branch.
    selection = json.loads((t.HERE/"selection.json").read_bytes())["trials"]
    seed = t.parse((t.HERE/"seed.txt").read_bytes())
    baseline = {}
    for slot in tr.SLOTS:
        name,index = d.source(slot)
        code = old.c.POLICIES[reference[name]["unclear"]]
        total = 0
        for j,world in enumerate(t.s.stream(seed,name,index,2048),1):
            api = t.s.Device(world,False)
            state = api.start()
            while True:
                action = old.c.choose(state,code)
                if action>=0:
                    correct,_,bill = api.finish(action)
                    total += 100*correct-bill
                    break
                state = state.advance(action,api.call(action))
            if j in d.PREFIXES:
                baseline[slot,j] = total
                if j in t.STEPS:
                    check(total==selection[name][index][str(j)]["paired_controls"][code])
    return baseline


def ledger(locked,mode,size):
    n = tr.length(mode,size)
    totals = tuple(map(sum,zip(*locked["bills"][str(n)],strict=True)))
    return dict(per_device=n,per_policy=size*n,total=n*d.COUNT,groups=d.COUNT//size,
                correct=totals[0],reads=totals[1],bits=totals[2],points=totals[3])


def sheet(locked,tables,ref,expenses,mode,size,group):
    count = tr.length(mode,size)
    solo = decode(locked["local"]["2048"])
    own = decode(locked["local"][str(count)])
    comparison = locked["choices"][mode][str(size)]
    orders = tr.permutations()
    populations = {name:decode(text) for name,text in comparison.items()
                   if name==group or name.startswith(group+"_")}
    check(len(populations)==(16 if group=="random" else 1))
    columns = defaultdict(list)
    panels = defaultdict(list)
    for label,picks in populations.items():
        check(all(len({picks[s] for s in layer})==1 for layer in tr.groups(orders[label],size)))
        values = []
        for slot in tr.SLOTS:
            kind,_ = d.source(slot)
            table,marks = tables[kind],ref[kind]
            current,pure,local = table[picks[slot]],table[solo[slot]],table[own[slot]]
            net,utility = current["net"],current["unclear"]
            values.append(net)
            replayed = F(locked["bills"][str(count)][slot][-1],100)
            control = F(expenses[slot,count],100)
            full = F(locked["bills"]["2048"][slot][-1],100)
            row = dict(net=net,unclear=utility,vs_local=net-local["net"],vs_solo=net-pure["net"],
                       vs_fixed=net-table[marks["fixed"]]["net"],oracle_gap=F(marks["known"])-net,
                       probe_vs_fixed=replayed-control)
            for horizon in LENGTHS:
                # The first comparison counts k paid exploration events plus H future events.
                # The second has a common total window of 2048+H for all participants.
                gain = utility-table[marks["unclear"]]["unclear"]
                row[f"vs_fixed_{horizon}"] = replayed-control+horizon*gain
                row[f"vs_solo_{horizon}"] = replayed-full+(2048-count)*utility+horizon*(utility-pure["unclear"])
            columns["all"].append(row)
            columns[kind].append(row)
        panels["net"].append(mean(values))
    details = {}
    for kind,rows in columns.items():
        average = {key:str(mean([r[key] for r in rows])) for key in rows[0]}
        direction = {}
        for key in ("vs_local","vs_solo","vs_fixed"):
            direction[key] = dict(better=sum(r[key]>0 for r in rows),
                                  worse=sum(r[key]<0 for r in rows),equal=sum(not r[key] for r in rows))
        details[kind] = dict(mean=average,counts=direction,assignments=len(rows))
    return dict(layers=details,permutations=len(populations),
                min_net=str(min(panels["net"])),max_net=str(max(panels["net"])))


def run():
    raw = (tr.HERE/"selection.json").read_bytes()
    lock = json.loads(raw)
    check(lock["files"]==tr.identity() and lock["order_digest"]==tr.n.root(tr.permutations()))
    tables,ref = resolve(lock)
    fees = bills(ref)
    scores = {}
    for mode in tr.MODES:
        section = scores[mode] = {}
        for size in d.SIZES:
            rows = {group:sheet(lock,tables,ref,fees,mode,size,group) for group in GROUPS}
            section[str(size)] = dict(ledger=ledger(lock,mode,size),groups=rows)
    top = scores["fixed_group"]["16"]["groups"]["random"]["layers"]
    passed = F(top["all"]["mean"]["vs_solo"])>0 and all(F(top[k]["mean"]["vs_solo"])>=0 for k in d.CONDITIONS)
    return dict(training=sha256(raw).hexdigest(),scores=scores,reference=ref,passed=bool(passed),
                actors=len(tables["original"]),checks=len(fees))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
