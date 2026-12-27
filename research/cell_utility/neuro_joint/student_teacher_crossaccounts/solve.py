"""Optimize archive-level empirical ceilings without fitting a new predictor."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..student_teacher_crossgatehistory import score as prior
from . import lp

check,h,HERE = lp.check,prior.h,Path(__file__).parent
FILES = ("PLAN.md","lp.py","solve.py","test_lp.py")
DOMAINS = ("airline","retail")
TYPES = ("H","R","L")


def fingerprint(items):
    return sha256(json.dumps(items,default=str,separators=(",",":")).encode()).hexdigest()


def weights(n):
    return [F(1,n)]*n


def solve(matrix,mixture,distribution):
    out = lp.audit(matrix,distribution,mixture)
    return dict(**out,coefficients=fingerprint(matrix))


def domain(d,episodes,old):
    counts = Counter()
    seen = {label:defaultdict(Counter) for label in TYPES}
    codes = {}
    for _,name,sessions in episodes:
        for series in sessions:
            for item in series:
                x = item.context
                counts[name] += 1
                for label,key in zip(TYPES,(x.history,x.roles,x.local),strict=True):
                    seen[label][key][name] += 4 if item.truth>=2 else -1
                codes[x.history] = item.prediction
    n = len(counts)
    law = weights(n)
    tables = {k:sorted([F(values[j][u],t) for j in sorted(values)] for u,t in counts.items())
              for k,values in seen.items()}
    groups = prior.info.partition(d)
    keys = sorted(codes)
    menu = {}
    for name,ids in sorted(groups.items()):
        for cutoff,gate in enumerate(prior.r.RULES,1):
            rate = [F(sum(codes[k][i]>=cutoff for i in ids),len(ids)) for k in keys]
            column = [lp.dot(utility,rate) for utility in tables["H"]]
            check(round(float(lp.dot(law,column)),10)==old["policies"][name][gate]["saving"])
            menu[name,gate] = column
    frozen = sorted(map(list,zip(*menu.values(),strict=True)))
    check(len(frozen[0])==80)
    bound = {k:solve(matrix,False,law) for k,matrix in tables.items()}
    bound["menu"] = solve(frozen,True,law)
    for attribute in ("unrestricted","mean"):
        levels = [bound[k][attribute] for k in ("menu",*TYPES)]
        check(levels==sorted(levels))
    tv = lp.sensitivity(menu["1/three","local"])
    return dict(bounds=bound,shock=tv),frozen


def run(repo):
    projected,clocks,episodes = prior.act.run(repo)
    actions = (prior.HERE/"actions.json").read_bytes()
    results = (prior.HERE/"results.json").read_bytes()
    check(projected==json.loads(actions))
    tick = h.now()
    locked = json.loads(results)["domains"]
    source = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    source.update(actions=sha256(actions).hexdigest(),results=sha256(results).hexdigest())
    cases,mix,law = {},[],[]
    for d in DOMAINS:
        result,part = domain(d,episodes[d],locked[d])
        cases[d] = result
        mix.extend(part)
        law.extend([F(1,2*len(part))]*len(part))
    joint = solve(mix,True,law)
    check(joint["mean"]<=sum(x["bounds"]["menu"]["mean"] for x in cases.values())/2)
    return dict(source=source,domains=cases,combined=joint),dict(replay=clocks,solve=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    out,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(out,sort_keys=True,default=str,indent=2))
