"""Measure real frames and compare reversible receiver state with a cold build."""
from collections import Counter,defaultdict
from contextlib import ExitStack
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import resource
from subprocess import PIPE,Popen
import sys
from types import SimpleNamespace

from prefix import encoded,root
from ..student_teacher_crossfew import train as fit
from . import device as d

HERE = Path(__file__).parent
h,check = fit.h,fit.check
ORDERS = tuple(permutations(range(3)))
OPS = {d.LOAD:"load",d.JOIN:"join",d.DROP:"drop",d.CLEAR:"clear",d.QUIT:"quit"}


def decode(payload):
    flags = payload[0]
    ptr = 1
    examples = []
    for j in range(8):
        n,ptr = d.unpack_size(payload,ptr)
        check(ptr+n<=len(payload))
        prefix = payload[ptr:ptr+n]
        ptr += n
        x = SimpleNamespace(roles=prefix,history=d.context(prefix))
        examples.append((fit.fit.old.identifiers(x),bool((flags>>j)&1)))
    check(ptr==len(payload))
    return tuple(examples)


def tags(rows):
    # If any contributor has a non-target witness, its veto dominates local positive support.
    flags = {}
    for keys,y in rows:
        for i,key in enumerate(keys):
            if not y or (i,key) not in flags:
                flags[i,key] = y
    return flags


class Ledger:
    def __init__(self):
        self.devices = {}
        self.mask = 0
        self.live = {}

    def join(self,slot,packet):
        check(slot in range(3) and slot not in self.devices)
        evidence = tags(decode(packet))
        bit = 1<<slot
        self.devices[slot] = evidence
        self.mask |= bit
        for point,positive in evidence.items():
            yes,no = self.live.get(point,(0,0))
            self.live[point] = (yes|bit,no) if positive else (yes,no|bit)

    def drop(self,slot):
        check(slot in self.devices)
        bit = 1<<slot
        keys = self.devices.pop(slot)
        self.mask &= ~bit
        for point in keys:
            yes,no = self.live[point]
            if (yes|no)==bit:
                del self.live[point]
            else:
                self.live[point] = yes&~bit,no&~bit


def cold(facts,mask):
    state = {}
    for i,records in enumerate(facts):
        if mask&(1<<i):
            for key,is_positive in records.items():
                row = state.get(key,(0,0))
                rest = [*row]
                rest[int(not is_positive)] += 1<<i
                state[key] = tuple(rest)
    return state


class Channel:
    def __init__(self):
        self.seq = [0]*3
        self.meter = defaultdict(Counter)
        self.clocks = defaultdict(lambda:[0,0])

    def connect(self,stack):
        tick = h.now()
        self.workers = [stack.enter_context(Popen(
                        [sys.executable,"-B",str(HERE/"device.py")],stdin=PIPE,stdout=PIPE))
                        for _ in range(3)]
        for worker in self.workers:
            check(d.receive(worker.stdout)==(0,d.READY,b""))
            self.meter["ready"].update(replies=d.HEADER.size,calls=1)
        self.charge("startup",tick)

    def charge(self,tag,tick):
        spent = h.elapsed(tick)
        self.clocks[tag][0]+=spent[0]
        self.clocks[tag][1]+=spent[1]

    def request(self,slot,verb,data=b""):
        tick = h.now()
        self.seq[slot] += 1
        worker = self.workers[slot]
        qty = d.send(worker.stdin,self.seq[slot],verb,data)
        seq,tag,reply = d.receive(worker.stdout)
        check((seq,tag)==(self.seq[slot],verb) and bool(reply)==(verb==d.JOIN))
        self.charge(OPS[verb],tick)
        self.meter[OPS[verb]].update(calls=1,requests=qty,replies=d.HEADER.size+len(reply),
                                 request_body=len(data),reply_body=len(reply))
        return reply

    def shutdown(self):
        for j in range(3):
            self.request(j,d.QUIT)
        tick = h.now()
        for proc in self.workers:
            check(proc.wait()==0)
        self.charge("exit",tick)


