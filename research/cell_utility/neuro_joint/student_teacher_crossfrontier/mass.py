"""Rebuild the locked H estimate distribution for the already exposed cases."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from ..student_teacher_crossreplace import score as s

check,h = s.check,s.h
DOMAINS = ("airline","retail")
MIX = ("1/three","2/three")
CONTROLS = s.CONTROLS[1:]
BASIS = MIX+CONTROLS
HERE = Path(__file__).parent


def identity(rows):
    return sha256(json.dumps(rows,default=str,separators=(",",":")).encode()).hexdigest()


def dist(domain,traces,locked):
    _,cells = s.data(traces)
    sets = defaultdict(list)
    for i,(_,mask,t) in enumerate(s.t.ORDERS):
        label = s.LABELS[int(t[0])] if len(set(t))==1 else "three"
        sets[f"{s.t.level(domain,mask)}/{label}"].append(i)
    check(set(sets)==set(BASIS))
    result = {}
    for name,positions in sets.items():
        pos,neg = Counter(),Counter()
        for values,_,rates,_,_ in cells.values():
            multiplicity = Counter(values[i][1][0][2] for i in positions)
            for q,n in multiplicity.items():
                check(F(0)<q<F(1))
                factor = F(n,len(positions))
                pos[q] += factor*rates[2]
                neg[q] += factor*(rates[0]+rates[1])
        result[name] = [(q,pos[q],neg[q]) for q in sorted(pos,reverse=True)]
        check(sum(pos.values())+sum(neg.values())==1)
        a = sum((x for q,x,y in result[name] if 5*q>=1),F(0))
        b = sum((y for q,x,y in result[name] if 5*q>=1),F(0))
        table = locked["comparison"]["H"][name]
        for key,value in (("alerts",a+b),("cost",4*(sum(pos.values())-a)+b),("saving",4*a-b)):
            check(round(float(value),10)==table[key])
    return result


def rebuild(repo):
    raw,clock,episodes,_ = s.a.run(repo)
    inputs = {k:(s.HERE/(k+".json")).read_bytes() for k in ("models","actions","results")}
    check(json.loads(inputs["actions"])==raw)
    old = json.loads(inputs["results"])["domains"]
    tick = h.now()
    tables = [dist(d,episodes[d],old[d]) for d in DOMAINS]
    audit = dict(locks={k:sha256(v).hexdigest() for k,v in inputs.items()},
                 sizes=[{k:len(table[k]) for k in BASIS} for table in tables],
                 mass=identity([table[k] for table in tables for k in BASIS]))
    return tables,audit,dict(replay=clock,mass=h.elapsed(tick))


def curves(tables):
    all_lines = {}
    fixed = {}
    for name in BASIS:
        increments = defaultdict(lambda:[F(0)]*4)
        for i,table in enumerate(tables):
            for q,a,b in table[name]:
                increments[q][2*i:2*i+2] = [4*a-b,a+b]
        z = [F(0)]*4
        lines = [(F(1),tuple(z))]
        for q,delta in sorted(increments.items(),reverse=True):
            z = [v+w for v,w in zip(z,delta,strict=True)]
            lines.append((q,tuple(z)))
        all_lines[name] = lines
        fixed[name] = min((p for p in lines if p[0]>=F(1,5)),key=lambda p:p[0])[1]
    return all_lines,fixed
