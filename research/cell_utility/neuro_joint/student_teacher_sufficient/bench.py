"""Retained sample size and exact local recalibration during 40 immutable authorization epochs."""
from collections import Counter,defaultdict
import gc
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns
import tracemalloc
import zlib

from prefix import encoded
from ..student_teacher_dynamic import bench as sim
from ..student_teacher_dynamic.worker import unpack
from ..student_teacher_integer.table import Table
from ..student_teacher_suffix import delta
from . import records as x,storage

HERE = Path(__file__).parent
check,m,q = sim.check,x.m,delta.q
FILES = ("PLAN.md","bench.py","records.py","storage.py","test_records.py",
         "../student_teacher_dynamic/bench.py","../student_teacher_dynamic/worker.py",
         "../student_teacher_dynamic/results.json","../student_teacher_integer/table.py",
         "../student_teacher_equivalence/classes.py","../student_teacher_publish/codec.py",
         "../student_teacher_withdraw/cell.py","../student_teacher_stream/ledger.py",
         "../student_batches/selector.py","../student_trigger/router.py")
NAMES = ("positions","statistics")
MODES = ("direct","dictionary")
REPEATS = 3


class Timing:
    def __init__(self):
        self.times = defaultdict(lambda:defaultdict(lambda:[0]*REPEATS))

    def call(self,key,j,f,*args):
        wall,cpu = perf_counter_ns(),process_time_ns()
        value = f(*args)
        self.times[key]["wall"][j] += perf_counter_ns()-wall
        self.times[key]["cpu"][j] += process_time_ns()-cpu
        return value

    def report(self):
        return {key:{metric+"_ms":dict(rounds=[round(v/1e6,4) for v in vals],
                        median=round(median(vals)/1e6,4)) for metric,vals in data.items()}
                for key,data in self.times.items()}


def enroll(slot,trials,compact):
    if compact:
        dev = x.Device(slot)
        ticket = dev.grant(positions=True,statistics=True,aggregate=True,calibrate=True)
    else:
        dev = m.Device(slot)
        ticket = dev.grant(positions=True,retain=True,aggregate=True,calibrate=True)
    for name,task,seq,success,records in trials:
        count = dev.record(ticket,name,task,seq,lambda:unpack(records),lambda:success,approved=True)
        check(bool(count)==success)
    return (dev,ticket),dev.seal(ticket)


def prepare(repo,rootdir,timer,slots):
    sim.fixtures(repo,rootdir,slots)
    (rootdir/"viewer").unlink()
    devices = {name:{} for name in NAMES}
    packets = {}
    counts = Counter()
    for slot in slots:
        path = rootdir/str(slot)
        trials = json.loads(path.read_bytes())
        path.unlink()
        counts["accepted"] += sum(row[3] for row in trials)
        counts["refused_failure"] += sum(not row[3] for row in trials)
        for j in range(REPEATS):
            for name in NAMES if (j+slot)%2 else reversed(NAMES):
                pair,updates = timer.call("capture_"+name,j,enroll,slot,trials,name=="statistics")
                if slot not in packets:
                    packets[slot] = updates
                check(packets[slot]==updates)
                if j==REPEATS-1:
                    devices[name][slot] = pair
                else:
                    pair[0].revoke(pair[1])
        archived = devices["positions"][slot][0].local
        compact = devices["statistics"][slot][0].local
        for name,groups in archived.items():
            for full,facts in zip(groups,compact[name],strict=True):
                check(tuple(map(x.encode,full))==facts and all(type(v) is x.Fact for v in facts))
                counts["turns"] += len(facts)
        counts["packets"] += len(updates)
        counts["wire_bytes"] += sum(len(p.wire()) for p in updates)
        # Use plain-position packets only for the independent comparison above. The shared
        # table below is fed with the retained statistics' updates.
        packets[slot] = tuple(x.packet(slot,k,v) for k,v in sorted(compact.items()))
    check(not list(rootdir.iterdir()))
    return devices,packets,counts


def encode_all(local,compact,pool):
    blobs,raw = {},Counter()
    for i,items in local.items():
        data = storage.serialize(items,compact,pool)
        raw[i] = len(data)
        blobs[i] = zlib.compress(data,6)
    return blobs,raw


