"""Exact public-law prefix tables. Never uses a sampled seed or a previous activity panel."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from ..student_teacher_crosslaw import exact as e
from . import policy as p
from . import costs as c

HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","policy.py","run.py","costs.py","test_policy.py",
       "../student_teacher_crosscell/generator.py","../student_teacher_crosscell/policy.py",
       "../student_teacher_crosscell/judge.py","../student_teacher_crosslaw/exact.py")
check=p.check


def emissions():
    for case,volume in e.appointments():
        for theta in p.SLOTS:
            text=case.text.split()
            if text[0] in ("cancel","return"):
                text[0]=p.ALIASES[theta^int(text[0]=="return")]
            surface=" ".join(text)
            source=e.src.Reader(case,surface)
            roster=source.roster()
            seen=tuple(source.detail(k) for k in range(3))
            actions=tuple(p.choose(surface,roster,seen,state) for state in p.ORIENTATIONS)
            ref=p.quantity(surface,roster,seen)
            # Oracle uses known direction. These two values are evaluator-only.
            real=e.view.grammar(case.text,roster,seen)
            targets=e.judge.outcomes(case)
            yield theta,(surface,roster,seen),actions+(ref,real),targets,volume


def mass():
    tables=[defaultdict(lambda:[[0]*8,[0]*8]) for _ in range(4)]
    successes=[Counter(),Counter()]
    policies={}
    for theta,(text,roster,items),choices,labels,volume in emissions():
        unit=volume*60//len(labels)
        check(unit*len(labels)==60*volume)
        for i in range(4):
            target=tables[i][text,roster,items[:i]][theta]
            for j in labels:
                target[j]+=unit
        # Exclude the oracle when checking identical visible inputs.
        check(policies.setdefault((text,roster,items),choices[:-1])==choices[:-1])
        for key,a in zip(("none","map0","map1","quantity","oracle"),choices,strict=True):
            successes[theta][key]+=unit*int(a in labels)
    scale=sum(sum(w[0]) for w in tables[0].values())
    for tab in tables:
        check(all(sum(sum(w[th]) for w in tab.values())==scale for th in p.SLOTS))
    results=[]
    for theta,v in enumerate(successes):
        row={k:F(v[k],scale) for k in v}
        check(row["map"+str(theta)]==row["oracle"])
        results.append(row)
    return tables,results,scale


def prefixes(tables,scale,depth):
    rows=tables[depth]
    odds=Counter()
    disjoint=direct=total=same=diff=0
    for (text,roster,seen),(l,r) in rows.items():
        a,b=sum(l),sum(r)
        total+=max(x+y for x,y in zip(l[:7],r[:7],strict=True))
        ratio="infinity" if not b else str(F(a,b))
        odds[ratio]+=a+b
        path=p.profile(text,seen)
        decision=p.proof(path)
        implied=0 if not b else 1 if not a else p.UNKNOWN
        check(decision==implied)
        if p.proof(path,True)!=p.UNKNOWN:
            check(decision==p.proof(path,True))
            direct+=a+b
        disjoint+=(a+b)*int(not (a and b))
        same+=(a+b)*int(a==b)
        diff+=min(a,b)
        if depth==3:
            check(not a or not b or a==b)
            best=max(x+y for x,y in zip(l[:7],r[:7],strict=True))
            chosen=p.choose(text,roster,seen,p.UNKNOWN)
            check(l[chosen]+r[chosen]==best)
    return dict(visible=len(rows),certain=F(disjoint,2*scale),direct=F(direct,2*scale),
        identical=F(same,2*scale),direction_error=F(diff,2*scale),
        ratios={k:F(v,2*scale) for k,v in odds.items()},
        **(dict(unknown_direction_opt=F(total,2*scale)) if depth==3 else {}))


def active(tables,scale):
    # Conditional on each eligible text and roster, the policy may choose each new detail.
    parents=[defaultdict(list) for _ in range(3)]
    weights={}
    for depth,nodes in enumerate(tables):
        for (text,roster,items),sides in nodes.items():
            if text.split()[0] not in p.ALIASES:
                continue
            key=(text,roster,items)
            weights[key]=tuple(map(sum,sides))
            if items:
                parents[depth-1][text,roster,items[:-1]].append(key)
    roots=list(parents[0])
    check(sum(sum(weights[key]) for key in roots)*2==scale)
    def branch(state,theta,proof_mode):
        v=weights[state]
        return v[theta] if proof_mode=="informed" else sum(v)
    result={}
    # "informed" minimizes cost minus 9 times evidence probability, even if told theta.
    # "symmetric" uses a continuation potential at the start of the next episode.
    for mode,theta in (("informed",0),("informed",1),("symmetric",None)):
        values={}
        options=Counter()
        for state in sorted(weights,key=lambda x:-len(x[2])):
            w=branch(state,theta,mode)
            if not w:
                continue
            d=len(state[2])
            a,b=weights[state]
            done=min(a,b)==0
            if done:
                values[state]=F(-9 if mode=="informed" else 0)
                continue
            stop=F(0) if mode=="informed" else (F(31,3) if a==b else F(9))
            if d==3:
                values[state]=stop
                continue
            children=parents[d][state]
            ew=sum(values.get(child,0)*branch(child,theta,mode) for child in children)
            pay=1+F(ew,w)
            options[str(d)+("/continue" if pay<stop else "/tie" if pay==stop else "/stop")]+=1
            values[state]=min(stop,pay)
        opening=[1+values[state] for state in roots]
        check(all(v==(0 if mode=="informed" else F(31,3)) for v in opening))
        result[mode+("" if theta is None else str(theta))]=dict(
            root_count=len(roots),minimum=min(opening),maximum=max(opening),actions=dict(options))
    return result


def charges(tables):
    result={}
    for direct in (False,True):
        for theta in p.SLOTS:
            records=Counter()
            commands=0
            for (text,_,seen),w in tables[3].items():
                path=p.profile(text,seen)
                if not path:
                    continue
                calls=3+int(p.follow(path[:2],direct))
                report=p.proof(path[:calls-1],direct)
                check(report in (p.UNKNOWN,theta) or not sum(w[theta]))
                check(report==p.proof(path,direct))
                commands+=sum(w[theta])
                records[calls,report!=p.UNKNOWN]+=sum(w[theta])
            rate=F(sum(v for (k,r),v in records.items() if r),commands)
            calls=F(sum(v*k for (k,r),v in records.items()),commands)
            result[("direct" if direct else "balanced")+str(theta)]=dict(
                chance=rate,calls=calls,until=calls/rate,
                by_call={str(k)+("_proof" if r else "_unresolved"):F(v,commands)
                         for (k,r),v in records.items()})
    return result


def run():
    begin=process_time_ns(),perf_counter_ns()
    source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    tables,results,scale=mass()
    stats=dict(files=source,scale=scale,success=results,
        prefixes=[prefixes(tables,scale,d) for d in range(4)],
        stopping=active(tables,scale),screen=charges(tables))
    stats.update(c.comparisons(stats))
    check(source=={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    times=dict(total=[process_time_ns()-begin[0],perf_counter_ns()-begin[1]])
    return stats,times


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,clock=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2,default=str))
