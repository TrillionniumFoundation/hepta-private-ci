"""Replay the previous choices with two independently computed risk tables."""
from collections import Counter
from pathlib import Path
import json
import sys

from . import scope as s

a,p,x,l,check = s.a,s.p,s.x,s.l,s.check
prev,tr,c,np,HERE = a.prev,a.prev.tr,a.c,a.np,a.HERE
FILES = ("PLAN.md","__init__.py","max.cc","refine.py","test_refine.py","scope.py","audit.py","test_scope.py",
         "../student_teacher_stopping/selection.json","../student_teacher_stopping/results.json",
         "../student_teacher_stopping/calibrate.py","../student_teacher_stopping/bellman.cc",
         "../student_teacher_stopping/train.py","../student_teacher_stopping/policy.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def verify_tables(dll,fn,rate,shape,limits,clocks):
    line = np.asarray(shape["cutoff"],dtype=np.int32)
    check(shape["rate"]==rate and shape["steps"]==l.steps(rate).tolist())
    start = x.source.timestamp()
    original = c.intervals(dll,rate,line)
    clocks["original"].update(p.interval(start))
    check(p.summarize(original[0])==shape["short_array"] and p.summarize(original[1])==shape["full_array"])
    arrays = {}
    for bits in (a.LOW,a.HIGH):
        start = x.source.timestamp()
        tables = a.integrate(fn,bits,rate,line)
        clocks[str(bits)].update(p.interval(start))
        arrays[bits] = tuple(a.unpack(raw,bits) for raw in tables)
    start = x.source.timestamp()
    factor = 1<<(a.HIGH-a.LOW)
    for before,low,high,n in zip(original,arrays[a.LOW],arrays[a.HIGH],(l.SHORT,l.PERIODS),strict=True):
        check(low==before[:,1].tolist())
        check(all(v*factor<=w<=z*factor for v,w,z in zip(before[:,0].tolist(),high,low,strict=True)))
        check(all((z-n)*factor<=w for w,z in zip(high,low,strict=True)))
    new,tables = s.changes(arrays[a.LOW][0],arrays[a.HIGH][0],limits,shape["short"])
    full = arrays[a.HIGH][1]
    budget = (1<<a.HIGH)//x.a.BUDGET
    price = a.prices(full,[budget])[0]
    check(price==shape["full"]["price"] and full[price-1]-l.PERIODS>budget)
    width = len(full)
    steps = l.steps(rate)
    original_bytes = 2*16*(width+l.GRID+4*l.GRID+1)
    compact_entries = 2*(width+int(steps[0]-steps[4]))
    new.update(full=dict(price=price,upper=full[price],previous_lower=full[price-1]-l.PERIODS),
               working_bytes=[original_bytes,8*compact_entries,16*compact_entries],
               output_bytes=2*16*width,rate=rate,high_table=x.digest(b"".join(
                   j.to_bytes(16,"little") for j in arrays[a.HIGH][0])))
    clocks["compare"].update(p.interval(start))
    return new,tables


def changes(panel,raw,index,forms,report,depth):
    # Compare the exact prior prices and first decisions. Recompute all 479 flags
    # even when every selected price remained the same.
    codes = p.m.r.project(raw)
    words = [int.from_bytes(p.q.c.pack(tuple(map(int,np.bincount(v,minlength=5)))),"little")
             for v in codes[:,:p.m.B]]
    output = {}
    for form,table in forms.items():
        for label in p.CONDITIONAL:
            name = f"{form}_{label}"
            previous = panel[name]
            next_price = []
            for word,arm,fee in zip(words,previous["arms"],previous["price"],strict=True):
                old,new = table[arm]
                check(old[word]==fee)
                next_price.append(new[word])
            arms = np.asarray(previous["arms"],dtype=np.int32)
            tape = codes[:,p.m.B:l.PERIODS]
            def simulate(prices):
                return p.decisions(depth[form],arms,np.asarray(prices,dtype=np.int32),tape)
            first,flags = simulate(previous["price"])
            check(first.tolist()==previous["first"] and x.digest(np.packbits(flags).tobytes())==previous["flags"])
            current,latest = simulate(next_price)
            check((flags<=latest).all())
            diff = [i for i,(u,v) in enumerate(zip(previous["price"],next_price,strict=True)) if u!=v]
            change = [i for i,(u,v) in enumerate(zip(first,current,strict=True)) if u!=v]
            check(set(change)<=set(diff))
            report.setdefault(name,Counter()).update(prefixes=len(words),uncertain=previous["ambiguous"],
                                                      price=len(diff),first=len(change),flags=int((flags!=latest).sum()))
            if diff:
                output[name] = [dict(device=i,word=words[i],old=previous["price"][i],new=next_price[i],
                                     first_before=int(first[i]),first_after=int(current[i])) for i in diff]
    return dict(index=index,changed=output,words=x.digest(np.asarray(words,dtype="<u2").tobytes()))


def run():
    files = identity()
    start = x.source.timestamp()
    selected = json.loads((l.HERE/"selection.json").read_bytes())
    check(selected["files"]==tr.identity())
    actors = s.teacher_rows(selected["laws"]["teachers_sha256"])
    witness = {}
    prices,summary,depth = {},{},{}
    clocks = {key:Counter() for key in ("original","54","118","compare")}
    noted = x.source.timestamp()
    limits = a.exact_limits()
    clocks["limits"] = p.interval(noted)
    noted = x.source.timestamp()
    with a.library() as (fn,cc), c.library() as (dll,prior_cc):
        check(prior_cc==selected["compiler"])
        clocks["build"] = p.interval(noted)
        for form in p.FORMS:
            choices,results,lines,steps = [],[],[],[]
            for i,rate in enumerate(x.RATES):
                shape = selected["methods"][form][i]
                data,tables = verify_tables(dll,fn,rate,shape,limits,clocks)
                if rate==244:
                    word = int.from_bytes(p.q.c.pack((0,0,0,0,p.m.B)),"little")
                    witness[form] = s.witness(actors,shape["cutoff"],rate,tables[0][word],tables[1][word])
                choices.append(tables)
                results.append(data)
                lines.append(shape["cutoff"])
                steps.append(shape["steps"])
            depth[form] = p.Plan(np.asarray(lines,dtype=np.int32),np.asarray(steps,dtype=np.int32),None,None)
            prices[form],summary[form] = choices,results
    noted = x.source.timestamp()
    trial,_,archive = tr.sources()
    certificate,lookup = x.source.cert.build()
    check(json.loads(json.dumps(certificate))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
    clocks["source"] = p.interval(noted)
    noted = x.source.timestamp()
    observations = {}
    for category in p.t.CONDITIONS:
        stats,rows = {},[]
        for j,panel in enumerate(selected["panels"][category]):
            raw,binding = p.q.source(trial,category,j,lookup)
            previous = archive["panels"][category][j]
            check(binding==previous["binding"] and x.digest(raw)==previous["selected"]["input"])
            rows.append(changes(panel,raw,j,prices,stats,depth))
        observations[category] = dict(counts=stats,panels=rows)
    clocks["replay"] = p.interval(noted)
    check(files==identity())
    clocks["all"] = p.interval(start)
    return dict(files=files,compiler=cc,measured=observations,laws=summary,witness=witness),clocks


if __name__=="__main__":
    report,cost = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(cost,indent=2,sort_keys=True),file=f)
    print(json.dumps(report,indent=2,sort_keys=True))
