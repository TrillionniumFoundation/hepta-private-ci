"""Receive the same three device inventories. Retain two predicates per occupied H key."""
from collections import Counter,defaultdict
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
from subprocess import PIPE,Popen
import sys

from ..student_teacher_crossreplace import train as t

h,v,check = t.h,t.v,t.check
HERE = Path(__file__).parent
DOMAINS = ("airline","retail")
RULES = ("base","covered","clean","local","two")
FILES = ("PLAN.md","receive.py","test_receive.py")


def code(positive,foreign):
    supporters = [j for j,n in enumerate(positive) if n]
    home = any(not foreign[j] for j in supporters)
    return int(home)+2*int(len(supporters)>1)


def pack(values):
    out = bytearray((len(values)+3)//4)
    for j,x in enumerate(values):
        check(0<=x<=3)
        out[j//4] |= x << (2*(j%4))
    return bytes(out)


def unpack(raw,count):
    check(len(raw)==(count+3)//4)
    values = [(raw[j//4]>>(2*(j%4)))&3 for j in range(count)]
    check(pack(values)==raw)
    return values


def stage(proposed,counts,flags):
    if not proposed:
        return 0
    if not counts or not counts[2]:
        return 1
    if counts[0]+counts[1]:
        return 2
    if not flags&1:
        return 3
    return 5 if flags&2 else 4


def collect(cards):
    start = h.now()
    inbox = [dict() for row in cards]
    n = 0
    with ExitStack() as stack:
        jobs = [stack.enter_context(Popen([sys.executable,"-B",str(t.HERE/"device.py")],
                stdin=PIPE,stdout=PIPE)) for _ in cards]
        for job,card in zip(jobs,cards,strict=True):
            job.stdin.write(v.SPAN.pack(len(card))+card)
            job.stdin.flush()
            n += len(card)+2
        for job in jobs:
            check(v.read(job.stdout,1)==b"\x01")
            n += 1
        ready = h.elapsed(start)
        for addr in range(v.N):
            for job in jobs:
                job.stdin.write(bytes([addr]))
                job.stdin.flush()
            for inbox_row,job in zip(inbox,jobs,strict=True):
                size = v.read(job.stdout,1)[0]
                raw = v.read(job.stdout,size)
                n += 2+size
                inbox_row[addr] = raw,v.unpack(raw,8)[1]
        for job in jobs:
            job.stdin.write(b"\xff")
            job.stdin.flush()
        children = []
        for job in jobs:
            children.append(v.TIMES.unpack(v.read(job.stdout,v.TIMES.size)))
            n += 1+v.TIMES.size
            check(job.stdout.read()==b"" and job.wait()==0)
    return inbox,n,dict(ready=ready,parent=h.elapsed(start),workers=children)


def project(chunks,model,mask,d):
    keys = sorted(model[1])
    foreign = [bool(mask&(1<<j))==(d=="airline") for j in range(3)]
    flags = []
    for k in keys:
        positive = [row[1].get(k,(0,0,0))[2] for row in chunks]
        check(sum(positive)==model[1][k][2])
        flags.append(code(positive,foreign))
    raw = pack(flags)
    return raw,dict(zip(keys,unpack(raw,len(keys)),strict=True))


def run(repo):
    start = h.now()
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    old = (t.HERE/"models.json").read_bytes()
    prior = json.loads(old)
    files["prior"] = sha256(old).hexdigest()
    shards,cards,inventory = t.material(repo)
    check(inventory==prior["inventory"])
    setup = h.elapsed(start)
    inbox,n,meter = collect(cards)
    check(n==prior["reuse"]["bytes"])
    tick = h.now()
    masks = {d:[] for d in DOMAINS}
    models,joined,records,sizes = [],[],[],[]
    for batch in t.ORDERS:
        chunks = [inbox[j][k] for j,k in enumerate(t.keys(*batch))]
        wire = [len(raw)+2 for raw,x in chunks]
        body = t.merge([raw for raw,x in chunks])
        model = v.unpack(body,24)
        models.append(model)
        joined.append([sha256(body).hexdigest(),wire,len(body),sum(wire)])
        packed = []
        for d in DOMAINS:
            blob,predicates = project(chunks,model,batch[1],d)
            masks[d].append(predicates)
            packed.append(blob.hex())
        records.append(packed)
        sizes.append(len(blob))
    check(t.compact(joined)==prior["digests"][0])
    applied = h.elapsed(tick)
    centralized = t.verify(shards,models)
    timing = dict(total=h.elapsed(start),local=setup,receive=meter,
                  join_and_project=applied,central_check=centralized)
    stats = dict(files=files,wire=n,models=len(models),per_domain_bytes=dict(
        total=sum(sizes),minimum=min(sizes),maximum=max(sizes)),flags=t.compact(records))
    return stats,timing,models,masks


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.deliver(*run(Path(sys.argv[2]))[:2])
