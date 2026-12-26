"""Rebuild the source tables and project every frozen stream into seven allowed updates."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys


from ..student_teacher_anytime import train as old
from . import reachable as r

b,a,t,check = old.b,old.r.a,old.r,old.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","scales.py","test_scales.py","reachable.py","test_reachable.py","events.py",
         "../student_teacher_anytime/certificate.json","../student_teacher_anytime/selection.json",
         "../student_teacher_anytime/train.py","../student_teacher_anytime/replay.py")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def view(lookup,seed):
    prior = json.loads((old.HERE/"selection.json").read_bytes())
    check(prior["files"]==old.identity() and prior["seed"]==old.trial_seed()[1])
    events,prior_times = [],[]
    for category in t.COHORTS:
        for index,session in enumerate(prior["panels"][category]):
            specs = t.panel.cohort(seed,category,index)
            check(session["source"]==b.o.p.n.root(specs))
            for owner,(slot,rate,size) in enumerate(specs):
                world_rng = t.source(seed,category,index,slot,"tasks")
                teacher_rng = t.source(seed,category,index,slot,"teachers")
                initial = teacher_rng.randrange(b.N)
                adapted = teacher_rng.randrange(b.N)
                traces = {(source,mode):bytearray() for source in t.SOURCES for mode in b.MODES}
                for i in range(r.s.LIMIT):
                    actor_ids = (0,teacher_rng.randrange(b.N),(initial+i)%b.N,adapted)
                    world = t.panel.draw(world_rng,rate,size)
                    for source,k in zip(t.SOURCES,actor_ids,strict=True):
                        before,after = lookup[world][k][:2]
                        traces[source,a.PRE].append(before)
                        traces[source,a.POST].append(after)
                        if source==t.REACTIVE:
                            adapted = (k+1+before)%b.N
                for (source,mode),raw in traces.items():
                    events.append(bytes(raw))
                    first,flags,_ = session["choices"][source][mode][owner]
                    prior_times.append((first,flags))
    return b"".join(events),prior_times


def references(data,times):
    check(len(data)==len(times)*r.s.LIMIT==6291456)
    result = bytearray()
    for j,(first,flags) in enumerate(times):
        segment = data[j*r.s.LIMIT:(j+1)*r.s.LIMIT]
        num = den = 1
        predicted = start = 0
        for n,code in enumerate(segment,1):
            f = a.FACTORS[code]
            num *= f.numerator
            den *= f.denominator
            positive = num>=a.BUDGET*den
            result.append(positive)
            if positive and not start:
                start = n
            if positive and n in t.CHECKS:
                predicted |= 1<<t.CHECKS.index(n)
        check((start,predicted)==(first,flags))
    return bytes(result)


def run():
    files = identity()
    certificate,lookup = old.cert.build()
    check(json.loads(json.dumps(certificate))==json.loads((old.HERE/"certificate.json").read_bytes()))
    codes = {mode:tuple(sorted({entry[j] for rows in lookup.values() for entry in rows}))
             for j,mode in enumerate(b.MODES)}
    check(codes==r.SYMBOLS)
    coverage = r.run(codes)
    seed,_ = old.trial_seed()
    inputs,times = view(lookup,seed)
    truth = references(inputs,times)
    check(files==identity())
    counts = dict(sorted(Counter(inputs).items()))
    return dict(files=files,values={str(x):r.s.create(x).profile() for x in r.s.SCALES},
                coverage=coverage,records=len(times),histogram=counts,positive=sum(truth),
                inputs=sha256(inputs).hexdigest(),truth=sha256(truth).hexdigest()),inputs,truth


if __name__=="__main__":
    report,data,labels = run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open("xb") as handle:
            handle.write(data+labels)
    print(json.dumps(report,sort_keys=True,indent=2))
