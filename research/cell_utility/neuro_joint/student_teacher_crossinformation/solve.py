"""Unrestricted score maps, with matched observations for controls and candidates."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..student_teacher_crossfrontier import mass as prior
from . import line as l

s,check,h = prior.s,prior.check,prior.h
HERE = Path(__file__).parent
NAMES,MIX,CONTROLS = prior.BASIS,prior.MIX,prior.CONTROLS
KEYS = ("E","P","D","X")
FILES = ("PLAN.md","line.py","solve.py","test_line.py")


def partition(domain):
    groups = defaultdict(list)
    for n,(_,mask,t) in enumerate(s.t.ORDERS):
        k = s.t.level(domain,mask)
        label = s.LABELS[int(t[0])] if len(set(t))==1 else "three"
        groups[f"{k}/{label}"].append(n)
    check(set(groups)==set(NAMES))
    return groups


def measure(cells,indices):
    pos,neg = [Counter() for _ in KEYS],[Counter() for _ in KEYS]
    for code,(rows,_,mass,_,_) in cells.items():
        joint = Counter((rows[j][0][0],rows[j][1][0]) for j in indices)
        for (b,hp),n in joint.items():
            frequency = F(n,len(indices))
            a = frequency*mass[2]
            b0 = frequency*(mass[0]+mass[1])
            for i,key in enumerate((hp[2],hp,(b,hp),(code,b,hp))):
                pos[i][key] += a
                neg[i][key] += b0
    return {label:[(p,neg[j][k]) for k,p in pos[j].items()] for j,label in enumerate(KEYS)}


def statistics(terms):
    check(sum(a+b for a,b in terms)==1)
    return dict(entries=len(terms),overlap=sum(a>0 and b>0 for a,b in terms),
           covered_positive=sum((a for a,b in terms if b>0),F(0)),
           inactive_positive=sum((a for a,b in terms if 4*a<=b),F(0)),
           useful=sum(4*a>b for a,b in terms),
           saving=sum((max(F(0),4*a-b) for a,b in terms),F(0)),
           digest=prior.identity(sorted(terms)))


def domain(name,episodes,reference):
    _,cells = s.data(episodes)
    raw = [(rates[2],rates[0]+rates[1]) for _,_,rates,_,_ in cells.values()]
    control = statistics(raw)
    stats = {}
    segments = defaultdict(dict)
    per_method = {}
    for key,ids in partition(name).items():
        rates = measure(cells,ids)
        stats[key] = {tag:statistics(values) for tag,values in rates.items()}
        for tag,pairs in rates.items():
            segments[tag][key] = list(l.options(key,pairs))
        bounds = [stats[key][k]["saving"] for k in KEYS]
        d = prior.DOMAINS.index(name)
        check(bounds[0]==F(reference[key][d]["score_only"]))
        check(bounds==sorted(bounds) and bounds[-1]==control["saving"])
        # Splitting any original state by an independent model index preserves
        # all breakpoints and weights, not just the zero-price sum.
        check(segments["X"][key]==list(l.options(key,raw)))
    for tag,parts in segments.items():
        base = l.envelope(v for k in CONTROLS for v in parts[k])
        lines = {k:l.envelope(parts[k]) for k in MIX}
        lines["either"] = l.envelope(v for k in MIX for v in parts[k])
        comparisons = {label:l.intervals(curve,base) for label,curve in lines.items()}
        per_method[tag] = dict(control_knots=len(base),control=base[0][3],
                               best=base[0][1],compare=comparisons)
    return dict(index=stats,raw_H=control,prices=per_method)


def run(repo):
    raw,clock,episodes,_ = s.a.run(repo)
    locked = (s.HERE/"actions.json").read_bytes()
    verify = (prior.HERE/"results.json").read_bytes()
    check(json.loads(locked)==raw)
    start = h.now()
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    files.update(actions=sha256(locked).hexdigest(),prior=sha256(verify).hexdigest())
    base = json.loads(verify)["bounds"]["0"]
    data = {k:domain(k,episodes[k],base) for k in prior.DOMAINS}
    joint = {}
    for tag in KEYS:
        joint[tag] = {}
        for k in (*MIX,"either"):
            portions = [data[d]["prices"][tag]["compare"][k]["positive"] for d in prior.DOMAINS]
            joint[tag][k] = l.common(*portions)
    result = dict(files=files,domains=data,intersection=joint)
    return result,dict(replay=clock,solve=h.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,separators=(",",":"),default=str))
