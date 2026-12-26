"""Audit the strongest fixed and two adaptive alternatives locally on the same event tapes."""
from collections import Counter
import json
from pathlib import Path
from struct import Struct
import sys

from . import live as l

check,a,x,t = l.check,l.a,l.x,l.t
FILES = ("solo.py","test_solo.py","live.py","agent.py","../student_teacher_predictable/results.json")
LOCAL = ("fixed_244",a.r.LOCAL,a.r.STEP)
WORD = Struct("<q")


def identity():
    return {name:x.digest((l.HERE/name).read_bytes()) for name in FILES}


def execute(method,raw):
    check(method in LOCAL and len(raw)==a.P*a.N)
    fixed = method==LOCAL[0]
    span = a.B if method==a.r.LOCAL else 1
    decisions,totals,first = bytearray(),bytearray(),[]
    all_steps,first_after = [0]*a.K,[0]*a.K
    selected = x.RATES.index(244)
    for off in range(0,len(raw),a.N):
        h = [0]*5
        score = when = 0
        for pos in range(a.N):
            if not fixed and pos%span==0:
                selected = a.best(h)
            decisions.append(selected)
            symbol = a.ALPHABET.index(raw[off+pos])
            score += a.WEIGHT[selected][symbol]
            if not fixed:
                h[symbol] += 1
            if not when and score>x.TARGET:
                when = pos+1
            totals.extend(WORD.pack(score))
            all_steps[selected] += 1
            if pos==a.B:
                first_after[selected] += 1
        first.append(when)
    return dict(first=first,first_after=first_after,all_steps=all_steps,choices=x.digest(decisions),scores=x.digest(totals))


def run():
    files = identity()
    trial,seed = t.seed()
    selected = json.loads((t.HERE/"selection.json").read_bytes())
    check(t.identity()==selected["files"] and seed==selected["seed"])
    report = json.loads((t.HERE/"results.json").read_bytes())
    check(all(group["best_fixed"]==LOCAL[0] for group in report["classes"].values()))
    stamp = x.source.timestamp()
    verified,table = x.source.cert.build()
    check(json.loads(json.dumps(verified))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
    source = x.source.interval(stamp,x.source.timestamp())
    cost = {key:Counter() for key in LOCAL}
    passed = Counter()
    for name in t.CONDITIONS:
        for index,session in enumerate(selected["panels"][name]):
            raw,_,_ = l.inputs(trial,name,index,table)
            prior = session["selected"]
            check(prior["input"]==x.digest(raw))
            for key in LOCAL:
                stamp = x.source.timestamp()
                result = execute(key,raw)
                cost[key].update(x.source.interval(stamp,x.source.timestamp()))
                check(prior["records"][key]==result)
                passed[key] += len(raw)
    check(files==identity())
    return dict(files=files,events=passed,peer_bytes=0,processes=1),dict(source=source,steps=cost)


if __name__=="__main__":
    data,elapsed = run()
    with Path(sys.argv[1]).open("x") as handle:
        print(json.dumps(elapsed,indent=2,sort_keys=True),file=handle)
    print(json.dumps(data,indent=2,sort_keys=True))
