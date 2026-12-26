"""Read only permitted old synthetic teachers, with a separate actual-vote path and frozen slots."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import resource
import struct
import subprocess
import sys
from time import process_time_ns,perf_counter_ns

from . import cell
from ..student_teacher_lines import train as matched
from ..student_teacher_objective import train as old
from prefix import root,task_root

g=old.g
check=cell.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","cell.py","train.py","test_train.py",
       "../student_teacher_objective/lock.json","../student_teacher_lines/lock.json",
       "../student_teacher_objective/gateway.py","../student_teacher_objective/train.py",
       "../student_teacher_lines/train.py","../../student/search/host.py","../../inputs.json")
NAMES=("gpt","claude","o4","mix0","mix1","mix2")


def now():
    other=resource.getrusage(resource.RUSAGE_CHILDREN)
    return process_time_ns(),perf_counter_ns(),round((other.ru_utime+other.ru_stime)*1e9)


def since(tick):
    return [m-n for m,n in zip(now(),tick,strict=True)]


def mask(text):
    words=g.host.words(text)
    return sum(1<<i for i,key in enumerate(cell.TERMS) if key in words)


def orientation(sample):
    items=sample.steps[-1].seen
    if not sample.target or max(sample.target)>=len(items):
        return 0
    selected=[items[j] for j in sample.target]
    if all(x.pending and not x.delivered for x in selected):
        return 1
    if all(x.delivered and not x.pending for x in selected):
        return -1
    return 0


def teaching(repo):
    # Repeat the pinned archive walk. The raw text is discarded immediately after masking.
    private,lessons,counts=old.material(repo)
    _,db,episodes,held=private
    stream=g.shadow.t.stream
    grant=json.loads((stream.HERE/"lock.json").read_bytes())
    # Reconstruct authorized owner lookup from the same inventory without retaining foreign labels.
    _,_,_,owners,test=g.host.load(repo)
    ids=sorted(set(owners.values()),key=lambda uid:root(["authorized-replay-1",uid]))
    allowed=stream.authorize(len(ids),"partial")
    check(root(ids)==grant["order"] and root(sorted(allowed))==grant["streams"]["partial"]["grant_digest"])
    check(len(allowed)==20 and held==test and len(lessons)==275)
    check(not set(ids).intersection(v.owner for v in test.values()))
    corpus={}
    census=Counter()
    for i,teacher in enumerate(g.host.SOURCES):
        for ep in episodes[teacher]:
            key=task_root("retail",ep["task_id"])
            if key not in owners:
                continue
            uid=owners[key]
            slot=ids.index(uid)
            if slot not in allowed or ep["reward_info"]["reward"]!=1:
                continue
            prefix,why=g.cut(ep["messages"],uid,db)
            if why!="ok":
                continue
            labels=g.demo_target(ep,prefix)
            if not labels or not labels<=set(prefix.roster):
                continue
            target=tuple(j for j,k in enumerate(g.ordered(prefix)) if k in labels)
            sample=lessons[len(corpus)]
            check((sample.source,sample.owner,sample.target)==(i,slot,target))
            check(sample.steps[-1].text==g.tags(prefix.text))
            direct=" ".join((m.get("content") or "").lower()
                       for m in ep["messages"][:prefix.end] if m["role"]=="user")
            check(direct==prefix.text)
            code=mask(direct)
            label=orientation(sample)
            corpus[id(sample)]=(code,label)
            census["outside"]+=int(max(target)>=len(sample.steps))
            census["ambiguous_or_outside"]+=int(not label)
            census["with_word"]+=int(code!=0)
            census["with_word_and_vote"]+=int(code!=0 and label!=0)
    check(len(corpus)==len(lessons))
    groups,note=matched.match("retail",lessons)
    lock=json.loads((matched.HERE/"lock.json").read_bytes())
    check(note==lock["teaching"]["retail"] and len(groups)==66)
    check(all(sha256((matched.HERE/k).read_bytes()).hexdigest()==v for k,v in lock["files"].items()))
    check(sum(v["reads"] for v in counts.values())==note["original"]["details"])
    return groups,corpus,dict(match=note,readout=dict(census),authorized=20,profiles=len(corpus))


def vector(values):
    return tuple(sum((1 if y>0 else -1 if y<0 else 0)
                     for code,y in values if code&(1<<j)) for j in range(4))


def train_one(groups,corpus,setup):
    name=NAMES[setup]
    assigned=[setup]*3 if setup<3 else [(j+setup)%3 for j in range(3)]
    chosen=[row[assigned[j%3]] for j,row in enumerate(groups)]
    values=[corpus[id(x)] for x in chosen]
    slices=[values[k::3] for k in range(3)]
    workers=[]
    for part in slices:
        payload=b"".join(cell.packet(*x) for x in part)
        check(len(payload)==22)
        child=subprocess.Popen([sys.executable,"-B","-m",__package__+".cell"],
                               stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        workers.append((child,payload))
    for child,payload in workers:
        child.stdin.write(payload)
        child.stdin.close()
    contributions=[]
    for child,_ in workers:
        raw=child.stdout.read()
        child.stdout.close()
        check(child.wait()==0 and len(raw)==4)
        contributions.append(struct.unpack("4b",raw))
    total=tuple(map(sum,zip(*contributions,strict=True)))
    check(total==vector(values))
    cold=[]
    for missing,drop in enumerate(contributions):
        left=tuple(x-y for x,y in zip(total,drop,strict=True))
        keep=[v for j,v in enumerate(values) if j%3!=missing]
        check(left==vector(keep) and tuple(x+y for x,y in zip(left,drop,strict=True))==total)
        cold.append(cell.serialize(left).hex())
    wire=cell.serialize(total)
    check(cell.unpack(wire)==tuple(map(cell.sign,total)))
    counts=[dict(positive=sum(int(y>0) for bits,y in values if bits>>j&1),
                 negative=sum(int(y<0) for bits,y in values if bits>>j&1),
                 skipped=sum(int(not y) for bits,y in values if bits>>j&1))
            for j in range(4)]
    return name,dict(teachers=assigned,lessons=len(chosen),accounts=len({v.owner for v in chosen}),
        profiles=len(chosen),details=sum(len(v.steps) for v in chosen),
        counts=counts,totals=total,signs=cell.unpack(wire),frame=wire.hex(),withdrawals=cold,
        local_differences=contributions,dispatch_bytes=sum(len(v) for _,v in workers),
        replies_bytes=4*len(contributions),model_bytes=len(wire))


def run(repo):
    tick=now()
    files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    groups,corpus,census=teaching(repo)
    cost=dict(extract=since(tick))
    exports={}
    for setup in range(len(NAMES)):
        start=now()
        label,model=train_one(groups,corpus,setup)
        cost[label]=since(start)
        exports[label]=model
    check(len(set(v["details"] for v in exports.values()))==1)
    check(all(v["accounts"]==19 and v["lessons"]==66 for v in exports.values()))
    check(files=={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    cost["total"]=since(tick)
    return dict(files=files,terms=cell.TERMS,source=census,models=exports),cost


if __name__=="__main__":
    check(len(sys.argv)==3)
    packet,times=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as dest:
        print(json.dumps(times,indent=2,sort_keys=True),file=dest)
    print(json.dumps(packet,indent=2,sort_keys=True))
