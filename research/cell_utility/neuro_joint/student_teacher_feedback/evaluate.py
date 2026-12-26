"""Post-lock population scorer. Only the evaluator knows the three probability laws."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json

from . import train as t

check,c = t.check,t.c
z,p = c.z,c.z.p
AMBIGUOUS = {"color","blind"}
COLUMNS = ("net","correct","reads","query","items","unclear")
HORIZONS = (2048,65536)


def population(reference,name):
    rate,size = t.s.CASES[name]
    if not size:
        check(rate==8)
        return reference
    # Direct product over item combinations for a non-anchor order with a fixed number of goods.
    counts = Counter()
    for values in product(range(12),repeat=size):
        event = int(any(v<3 for v in values)),int(any(v%3==0 for v in values)),int(0 in values)
        counts[event] += p.DEN//12**size
    check(sum(counts.values())==p.DEN)
    shifted = {}
    for x,w in reference.items():
        if x.kind=="color":
            anchor = x.truth.bit_length()-1
            w = F(rate,8)
            for j,row in enumerate(x.observed):
                if j!=anchor:
                    w *= counts[row[4:]]
        elif x.kind=="blind":
            w *= F(16-rate,8)
        if w:
            shifted[x] = w
    check(sum(shifted.values())==p.TOTAL)
    check(sum(w for x,w in shifted.items() if x.kind=="color")==F(rate,40)*p.TOTAL)
    return shifted


def exact(rows,actors):
    dag = z.construct(rows)
    oracle,policy = z.solve(dag,c.CAP,"both",c.FEE)
    value,_ = z.verify(dag,c.CAP,"both",c.FEE,policy)
    check(oracle.value(c.FEE)==value)
    inputs = {x:w for x,w in rows.items() if x.kind in AMBIGUOUS}
    check(sum(inputs.values())*5==2*p.TOTAL)
    def evaluate(rule):
        overall,_ = z.replay(rows,c.CAP,"both",c.FEE,rule)
        subset,_ = z.replay(inputs,c.CAP,"both",c.FEE,rule)
        check(overall.value(c.FEE)<=value)
        return dict(overall.report(c.FEE),unclear=str(subset.value(c.FEE)*F(5,2)))
    best = evaluate(policy.__getitem__)
    check(best["net"]==str(value))
    scores = {}
    for index in sorted(actors):
        code = c.POLICIES[index]
        scores[str(index)] = evaluate(lambda state:c.choose(state,code))
    return best,scores


def mean(entries):
    return sum(entries,F(0))/len(entries)


def aggregate(selected,scores,upper,top):
    table = [scores[str(i)] for i in selected]
    means = {k:mean([F(v[k]) for v in table]) for k in COLUMNS}
    nets = [F(row["net"]) for row in table]
    gap = F(upper["net"])-means["net"]
    check(gap>=0)
    return dict(means={k:str(v) for k,v in means.items()},gap=str(gap),distinct=len(set(selected)),
                high=str(max(nets)),low=str(min(nets)),over_rule=str(means["net"]-top),
                matches=sum(v==top for v in nets),lower=sum(v<top for v in nets),
                recovered=bool(gap<=F(1,1000) and means["net"]>=top))


def accounting(records,reference,ref_net,scores,category):
    details = [r[str(t.STEPS[-1])] for r in records]
    totals = Counter()
    ref_total = 0
    for record in details:
        totals.update(record[category])
        ref_total += record["paired_controls"][reference]
    n = len(records)
    shortfall = F(ref_total-totals["points"],100*n)
    gain = mean([F(scores[str(r["empirical"])]["unclear"]) for r in details])-ref_net
    payback = 0 if shortfall<0 else None if gain<=0 else int(shortfall//gain)+1
    return dict(totals=totals,reference=reference,reference_points=ref_total,
                probe_loss=str(shortfall),future_gain=str(gain),strict_payback=payback,
                cumulative={str(k):str(k*gain-shortfall) for k in HORIZONS})


def condition(worlds,records):
    ids = range(len(c.FAMILY),len(c.POLICIES))
    actors = set(ids)|{r["empirical"] for stream in records for r in stream.values()}
    upper,scores = exact(worlds,actors)
    strongest = max(F(scores[str(i)]["net"]) for i in ids)
    ref = max(ids,key=lambda i:F(scores[str(i)]["unclear"]))
    checkpoints = {}
    for step in t.STEPS:
        checkpoint = [r[str(step)] for r in records]
        checkpoints[str(step)] = {name:aggregate([r[name] for r in checkpoint],scores,upper,strongest)
                                  for name in ("empirical","control")}
    billing = {k:accounting(records,c.POLICIES[ref],F(scores[str(ref)]["unclear"]),scores,k)
               for k in ("probe","all_bits")}
    return dict(checkpoints=checkpoints,oracle=upper,scores=scores,strongest=str(strongest),
                billing=billing,recovered=checkpoints[str(t.STEPS[-1])]["empirical"]["recovered"])


def run():
    training = (t.HERE/"selection.json").read_bytes()
    content = json.loads(training)
    check(content==t.sealed())
    old = p.build()
    results = {name:condition(population(old,name),streams) for name,streams in content["trials"].items()}
    previous = json.loads((t.HERE/"../student_teacher_optional/results.json").read_bytes())
    prior = previous["results"]["3"]["prices"]["1/100"]
    check(results["original"]["oracle"]["net"]==prior["optional"]["both"]["net"])
    for i,key in enumerate(c.CONTROL,len(c.FAMILY)):
        check(results["original"]["scores"][str(i)]["net"]==prior["rules"][key]["net"])
    return dict(training=sha256(training).hexdigest(),results=results,
                recovered=all(v["recovered"] for v in results.values()))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
