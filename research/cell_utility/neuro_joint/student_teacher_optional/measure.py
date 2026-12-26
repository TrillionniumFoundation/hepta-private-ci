"""Finite policy frontiers at equal bit prices. No generated sample, external service or write."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from . import graph as z,rules

check,p = z.check,z.p
HERE = Path(__file__).parent
PRICES = tuple(map(F,("0","0.001","0.002","0.005","0.01","0.02","0.05","0.10","0.25","0.50")))
MAIN = F(1,100)
SOURCES = ("PLAN.md","graph.py","rules.py","measure.py","test_graph.py",
           "../student_teacher_posterior/results.json")


def verify_inputs():
    report = json.loads((HERE/SOURCES[-1]).read_bytes())
    for name,digest in report["files"].items():
        check(sha256((HERE.parent/"student_teacher_posterior"/name).read_bytes()).hexdigest()==digest)
    return report["results"]


def optimum(worlds,dag,cap,channel,price):
    result,actions = z.solve(dag,cap,channel,price)
    value,audited = z.verify(dag,cap,channel,price,actions)
    outcome,visits = z.replay(worlds,cap,channel,price,actions.__getitem__)
    check(result==outcome and value==result.value(price))
    return dict(**result.report(price),triggers=visits,states=len(actions),actions=audited)


def threshold(worlds,dag,cap,channel,baseline):
    fee = F(0)
    steps = []
    while True:
        row = optimum(worlds,dag,cap,channel,fee)
        gap = F(row["net"])-baseline
        bits = F(row["query"])+F(row["items"])
        steps.append(dict(price=str(fee),net=row["net"],bits=str(bits)))
        check(gap>=0)
        if not gap:
            return dict(fixed=steps[min(1,len(steps)-1)]["price"],reoptimized=str(fee),path=steps)
        check(bits>0)
        fee += gap/bits


def compare(worlds,dag,cap,previous):
    baseline = F(previous["controls"]["base"]["net"])
    stored = {k:z.prior.tree(worlds,k,cap) for k in p.CHANNELS}
    result,thresholds = {},{}
    for fee in PRICES:
        optional,mandatory,reference = {},{},{}
        for channel in p.CHANNELS:
            row = optimum(worlds,dag,cap,channel,fee)
            purchased_all,_ = z.prior.solve(stored[channel],channel,fee)
            all_value = purchased_all.payoff(channel,fee)/p.TOTAL
            upper = F(previous["controls"][channel]["net"])
            check(upper>=F(row["net"])>=max(baseline,all_value))
            if not fee:
                check(F(row["net"])==all_value==upper)
            optional[channel] = row
            mandatory[channel] = purchased_all.report(channel,fee)
        highest = F(optional["both"]["net"])
        check(all(F(v["net"])<=highest for v in optional.values()))
        for name in rules.NAMES:
            def decide(state):
                return rules.choose(state,cap,name,fee)
            values,calls = z.replay(worlds,cap,"both",fee,decide)
            if name=="fixed":
                check(values.value(fee)==F(previous["table"]["fixed"]["net"]))
            check(values.value(fee)<=highest)
            reference[name] = dict(**values.report(fee),triggers=calls)
        strongest = max(F(v["net"]) for v in reference.values())
        best_mandatory = max(F(v["net"]) for v in mandatory.values())
        gaps = dict(rule=str(highest-strongest),full=str(highest-best_mandatory),base=str(highest-baseline))
        result[str(fee)] = dict(optional=optional,mandatory=mandatory,rules=reference,gaps=gaps,
                                strict=all(F(v)>0 for v in gaps.values()))
    for channel in ("query","item","both"):
        thresholds[channel] = threshold(worlds,dag,cap,channel,baseline)
    return dict(prices=result,thresholds=thresholds)


def run():
    prior = verify_inputs()
    worlds = p.build()
    dag = z.construct(worlds)
    cases = {str(cap):compare(worlds,dag,cap,prior[str(cap)]) for cap in (1,2,3)}
    return dict(files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in SOURCES},
                nodes=len(dag[0]),roots=len(dag[1]),budget=3,price=str(MAIN),results=cases,
                strict=cases["3"]["prices"][str(MAIN)]["strict"])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
