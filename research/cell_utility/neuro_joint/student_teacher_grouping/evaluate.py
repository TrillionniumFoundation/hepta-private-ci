"""Integrate the already chosen allocations. Grouping never receives these population scores."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json

from ..student_teacher_sharing import evaluate as baseline
from . import train as t

d,m,check = t.d,t.m,t.check
MAIN = "request_48"
RANDOM = "request_0"


def mean(values):
    return sum(values,F(0))/len(values)


def population(lock):
    actions = {}
    for view,batches in lock["groups"].items():
        for tag,rows in batches.items():
            for index,row in enumerate(rows):
                actions[f"{view}/{tag}/{index}"] = bytes(t.choices(row)).hex()
    return baseline.resolve({"choices":{"blind":{"16":actions}},"local":lock["local"]})


def coherence(panel,kinds):
    clusters = bytes.fromhex(panel["members"])
    check(set(clusters)==set(range(3)) and len(clusters)==len(kinds)==48)
    counts = Counter(zip(clusters,kinds,strict=True))
    check(all(clusters.count(j)==16 for j in range(3)))
    return F(sum(n*(n-1) for n in counts.values()),48*15)


def evaluate(lock,view,tag,tables,anchors,old):
    section = lock["groups"][view]
    runs = section[tag]
    shuffled = [t.choices(x) for x in section[RANDOM]]
    short = bytes.fromhex(lock["local"][view])
    local = bytes.fromhex(lock["local"]["all"])
    kinds = [d.source(slot)[0] for slot in m.order_map()]
    samples = defaultdict(list)
    coherence_data,empirical,panel_nets = [],[],[]
    length = 128 if view=="all" else 64
    # For a single fixed allocation, pair against all sixteen initial permutations.
    for j in range(16):
        record = runs[j%len(runs)]
        chosen = t.choices(record)
        same = coherence(record,kinds)
        empirical.append(F(record["points"],length*48*100))
        coherence_data.append(same)
        nets = []
        for ticket,k in enumerate(kinds):
            data = tables[k]
            here = data[chosen[ticket]]
            random = data[shuffled[j][ticket]]
            mine = data[local[ticket]]
            gain = here["unclear"]-data[anchors[k]["unclear"]]["unclear"]
            info = dict(net=here["net"],unclear=here["unclear"],vs_random=here["net"]-random["net"],
                        vs_local=here["net"]-mine["net"],vs_fit_local=here["net"]-data[short[ticket]]["net"],
                        vs_rule=here["net"]-data[anchors[k]["fixed"]]["net"])
            for horizon in (2048,65536):
                # Same 128 billed probes in all assignments. Existing paired fixed-rule replay.
                initial = F(old[k]["mean"]["probe_vs_fixed"])
                info["fixed_"+str(horizon)] = initial+horizon*gain
                info["random_"+str(horizon)] = horizon*(here["unclear"]-random["unclear"])
            samples[k].append(info)
            samples["all"].append(info)
            nets.append(here["net"])
        panel_nets.append(mean(nets))
    summary = {}
    for kind,rows in samples.items():
        columns = {field:str(mean([v[field] for v in rows])) for field in rows[0]}
        counts = {}
        for measure in ("vs_random","vs_local"):
            counts[measure] = dict(better=sum(row[measure]>0 for row in rows),lower=sum(row[measure]<0 for row in rows),
                                   equal=sum(row[measure]==0 for row in rows))
        summary[kind] = dict(means=columns,counts=counts,assignments=len(rows))
    empirical_net = mean(empirical)
    return dict(layers=summary,initializations=len(runs),train=str(empirical_net),
                optimism=str(empirical_net-F(summary["all"]["means"]["unclear"])),
                pair_agreement=str(mean(coherence_data)),low=str(min(panel_nets)),high=str(max(panel_nets)))


def run():
    raw = (t.HERE/"selection.json").read_bytes()
    lock = json.loads(raw)
    check(lock["files"]==t.identity())
    earlier = (m.base.HERE/"results.json").read_bytes()
    prior = json.loads(earlier)
    check(prior["training"]==sha256((m.base.HERE/"selection.json").read_bytes()).hexdigest())
    old = prior["scores"]["per_128"]["16"]["groups"]["random"]["layers"]
    tables,anchors = population(lock)
    results = {view:{tag:evaluate(lock,view,tag,tables,anchors,old) for tag in section}
               for view,section in lock["groups"].items()}
    for kind,record in results["all"][RANDOM]["layers"].items():
        previous = old[kind]["mean"]
        check(record["means"]["net"]==previous["net"])
        check(all(record["means"]["fixed_"+str(h)]==previous["vs_fixed_"+str(h)] for h in (2048,65536)))
    primary = results["all"][MAIN]["layers"]
    passed = (F(primary["all"]["means"]["vs_random"])>0 and F(primary["all"]["means"]["vs_local"])>0
              and all(F(primary[k]["means"]["vs_random"])>=0 for k in d.CONDITIONS))
    return dict(training=sha256(raw).hexdigest(),reference=sha256(earlier).hexdigest(),results=results,
                actors=len(tables["original"]),passed=passed,main=MAIN)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
