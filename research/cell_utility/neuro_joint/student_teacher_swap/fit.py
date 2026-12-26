"""Single-episode transfer with source-only and target-span scheduling. No success counters in selection."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..student_teacher_span import rank as r
from prefix import root

check,b,t,m=r.check,r.b,r.t,r.m
training=t.t
a=t.a
HERE=Path(__file__).parent
N=72
FILES=("__init__.py","PLAN.md","fit.py","test_fit.py","../student_teacher_span/basis.py",
       "../student_teacher_span/rank.py","../student_teacher_span/ranks.json",
       "../student_teacher_jointhead/minimum.py","../student_teacher_lines/lock.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def extend(initial,rows):
    new=b.Basis()
    new.rows=initial.rows.copy()
    for row in rows:
        new.add(row)
    return new


def update(pair,rows):
    return tuple(extend(base,rows) for base in pair)


def size(pair):
    x,y=map(lambda v:len(v.rows),pair)
    check(y>=x)
    return x,y-x


def leave_out(pair,slots,start,stop):
    """Visit the leaves with the complement already inserted, preserving the parent basis."""
    check(0<=start<stop<=len(slots))
    if start+1==stop:
        yield start,pair
        return
    mid=(start+stop)//2
    for lo,hi,left,right in ((start,mid,mid,stop),(mid,stop,start,mid)):
        extra=tuple(x for row in slots[left:right] for x in row)
        yield from leave_out(update(pair,extra),slots,lo,hi)


def schedule(base,offers):
    # Keep the original if there is no strict gain. Resolve ties by slot order only.
    rank,missing=base
    target=min(range(len(offers)),key=lambda j:offers[j][1])
    source=max(range(len(offers)),key=lambda j:offers[j][0])
    return dict(target=target if offers[target][1]<missing else None,
                source=source if offers[source][0]>rank else None)


def sequence(matrix,target):
    initial=(b.Basis(),b.Basis(target))
    base={}
    removed={}
    exchanges={}
    for i,slots in matrix.items():
        base[i]=size(update(initial,[x for group in slots for x in group]))
        for j in matrix:
            if j!=i:
                exchanges[i,j]=[]
        removed[i]=[]
        for idx,held in leave_out(initial,slots,0,len(slots)):
            check(idx==len(removed[i]))
            removed[i].append(size(held))
            check(size(update(held,slots[idx]))==base[i])
            for j,swap in matrix.items():
                if i!=j:
                    exchanges[i,j].append(size(update(held,swap[idx])))
    return base,removed,exchanges


def histogram(ranks):
    return dict(Counter(f"{rank}/{missing}" for rank,missing in ranks))


def tag(i):
    return "paired_"+str(1<<i)+"_0"


def rank_table(columns,targets):
    records=json.loads((HERE/"../student_teacher_span/ranks.json").read_bytes())["results"]
    slots={i:[r.source_rows({"a":[ep]}) for ep in examples] for i,examples in columns.items()}
    target=tuple(x for c in targets for x in b.contrasts(c.features))
    selections={}
    report={}
    for mode in r.MODES:
        vectors={i:[v[mode] for v in seq] for i,seq in slots.items()}
        base,out,offers=sequence(vectors,target)
        for i,item in base.items():
            known=records[tag(i)][mode]
            check(item==(known["rank"],known["missing"]))
        choices={k:schedule(base[k[0]],rows) for k,rows in offers.items()}
        selection={}
        for (i,j),item in choices.items():
            selection[f"{i}/{j}"]=dict(steps=histogram(offers[i,j]),
                target=base[i] if item["target"] is None else offers[i,j][item["target"]],
                source=base[i] if item["source"] is None else offers[i,j][item["source"]],
                target_improves=sum(y<base[i][1] for x,y in offers[i,j]),
                source_improves=sum(x>base[i][0] for x,y in offers[i,j]))
        report[mode]=dict(base=base,withdrawals={k:histogram(v) for k,v in out.items()},offers=selection,
                          order=root([offers[k] for k in sorted(offers)]))
        selections[mode]=choices
    report["same_choice"]=selections["scores"]==selections["comparisons"]
    return report,selections["scores"]


def matched(cases):
    sources={}
    for i in range(3):
        slices=cases[tag(i)]
        labels=[(d,len(ep.steps)) for d in t.DOMAINS for ep in slices[d]]
        source=[ep for d in t.DOMAINS for ep in slices[d]]
        check(len(source)==N and all(ep.source==i for ep in source))
        check(sum(len(ep.steps) for ep in source)==187)
        check(sum(len(training.b.pairs(ep)) for ep in source)==617)
        if i:
            check(labels==reference)
            check(all(z.owner==q.owner and len(z.steps[0].mentions)==len(q.steps[0].mentions)
                      for z,q in zip(source,sources[0],strict=True)))
        else:
            reference=labels
        sources[i]=source
    return sources,reference


def cold_check(stats,records):
    cold=training.moments(records)
    check(training.same(cold,stats))
    w=training.head(stats)
    check(w==training.head(cold))
    return w


def train(columns,lock):
    base={}
    offers={}
    changed={}
    for i,records in columns.items():
        full=training.moments(records)
        base[i]=training.head(full)
        check(root(base[i])==lock["models"][tag(i)]["model"])
        for j in columns:
            if i!=j:
                offers[i,j]=[]
        for slot,v in enumerate(records):
            local=training.moments([v])
            left=records[:slot]+records[slot+1:]
            without=training.step(full,local,-1)
            cold_check(without,left)
            for j,donor in columns.items():
                if i==j:
                    continue
                delta=training.moments([donor[slot]])
                new=training.step(without,delta)
                offers[i,j].append(cold_check(new,left+[donor[slot]]))
                back=training.step(training.step(new,delta,-1),local)
                check(training.same(back,full) and training.head(back)==base[i])
    for key,models in offers.items():
        i,j=key
        changed[f"{i}/{j}"]=dict(models=root(models),unique=len(set(models)),
                                   changed=sum(w!=base[i] for w in models))
    check(len(offers)==6 and all(len(z)==N for z in offers.values()))
    return dict(summary=changed,withdrawals=3*N,swaps=6*N,rollback=6*N),base,offers


def run(repo):
    start=a.tick()
    files=identity()
    cases,targets,lock=r.material(repo)
    columns,labels=matched(cases)
    clock=dict(source=a.elapsed(start))
    stamp=a.tick()
    rank,selection=rank_table(columns,targets)
    clock["rank"]=a.elapsed(stamp)
    stamp=a.tick()
    training_info,original,offers=train(columns,lock)
    clock["train"]=a.elapsed(stamp)
    chosen={}
    for (i,j),rule in selection.items():
        def describe(idx):
            if idx is None:
                return dict(adopt=False,model=root(original[i]))
            label=labels[idx]
            return dict(adopt=True,model=root(offers[i,j][idx]),domain=label[0],details=label[1],
                        matched=labels.count(label))
        chosen[f"{i}/{j}"]={name:describe(idx) for name,idx in rule.items()}
    check(files==identity())
    clock["total"]=a.elapsed(start)
    summary=dict(files=files,ranks=rank,training=training_info,chosen=chosen,teachers=t.TEACHERS,
                 selection=root([selection[k] for k in sorted(selection)]))
    return summary,(original,offers,labels,selection),clock


if __name__=="__main__":
    result,_,times=run(Path(sys.argv[2]))
    m.p.emit(result,times,Path(sys.argv[1]))