def assembly(channel,blobs):
    # One fresh eight-label wire per physical slot, retained for six admission orders.
    reference = []
    for i,raw in enumerate(blobs):
        channel.request(i,d.LOAD,raw)
        reference.append(tuple((k,y==2) for k,y in fit.decode(raw)))
    expected = [tags(x) for x in reference]
    live = Ledger()
    covered = set()
    trace = sha256()
    actual = [None]*3
    for order in ORDERS:
        check(not live.mask and not live.live)
        for slot in (*order,*reversed(order)):
            if live.mask&(1<<slot):
                channel.request(slot,d.DROP)
                tick = h.now()
                live.drop(slot)
                channel.charge("subtract",tick)
                stamp = ""
            else:
                reply = channel.request(slot,d.JOIN)
                tick = h.now()
                live.join(slot,reply)
                channel.charge("insert",tick)
                tick = h.now()
                seen = decode(reply)
                check(seen==reference[slot] and live.devices[slot]==expected[slot])
                if actual[slot] is not None:
                    check(actual[slot]==seen)
                actual[slot] = seen
                stamp = sha256(reply).hexdigest()
                channel.charge("compare",tick)
            tick = h.now()
            fallback = cold(expected,live.mask)
            channel.charge("cold",tick)
            check(live.live==fallback)
            trace.update(encoded([slot,live.mask,stamp]))
            covered.add(live.mask)
        check(not live.mask and not live.devices and not live.live)
    check(covered==set(range(8)))
    for slot in range(3):
        channel.request(slot,d.CLEAR)
    return actual,trace.hexdigest()


def assemble(channel,packages):
    active = []
    trace = sha256()
    direct = sha256()
    for scope,keys in fit.orders(True):
        if scope!="ART/three":
            continue
        blobs = [packages[key] for key in keys]
        records,stamp = assembly(channel,blobs)
        direct.update(encoded([keys,[sha256(buf).hexdigest() for buf in blobs]]))
        trace.update(encoded([keys,stamp]))
        active.append((keys,records))
    check(len(active)==468)
    return active,dict(source=direct.hexdigest(),received=trace.hexdigest(),models=len(active))


def children():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return int((u.ru_utime+u.ru_stime)*1e9)


def run(repo):
    start = h.now()
    register = (fit.HERE/"models.json").read_bytes()
    profiles = json.loads(register)
    before = children()
    _,_,cases = fit.split.run(repo)
    original = fit.historical(repo)
    times = dict(original=h.elapsed(start))
    summary,inputs = {},{}
    channel = Channel()
    with ExitStack() as stack:
        channel.connect(stack)
        for intent,(allowed,valid) in cases.items():
            tick = h.now()
            local,scope = fit.lessons(repo,allowed)
            check(scope==profiles["folds"][intent]["scope"])
            summary[intent],inputs[intent] = {},{}
            times[intent] = dict(train=h.elapsed(tick))
            for mode,records in local.items():
                tick = h.now()
                pack = {**original,**records}
                registration,_ = fit.register(pack,True)
                check(registration==profiles["folds"][intent][mode])
                times[intent][mode+"_control"] = h.elapsed(tick)
                tick = h.now()
                decoded,receipt = assemble(channel,pack)
                inputs[intent][mode] = decoded
                summary[intent][mode] = receipt
                times[intent][mode+"_circuit"] = h.elapsed(tick)
        channel.shutdown()
    tick = 468*6*3
    meter = dict(channel.meter)
    check(meter["clear"]["calls"]==meter["load"]["calls"]==tick)
    check(meter["join"]["calls"]==meter["drop"]["calls"]==tick*6)
    check(meter["join"]["reply_body"]==6*(meter["load"]["request_body"]-23*tick))
    wire = sum(x["requests"]+x["replies"] for x in meter.values())
    stamps = {k:sha256((HERE/k).read_bytes()).hexdigest()
              for k in ("PLAN.md","device.py","transfer.py","test_transfer.py")}
    log = dict(source=sha256(register).hexdigest(),files=stamps,folds=summary,bytes=wire,
               meter=meter,changes=2*tick*6,models=tick//3)
    return log,dict(times,workers_cpu=children()-before,phases=dict(channel.clocks),
                    total=h.elapsed(start)),inputs,cases


if __name__=="__main__":
    check(len(sys.argv)==3)
    fit.fit.t.deliver(*run(Path(sys.argv[2]))[:2])