def restore_all(blobs,compact,pool):
    return {i:storage.restore_local(body,compact,pool) for i,body in blobs.items()}


def measure_storage(devices,timer):
    sizes,memory = {},{}
    ledger = defaultdict(dict)
    for name in NAMES:
        compact = name=="statistics"
        original = {i:d.local for i,(d,_) in devices[name].items()}
        for scheme in MODES:
            pool = scheme=="dictionary"
            key = name+"_"+scheme
            for j in range(REPEATS):
                blobs,raw = timer.call("store_"+key,j,encode_all,original,compact,pool)
                decoded = timer.call("recover_"+key,j,restore_all,blobs,compact,pool)
                check(original==decoded)
                del decoded
            sizes[key] = dict(raw=sum(raw.values()),compressed=sum(map(len,blobs.values())),
                              largest_compressed=max(map(len,blobs.values())))
            gc.collect()
            tracemalloc.start()
            decoded = restore_all(blobs,compact,pool)
            current,peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            check(decoded==original)
            memory[key] = dict(retained=current,peak=peak)
            if pool:
                for i,rows in decoded.items():
                    devices[name][i][0].local = rows
                    ledger[i][name] = len(blobs[i])
            del decoded
    return sizes,memory,dict(ledger)


def answer(devices,requests):
    return {i:devices[i][0].answer(devices[i][1],req) for i,req in requests.items()}


def run(repo):
    timer = Timing()
    prior = json.loads((sim.HERE/"results.json").read_bytes())
    slots = sorted(sim.old.t.stream.authorize(26,"partial"))
    with TemporaryDirectory() as tmp:
        devices,packets,counts = prepare(repo,Path(tmp),timer,slots)
    check(counts["turns"]==4420 and counts["packets"]==59 and counts["wire_bytes"]==194877)
    sizes,memory,footprint = measure_storage(devices,timer)
    common,_ = q.universal()
    table = Table()
    history,previous,reused = [],{},{}
    tallies = defaultdict(Counter)
    for epoch,(op,i) in enumerate(sim.schedule(slots),1):
        if op=="join":
            table.add(i,packets[i])
        else:
            table.remove(i)
            packets.pop(i)
            reused.pop(i)
            for group in devices.values():
                dev,ticket = group.pop(i)
                dev.revoke(ticket)
                check(not dev.local and not dev.seen)
        active = sorted(table.by_owner)
        current = {j:q.index(table.ask(j),common) for j in active}
        changed = {j:v for j,v in current.items() if previous.get(j)!=v}
        check(len(changed)==prior["versions"][epoch-1]["requests"])
        previous = current
        turns = sum(sum(1 for _ in q.rows(devices["statistics"][j][0])) for j in changed)
        before = None
        for j in range(REPEATS):
            for k in NAMES if (epoch+j)%2 else reversed(NAMES):
                replies = timer.call(op+"_"+k,j,answer,devices[k],changed)
                if before is None:
                    before = replies
                check(replies==before)
        reused.update(before)
        full = answer(devices["positions"],current)
        check(full==reused and set(reused)==set(active))
        check(all(encoded(delta.pack(full[j]))==encoded(delta.pack(reused[j])) for j in active))
        check(encoded(m.combine(full))==encoded(m.combine(reused)))
        stored = {k:sum(footprint[j][k] for j in active) for k in NAMES}
        row = dict(epoch=epoch,operation=op,active=len(active),contacts=len(changed),turns=turns,
                   stored_compressed=stored)
        history.append(row)
        tallies[op].update(dict(epochs=1,contacts=len(changed),turns=turns,verified=len(active)))
    check(not table.totals and not reused and not packets and not any(devices.values()))
    result = dict(training=counts,storage=sizes,recalibration=dict(tallies),versions=history,
                  cleared=True,full_match=True,repeats=REPEATS,
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return result,dict(times=timer.report(),traced_bytes=memory)


if __name__=="__main__":
    summary,costs = run(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with open(sys.argv[2],"x") as out:
            print(json.dumps(costs,sort_keys=True,indent=2),file=out)
    print(json.dumps(summary,sort_keys=True,indent=2))
