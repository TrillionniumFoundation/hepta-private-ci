"""Reconstruct only authorized integer updates, including retained rows after each single withdrawal."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import core as c
from ..student_teacher_swap import fit as s
from prefix import root

check,a,t,HERE=c.check,s.a,s.training,c.HERE
FILES=("PLAN.md","__init__.py","core.py","sources.py","test_core.py",
       "../student_teacher_swap/fit.py","../student_teacher_swap/selection.json",
       "../student_teacher_lines/lock.json","../../moments.py","../../prefix.py")


def identity():
    return {n:sha256((HERE/n).read_bytes()).hexdigest() for n in FILES}


def problem(stats):
    gram,rhs=stats
    h=gram.tolist()
    for i,row in enumerate(h):
        row[i]+=4
    b=rhs.tolist()
    payload=c.context(h,b)
    return h,b,payload


def inventory(repo):
    receipt=json.loads((s.HERE/"selection.json").read_bytes())
    check(s.identity()==receipt["files"])
    cases,_,lock=s.r.material(repo)
    cols,_=s.matched(cases)
    data=[]
    for i,records in cols.items():
        full=t.moments(records)
        q=t.head(full)
        check(root(q)==lock["models"][s.tag(i)]["model"])
        data.append(("base",full,q))
        transfers={j:[] for j in cols if j!=i}
        for k,episode in enumerate(records):
            sub=t.step(full,t.moments([episode]),-1)
            data.append(("withdraw",sub,t.head(sub)))
            for j,examples in cols.items():
                if j==i:
                    continue
                swap=t.step(sub,t.moments([examples[k]]))
                q=t.head(swap)
                data.append(("swap",swap,q))
                transfers[j].append(q)
        for j,series in transfers.items():
            check(root(series)==receipt["training"]["summary"][f"{i}/{j}"]["models"])
    check(Counter(v for v,_,_ in data)==Counter(base=3,withdraw=216,swap=432))
    return data


def build(repo):
    start=a.tick()
    files=identity()
    data=inventory(repo)
    clock=dict(inventory=a.elapsed(start))
    stamp=a.tick()
    contexts=[]
    heads=[]
    categories=[]
    unique={}
    maximum=Counter()
    for tag,stats,q in data:
        h,b,payload=problem(stats)
        pid=sha256(payload).hexdigest()
        if pid in unique:
            check(unique[pid][-1]==q and unique[pid][-2]==payload)
        else:
            unique[pid]=(h,b,payload,q)
        maximum["entry"]=max(maximum["entry"],max(map(max,h)))
        maximum["row_sum"]=max(maximum["row_sum"],max(map(sum,h)))
        maximum["rhs"]=max(maximum["rhs"],max(b))
        maximum["coefficient"]=max(maximum["coefficient"],max(map(abs,q)))
        contexts.append(pid)
        heads.append(q)
        categories.append(tag)
    clock["contexts"]=a.elapsed(stamp)
    summary=dict(files=files,categories=dict(Counter(categories)),order=root(categories),
                 input=root(contexts),solutions=root(heads),maxima=dict(maximum),
                 distinct_inputs=len(unique),distinct_heads=len(set(heads)),system_bytes=len(payload),
                 frame_bytes=c.LOCAL.size)
    check(files==identity())
    clock["total"]=a.elapsed(start)
    return summary,(unique,contexts,categories),clock


def load(repo):
    data,sources,clock=build(repo)
    check(data==json.loads((HERE/"sources.json").read_bytes()))
    return sources,clock


if __name__=="__main__":
    info,_,clock=build(Path(sys.argv[2]))
    s.m.p.emit(info,clock,Path(sys.argv[1]))
