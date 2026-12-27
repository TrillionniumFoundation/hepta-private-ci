"""Replay approved local projections. Compare three child processes with pooled fitting."""
from collections import Counter,defaultdict
from contextlib import ExitStack
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from subprocess import PIPE,Popen
import sys

from prefix import encoded
from ..student_teacher_crossmemory import train as previous
from . import device as v

h,check,p,s = previous.h,previous.check,previous.p,previous.s
HERE = Path(__file__).parent
FILES = ("PLAN.md","device.py","train.py","test_device.py")
PANELS = ("airline-00",)+tuple("retail-%02d"%i for i in range(13))
ORDERS = tuple(product(range(1,14),range(8),p.CHOICES))


def keys(i,mask,t):
    return tuple(3*(i if mask&(1<<j) else 0)+int(t[j]) for j in range(3))


def level(domain,mask):
    check(domain in ("airline","retail") and 0<=mask<8)
    return mask.bit_count() if domain=="airline" else 3-mask.bit_count()


def material(repo):
    rows,panels,info,_ = previous.lessons(repo)
    check(set(panels)==set(PANELS))
    shards = [[],[],[]]
    for label in PANELS:
        subset = p.select(rows,panels[label],"middle")
        for teacher in range(3):
            for j in range(3):
                shards[j].append([row[teacher] for row in subset[j::3]])
    cards = [b"".join(v.LESSON.pack(x.context.history,min(x.truth,2))
                      for row in shard for x in row) for shard in shards]
    check(all(len(c)==v.SIZE*v.N for c in cards))
    return shards,cards,info["inventory"]


def merge(blobs):
    hist = defaultdict(lambda:[0,0,0])
    coarse = [0]*90
    for raw in blobs:
        base,detail = v.unpack(raw,8)
        for k,n in enumerate(base):
            coarse[k] += n
        for k,vector in detail.items():
            for j,n in enumerate(vector):
                hist[k][j] += n
    check(sum(coarse)==24)
    out = bytes(coarse)+bytes([len(hist)])+b"".join(
        v.HISTORY.pack(k,*hist[k]) for k in sorted(hist))
    check(v.unpack(out,24)==(tuple(coarse),dict(hist)))
    return out


def run_channel(shards,cards,reuse):
    start = h.now()
    records,models = [],[]
    active = [dict() for _ in cards]
    meter = Counter()
    with ExitStack() as stack:
        jobs = [stack.enter_context(Popen([sys.executable,"-B",str(HERE/"device.py")],
                        stdin=PIPE,stdout=PIPE)) for _ in cards]
        for proc,row in zip(jobs,cards,strict=True):
            proc.stdin.write(v.SPAN.pack(len(row))+row)
            proc.stdin.flush()
            meter["setup_input"] += len(row)+2
        for proc in jobs:
            check(v.read(proc.stdout,1)==b"\x01")
            meter["ready"] += 1
        ready = h.elapsed(start)
        tick = h.now()
        for i,mask,t in ORDERS:
            ids = keys(i,mask,t)
            sent = []
            for j,idx in enumerate(ids):
                if not reuse or idx not in active[j]:
                    jobs[j].stdin.write(bytes([idx]))
                    jobs[j].stdin.flush()
                    meter["requests"] += 1
                    sent.append(j)
            for j in sent:
                wire = v.read(jobs[j].stdout,1)[0]
                row = v.read(jobs[j].stdout,wire)
                active[j][ids[j]] = row
                meter["replies"] += 1+len(row)
            blobs = [active[j][addr] for j,addr in enumerate(ids)]
            sizes = [len(blob)+2 for blob in blobs]
            used = sum(sizes[j] for j in sent)
            out = merge(blobs)
            model = v.unpack(out,24)
            models.append(model)
            records.append([sha256(out).hexdigest(),sizes,len(out),used])
        elapsed = h.elapsed(tick)
        for proc in jobs:
            proc.stdin.write(b"\xff")
            proc.stdin.flush()
            meter["stop"] += 1
        times = []
        for proc in jobs:
            times.append(v.TIMES.unpack(v.read(proc.stdout,v.TIMES.size)))
            meter["duration"] += v.TIMES.size
            check(proc.stdout.read()==b"" and proc.wait()==0)
    meter["bytes"] = sum(meter.values())
    meter["requests_control_C_estimate"] = meter["requests"]*92
    check(meter["requests"]==(v.N*3 if reuse else len(ORDERS)*3))
    check(sum(r[3] for r in records)==meter["requests"]+meter["replies"])
    times = dict(children=times,startup=ready,parent=h.elapsed(start),loop=elapsed)
    return records,models,dict(meter),times


def verify(shards,models):
    tick = h.now()
    for order,model in zip(ORDERS,models,strict=True):
        parts = keys(*order)
        all_labels = [x for j,k in enumerate(parts) for x in shards[j][k]]
        check(p.head(all_labels)[:2]==model)
    return h.elapsed(tick)


def compact(records):
    return sha256(encoded(records)).hexdigest()


def run(repo):
    start = h.now()
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    files["middle"] = sha256((previous.HERE/"models.json").read_bytes()).hexdigest()
    shards,cards,inventory = material(repo)
    loaded = h.elapsed(start)
    r0,models,cold,a = run_channel(shards,cards,False)
    r1,hot,cache,b = run_channel(shards,cards,True)
    check(models==hot and [r[:3] for r in r0]==[r[:3] for r in r1])
    central = verify(shards,models)
    raw = dict(files=files,fits=len(models),rows=len(ORDERS)*3,inventory=inventory,
               cold=cold,reuse=cache,digests=[compact(r0),compact(r1)],
               sizes=dict(min=min(r[2] for r in r0),max=max(r[2] for r in r0)))
    times = dict(projection=loaded,cold=a,reuse=b,pooled_check=central,total=h.elapsed(start))
    return raw,times,models,[r[1] for r in r0]


def deliver(data,times):
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))


if __name__=="__main__":
    check(len(sys.argv)==3)
    deliver(*run(Path(sys.argv[2]))[:2])
