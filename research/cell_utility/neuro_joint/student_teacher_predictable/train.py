"""Generate independent public simulations and commit route choices before latent-law integration."""
from collections import Counter
import json
from pathlib import Path
from random import Random
import sys

from . import router as r

x,check = r.x,r.check
source,panel = x.source,x.source.r.panel
HERE = x.HERE
COHERENT,MIXED = CONDITIONS = ("coherent","mixed")
INTERVALS = ((0,8),(8,32),(32,96))
PANELS = 16
FILES = ("certificate.json","router.py","test_router.py","train.py","test_train.py","evaluate.py","test_evaluate.py",
         "../student_teacher_guard/law.py","../student_teacher_guard/panel.py",
         "../student_teacher_anytime/train.py","../student_teacher_anytime/replay.py")


def identity():
    check(json.loads((HERE/"certificate.json").read_bytes())==json.loads(json.dumps(x.certificate())))
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def seed():
    raw = (HERE/"seed.txt").read_bytes()
    trial = source.b.d.t.parse(raw)
    for directory in ("student_teacher_anytime","student_teacher_guard","student_teacher_feedback","student_teacher_fresh"):
        check(raw!=(HERE.parent/directory/"seed.txt").read_bytes())
    return trial,x.digest(raw)


def generator(trial,name,index,purpose,slot=None):
    check(name in CONDITIONS and 0<=index<PANELS)
    return Random(f"prospective-peer-v1/{trial}/{name}/{index}/{purpose}/{slot}")


def design(trial,name,index):
    community = [j//16 for j in range(r.P)]
    generator(trial,name,index,"network").shuffle(community)
    permutation = list(range(r.P))
    generator(trial,name,index,"random").shuffle(permutation)
    latent = generator(trial,name,index,"law")
    if name==COHERENT:
        rates = [latent.randrange(a,b) for a,b in INTERVALS]
        latent.shuffle(rates)
        devices = [(rates[k],1) for k in community]
    else:
        ranges = [j//16 for j in range(r.P)]
        latent.shuffle(ranges)
        devices = [(latent.randrange(*INTERVALS[k]),latent.randrange(1,4)) for k in ranges]
    check(all(sum(a<=rate<b for rate,_ in devices)==16 for a,b in INTERVALS))
    return devices,community,permutation


def binding(devices,community,permutation):
    return x.digest(bytes(t for item in devices for t in item)+bytes(community)+bytes(permutation))


def simulate(trial,name,index,lookup):
    devices,community,permutation = design(trial,name,index)
    events = bytearray()
    bills = Counter()
    appearances = [0]*x.b.N
    for slot,(rate,size) in enumerate(devices):
        world_rng = generator(trial,name,index,"events",slot)
        actor = generator(trial,name,index,"teacher",slot).randrange(x.b.N)
        for _ in range(r.N):
            world = panel.draw(world_rng,rate,size)
            code,_,ok,reads,query,item = lookup[world][actor]
            events.append(code)
            bills["correct"] += ok
            bills["reads"] += reads
            bills["query"] += query
            bills["item"] += item
            appearances[actor] += 1
            actor = (actor+1+code)%x.b.N
    bills["points"] = 100*bills["correct"]-2*bills["reads"]-bills["query"]-bills["item"]
    check(sum(appearances)==len(events)==r.P*r.N)
    start = source.timestamp()
    published = r.simulate(bytes(events),community,permutation)
    elapsed = source.interval(start,source.timestamp())
    # The learner has no access to costs, feedback, hidden rates, sizes or the teacher identity.
    result = dict(binding=binding(devices,community,permutation),bills=bills,teachers=appearances,selected=published)
    return result,elapsed


def run():
    files = identity()
    trial,commitment = seed()
    start = source.timestamp()
    verified,lookup = source.cert.build()
    check(json.loads(json.dumps(verified))==json.loads((source.HERE/"certificate.json").read_bytes()))
    times = dict(certificate=source.interval(start,source.timestamp()))
    data = {}
    for name in CONDITIONS:
        begin = source.timestamp()
        panels = []
        costs = Counter()
        for k in range(PANELS):
            session,elapsed = simulate(trial,name,k,lookup)
            panels.append(session)
            costs.update(elapsed)
        data[name] = panels
        times[name] = dict(router=costs,full=source.interval(begin,source.timestamp()))
    check(files==identity() and commitment==seed()[1])
    times["total"] = source.interval(start,source.timestamp())
    return dict(files=files,panels=data,seed=commitment),times


if __name__=="__main__":
    report,times = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
