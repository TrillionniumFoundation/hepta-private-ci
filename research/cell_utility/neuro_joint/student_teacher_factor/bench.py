"""Exact storage and live permission changes for the fixed retail position rules."""
from collections import Counter,defaultdict
import gc
import json
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tracemalloc
import zlib

from prefix import encoded
from ..student_teacher_sufficient import bench as prior
from . import binary as b,witness

k,x,m,check = b.k,b.x,prior.m,prior.check
HERE = Path(__file__).parent
COSTS = ("positions","statistics","demand")
FILES = ("PLAN.md","bench.py","binary.py","codec.py","witness.py","test_binary.py","test_codec.py",
         "../student_teacher_sufficient/records.py","../student_teacher_sufficient/storage.py",
         "../student_teacher_sufficient/results.json","../student_teacher_sufficient/bench.py",
         "../student_teacher_publish/codec.py","../student_teacher_integer/table.py")


def archives(local,mode,pool):
    files,raw = {},0
    for i,case in local.items():
        body = b.serialize(case,mode,pool)
        files[i] = zlib.compress(body,6)
        raw += len(body)
    return files,raw


def decode_all(blobs,mode,pool):
    return {i:b.restore(v,mode,pool) for i,v in blobs.items()}


def storage(devices,times):
    sizes,memory,compact = {},{},None
    for mode in b.MODES:
        source = devices["positions" if mode=="positions" else "statistics"]
        local = {i:dev.local for i,(dev,_) in source.items()}
        for pool in (False,True):
            key = mode+("_dictionary" if pool else "_direct")
            for j in range(prior.REPEATS):
                blobs,raw = times.call("store_"+key,j,archives,local,mode,pool)
                decoded = times.call("recover_"+key,j,decode_all,blobs,mode,pool)
                check(decoded==local)
                del decoded
            sizes[key] = dict(raw=raw,compressed=sum(map(len,blobs.values())),
                              largest_compressed=max(map(len,blobs.values())))
            gc.collect()
            tracemalloc.start()
            decoded = decode_all(blobs,mode,pool)
            current,peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            check(decoded==local)
            memory[key] = dict(retained=current,peak=peak)
            if pool and mode in ("positions","nine"):
                for i,rows in decoded.items():
                    source[i][0].local = rows
                if mode=="nine":
                    compact = blobs
            del decoded
    check(compact)
    return compact,sizes,memory


def on_demand(devices,blobs,requests):
    replies = {}
    for i,req in requests.items():
        dev,ticket = devices[i]
        dev.valid(ticket,"sealed")
        local = b.restore(blobs[i],"nine",True)
        replies[i] = x.summarize(local,req)
        local.clear()
        dev.valid(ticket,"sealed")
    return replies


def run(repo):
    baseline = json.loads((prior.HERE/"results.json").read_bytes())
    times = prior.Timing()
    slots = sorted(prior.sim.old.t.stream.authorize(26,"partial"))
    with TemporaryDirectory() as tmp:
        devices,packets,counts = prior.prepare(repo,Path(tmp),times,slots)
    check(counts==baseline["training"])
    verified = 0
    for dev,ticket in devices["statistics"].values():
        dev.valid(ticket,"sealed")
        for row in prior.q.rows(dev):
            value = k.pack(row)
            check(len(value)==9 and witness.decode(row.task,value)==k.unpack(row.task,value)==row)
            verified += 1
    check(verified==4420)
    blobs,sizes,memory = storage(devices,times)
    for slot,(dev,ticket) in devices["statistics"].items():
        restored = b.restore(blobs[slot],"nine",True)
        check(tuple(x.packet(slot,key,trials) for key,trials in sorted(restored.items()))==packets[slot])
        restored.clear()
    table = prior.Table()
    common,_ = prior.q.universal()
    versions,old,reuse = [],{},{}
    totals = defaultdict(Counter)
    for epoch,(op,i) in enumerate(prior.sim.schedule(slots),1):
        if op=="join":
            table.add(i,packets[i])
        else:
            table.remove(i)
            packets.pop(i)
            blobs.pop(i)
            reuse.pop(i)
            for group in devices.values():
                dev,ticket = group.pop(i)
                dev.revoke(ticket)
                check(not dev.local and not dev.seen)
        current = {i:prior.q.index(table.ask(i),common) for i in sorted(table.by_owner)}
        requests = {i:req for i,req in current.items() if old.get(i)!=req}
        old = current
        work = sum(sum(1 for _ in prior.q.rows(devices["positions"][i][0])) for i in requests)
        ref = baseline["versions"][epoch-1]
        check((ref["contacts"],ref["turns"])==(len(requests),work))
        truth = prior.answer(devices["positions"],current)
        for j in range(prior.REPEATS):
            shift = (epoch+j)%3
            for mode in COSTS[shift:]+COSTS[:shift]:
                label = op+"_"+mode
                if mode=="demand":
                    answer = times.call(label,j,on_demand,devices["statistics"],blobs,requests)
                else:
                    answer = times.call(label,j,prior.answer,devices[mode],requests)
                check(all(encoded(prior.delta.pack(answer[i]))==encoded(prior.delta.pack(truth[i]))
                          for i in requests))
                if mode=="demand" and j==0:
                    reuse.update(answer)
        check(reuse==truth and encoded(m.combine(reuse))==encoded(m.combine(truth)))
        versions.append(dict(epoch=epoch,operation=op,active=len(current),contacts=len(requests),turns=work,
                             compressed=sum(len(blobs[i]) for i in current)))
        totals[op].update(dict(epochs=1,contacts=len(requests),turns=work,verified=len(current)))
    check(not table.totals and not blobs and not reuse and not packets and not any(devices.values()))
    check(totals==baseline["recalibration"])
    result = dict(verified=verified,row_bytes=k.WIDTH,prior_binary_width=b.SIZE,storage=sizes,
                  recalibration=dict(totals),versions=versions,cleared=True,matching=True,
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return result,dict(times=times.report(),traced_bytes=memory)


if __name__=="__main__":
    summary,costs = run(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with open(sys.argv[2],"x") as out:
            print(json.dumps(costs,sort_keys=True,indent=2),file=out)
    print(json.dumps(summary,sort_keys=True,indent=2))
