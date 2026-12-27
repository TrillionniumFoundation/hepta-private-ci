"""Matched archived training. Teacher keys are used only to construct a fold."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import permutations,product
from pathlib import Path
from struct import Struct
import json
import sys
from types import SimpleNamespace

from prefix import encoded,root
from . import split
from ..student_teacher_crosssuffix import audit as archive

HERE,h,check,task = split.HERE,split.h,split.check,split.task
fit = task.a.fit
MODES = ("service_lookup","lookup")
CHOICES = ("000","111","222")+tuple("".join(x) for x in permutations("012"))
SMALL = ("T","AR")
LENGTH = Struct(">H")


def encode(rows):
    check(len(rows)==8)
    buffer = bytearray()
    for keys,y in rows:
        n = len(keys[-1])
        check(0<n<65536)
        if n>255:
            buffer += fit.HEADER.pack(keys[0],0,y)+LENGTH.pack(n)
        else:
            buffer += fit.HEADER.pack(keys[0],n,y)
        buffer += keys[-1]
    if all(len(k[-1])<256 for k,_ in rows):
        check(fit.encode(rows)==buffer)
    return bytes(buffer)


def decode(packet):
    events = []
    pos = 0
    while pos<len(packet):
        state,n,y = fit.HEADER.unpack_from(packet,pos)
        pos += fit.HEADER.size
        if not n:
            n = LENGTH.unpack_from(packet,pos)[0]
            check(n>255)
            pos += 2
        check(pos+n<=len(packet) and state<1440 and y<=2)
        state = SimpleNamespace(history=state,roles=packet[pos:pos+n])
        events.append((fit.old.identifiers(state),y))
        pos += n
    check(len(events)==8)
    return events


def historical(repo):
    shards = archive.fresh(repo)
    data = {}
    for key,records in shards.items():
        rows = [(tuple(keys),min(2,y)) for _,keys,y in records]
        msg = encode(rows)
        check(decode(msg)==rows)
        data[key] = msg
    catalog = []
    for group,mask,teachers in fit.t.ORDERS:
        packet = b"".join(data[group if mask&(1<<j) else 0,int(t),j]
                          for j,t in enumerate(teachers))
        catalog.append([len(packet),sha256(packet).hexdigest()])
    registered = json.loads((fit.HERE/"models.json").read_bytes())
    check(registered["packets"]==root(catalog) and len(data)==126)
    return data


def slots(pool):
    common = {key:min(len(pool[t][key]) for t in range(3)) for key in pool[0]}
    ordered = sorted((i,trial,task) for (task,trial),n in common.items() for i in range(n))
    return [(task,trial) for _,trial,task in ordered[:24]],sum(common.values())


def select(pool,sequence):
    selected = {}
    cohort = Counter(sequence)
    used = set()
    for teacher in range(3):
        for j in range(3):
            records = []
            for n in range(j,24,3):
                key = sequence[n]
                history = pool[teacher][key]
                chosen = (2*sequence[:n].count(key)+1)*len(history)//(2*cohort[key])
                check((teacher,key,chosen) not in used)
                used.add((teacher,key,chosen))
                identifiers,y = history[chosen]
                records.append((identifiers,min(2,y)))
            packet = encode(records)
            check(decode(packet)==records)
            selected[14,teacher,j] = packet
    check(len(used)==72)
    return selected


def project(messages,mode,meter):
    def record(history,prefix):
        return fit.old.identifiers(SimpleNamespace(history=history,roles=prefix))
    stream = task.adapt(messages,mode=="service_lookup",meter)
    return task.src.stream(stream,"lookup",record,meter)


def lessons(repo,train):
    # No fold uses a task family, outcome or prior estimate from a previous fold.
    bank = {mode:{} for mode in MODES}
    counters = {}
    for i,name in enumerate(task.src.TEACHERS):
        loaded,_ = task.src.read(repo,name)
        allowed = {key:loaded[key] for key in train}
        del loaded
        counters[name] = {}
        for mode in MODES:
            meter = Counter()
            events = {}
            for key,episodes in allowed.items():
                for trial,records in episodes.items():
                    events[key,trial] = project(records,mode,meter)
            bank[mode][i] = events
            counters[name][mode] = dict(meter)
        del allowed
    output = {}
    chosen,count = slots(bank[MODES[0]])
    for mode,examples in bank.items():
        check(slots(examples)==(chosen,count))
        output[mode] = select(examples,chosen) if len(chosen)==24 else {}
    return output,dict(keys=len(train),streams=4*len(train),common=count,slots=len(chosen),
                     assigned_tasks=len({k for k,t in chosen}),assigned_trials=len(set(chosen)),
                     slots_digest=root(chosen),inventory=counters)

def orders(available):
    layouts = [("".join(sorted(tags)),tags) for tags in product("ART",repeat=3)]
    layouts.extend((scope,tuple(t if t in scope else "-" for t in tags))
                   for scope in SMALL for tags in permutations("ART"))
    for scope,tags in layouts:
        if not available and "T" in scope:
            continue
        for panel in range(1,14):
            idx = {"A":0,"R":panel,"T":14}
            for school in CHOICES:
                wires = tuple((idx[name],int(school[j]),j) for j,name in enumerate(tags) if name!="-")
                group = {"000":"gpt","111":"claude","222":"o4"}.get(school,"three")
                yield scope+"/"+group,wires


def register(packages,available):
    tables = {key:decode(msg) for key,msg in packages.items()}
    layers = [[defaultdict(int),defaultdict(int)] for _ in fit.old.LEVELS]
    heads = []
    signature = sha256()
    used = Counter()
    costs = defaultdict(list)
    groups = Counter()
    for i,(name,wires) in enumerate(orders(available)):
        payload = b"".join(packages[k] for k in wires)
        count = 8*len(wires)
        check(count==8*len(name.split("/")[0]))
        costs[name].append(len(payload))
        used[name] += 1
        groups[name] |= 1<<i
        signature.update(encoded([name,count,len(payload),sha256(payload).hexdigest()]))
        total = [0,0]
        family,broad,fine = [defaultdict(lambda:[0,0]) for _ in range(3)]
        for identity in wires:
            for keys,y in tables[identity]:
                key = keys[0]
                for hist in (total,family[key//288],broad[key//48],fine[key]):
                    hist[0] += int(y>=2)
                    hist[1] += 1
                for k,(seen,negative) in zip(keys,layers,strict=True):
                    seen[k] |= 1<<i
                    if y<2:
                        negative[k] |= 1<<i
        check(total[1]==count)
        heads.append((total,dict(family),dict(broad),dict(fine)))
    check(len(heads)==(4563 if available else 1638))
    check(sum(groups.values())==(1<<len(heads))-1)
    entries = {name:dict(cold=sum(rows),min=min(rows),max=max(rows),models=len(rows))
               for name,rows in costs.items()}
    evidence = dict(bytes=sum(map(len,packages.values())),shards=len(packages),
                    count=len(heads),prices=entries,signature=signature.hexdigest())
    return evidence,(layers,heads,groups)


def run(repo):
    start = h.now()
    lock = (HERE/"split.json").read_bytes()
    bound,_,choices = split.run(repo)
    check(json.loads(lock)==bound)
    stages = dict(split=h.elapsed(start))
    tic = h.now()
    packets = historical(repo)
    stages["source"] = h.elapsed(tic)
    records,machine = {},{}
    for tag,(train,test) in choices.items():
        tick = h.now()
        local,scope = lessons(repo,train)
        stages[tag] = dict(read=h.elapsed(tick))
        records[tag] = dict(scope=scope)
        machine[tag] = {}
        for mode,data in local.items():
            tick = h.now()
            check(data.keys().isdisjoint(packets))
            entry,body = register({**packets,**data},bool(data))
            records[tag][mode] = entry
            machine[tag][mode] = body
            stages[tag][mode] = h.elapsed(tick)
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in
             ("split.json","train.py","test_train.py")}
    return dict(files=files,folds=records),dict(stages,total=h.elapsed(start)),choices,machine


if __name__=="__main__":
    check(len(sys.argv)==3)
    fit.t.deliver(*run(Path(sys.argv[2]))[:2])
