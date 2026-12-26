"""Teacher subset controls with equal authorized owner strata and a separate equal-count budget."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from ..student_teacher_lift import act as a
from ..student_teacher_liftfresh import public as public
from prefix import root

t,g,check=a.t,a.g,a.check
HERE=Path(__file__).parent
SALT="telecom-queries-authorized-v1"
DOMAINS=("retail","air")
TEACHERS=tuple(g.SOURCES)
QUOTA={"retail":60,"air":12}
MASKS=tuple(range(1,8))


def members(mask):
    check(mask in MASKS)
    return tuple(j for j in range(3) if mask&(1<<j))


def material(repo):
    reference=json.loads((a.HERE/"lock.json").read_bytes())
    check(t.identity()==reference["files"] and a.identity()==json.loads((a.HERE/"actions.json").read_bytes())["files"])
    env=g.environment(repo)
    _,retail,_=t.b.material(repo)
    air,census=t.training(repo,env)
    models,_=t.fit(retail,air)
    check(reference["census"]==census and reference["heads"]=={k:root(w) for k,w in models.items()})
    check(len(retail)==275 and len(air)==60)
    return dict(retail=retail,air=air)


def match(domain,records):
    # Retain the original per-teacher record order inside each authorized owner.
    owners=defaultdict(lambda:[[],[],[]])
    for ep in records:
        owners[ep.owner][ep.source].append(ep)
    grouped=[]
    for owner,rows in owners.items():
        for j,triple in enumerate(zip(*rows)):
            check(all(v.source==i and v.owner==owner for i,v in enumerate(triple)))
            check(len({(len(x.steps),len(x.steps[0].mentions)) for x in triple})==1)
            grouped.append(((j,root([SALT,domain,owner])),triple))
    grouped.sort(key=lambda p:p[0])
    limit=len(grouped)//6*6
    check(limit>=6)
    kept=[triple for _,triple in grouped[:limit]]
    comparison={}
    for x,y in combinations(range(3),2):
        comparison[f"{x}/{y}"]=dict(
            different_prefix=sum(t[x].steps!=t[y].steps for t in kept),
            different_slot_label=sum(t[x].target!=t[y].target for t in kept),
            different_cardinality=sum(len(t[x].target)!=len(t[y].target) for t in kept))
    return kept,dict(groups=len(grouped),used=limit,accounts=len({v[0].owner for v in kept}),
                     original=t.details(records),differences=comparison,order_digest=root(
                         [(i,j) for (i,j),_ in grouped[:limit]]))


def partition(grouped,mask,phase):
    active=members(mask)
    check(0<=phase<len(active))
    rows=[group[active[(i+phase)%len(active)]] for i,group in enumerate(grouped)]
    check(all(sum(ep.source==j for ep in rows)==len(rows)//len(active) for j in active))
    return rows


def quota(domain,records,mask):
    active=members(mask)
    output=[]
    for teacher in active:
        examples=sorted((root([SALT,"prefix",domain,i]),i) for i,v in enumerate(records)
                        if v.source==teacher)
        k=QUOTA[domain]//len(active)
        check(len(examples)>=k)
        output.extend(records[i] for _,i in examples[:k])
    check(len(output)==QUOTA[domain])
    return output


def slices(source):
    groups={}
    cases={}
    info={}
    for domain in DOMAINS:
        groups[domain],info[domain]=match(domain,source[domain])
    for mask in MASKS:
        eligible=members(mask)
        for phase in range(len(eligible)):
            cases[f"paired_{mask}_{phase}"]={d:partition(groups[d],mask,phase) for d in DOMAINS}
        cases[f"fixed_{mask}"]={d:quota(d,source[d],mask) for d in DOMAINS}
        cases[f"every_{mask}"]={d:[z for z in source[d] if z.source in eligible] for d in DOMAINS}
    cases["matched_all"]={d:[ep for group in groups[d] for ep in group] for d in DOMAINS}
    for d in DOMAINS:
        cases[d+"_only"]={d:source[d]}
    cases["empty"]={}
    check(len(cases)==30)
    return cases,info


def owner_signature(rows):
    return Counter((entry.owner,len(entry.steps[0].mentions),len(entry.steps)) for entry in rows)


def signature(stats):
    return root([z.tolist() for z in stats])


def train(source):
    cases,info=slices(source)
    models={}
    receipt={}
    edits=0
    equal={}
    for tag,parts in cases.items():
        by_teacher=[]
        rows=[ep for data in parts.values() for ep in data]
        full=t.moments(rows)
        cold=t.head(full)
        rebuilt=t.zero()
        receipt[tag]=dict(domains={d:t.details(v) for d,v in parts.items()},lessons=len(rows),
                          model=root(cold),moment=signature(full))
        for j in range(3):
            chunk=[ep for ep in rows if ep.source==j]
            if not chunk:
                continue
            delta=t.moments(chunk)
            rebuilt=t.step(rebuilt,delta)
            by_teacher.append((j,delta))
        check(t.same(full,rebuilt) and t.head(rebuilt)==cold)
        for j,delta in by_teacher:
            withdrawn=t.step(rebuilt,delta,-1)
            direct=t.moments([ep for ep in rows if ep.source!=j])
            check(t.same(withdrawn,direct) and t.head(withdrawn)==t.head(direct))
            check(t.same(t.step(withdrawn,delta),full))
            edits+=1
        if tag.startswith("paired_"):
            for d,part in parts.items():
                stats=owner_signature(part),receipt[tag]["domains"][d]["pairs"]
                check(equal.setdefault(d,stats)==stats)
        models[tag]=cold
    return models,dict(teaching=info,models=receipt,update_remove_restore=edits,teachers=TEACHERS)


def identity():
    files=("__init__.py","PLAN.md","train.py","test_train.py","../student_teacher_lift/lock.json",
           "../student_teacher_lift/actions.json")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def run(repo):
    now=a.tick()
    source=material(repo)
    timing=dict(authorized=a.elapsed(now))
    stamp=a.tick()
    models,receipt=train(source)
    timing["fit"]=a.elapsed(stamp)
    timing["total"]=a.elapsed(now)
    return models,dict(files=identity(),**receipt),timing


if __name__=="__main__":
    _,receipt,timing=run(Path(sys.argv[2]))
    public.emit(receipt,timing,Path(sys.argv[1]))
