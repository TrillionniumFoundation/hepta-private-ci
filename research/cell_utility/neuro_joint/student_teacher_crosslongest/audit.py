"""Record-level crosscheck, with no learner or scoring imports."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from prefix import encoded
from ..student_teacher_crosssuffix import audit as ref
from ..student_teacher_crossreplace import audit as build

HERE = Path(__file__).parent
check = ref.check
LEVELS = ("H","S1","S2","S4","S8","R")
RULES = ("local","pure","two","threshold","anchor","base",*LEVELS)
Z = F(0)


def digest(data):
    return sha256(encoded(data)).hexdigest()


def prepare(repo):
    sources = ref.fresh(repo)
    previous = json.loads((build.HERE/"models.json").read_bytes())
    all_models,joins = build.reconstruct(repo,previous)
    packed,libraries,sizes = [],[],[]
    for idx,(order,_,assignment) in joins.items():
        raw = bytearray()
        table = [defaultdict(list) for level in LEVELS]
        for j,panel in enumerate(order):
            for (d,_),keys,y in sources[panel,int(assignment[j]),j]:
                raw += keys[0].to_bytes(2,"big")+bytes([len(keys[-1]),min(2,y)])+keys[-1]
                for field,k in zip(table,keys,strict=True):
                    field[k].append((j,d,y>=2))
        packed.append([len(raw),sha256(raw).hexdigest()])
        sizes.append(len(raw))
        libraries.append(table)
    register = json.loads((HERE/"models.json").read_bytes())
    check(digest(packed)==register["packets"])
    return all_models,joins,libraries,sizes


def status(row,d):
    if not row:
        return 0
    if not all(y for j,origin,y in row):
        return 1
    if not any(origin==d for j,origin,y in row):
        return 2
    return 4 if len({j for j,origin,y in row})>=2 else 3


def lookup(states,flags,threshold):
    bits = [0]*12
    origins = [0]*7
    for i,table in enumerate(flags):
        codes = [col.get(x,0) for col,x in zip(table,states,strict=True)]
        slot = 6
        while slot and not codes[slot-1]:
            slot -= 1
        kind = codes[slot-1] if slot else 0
        allow = threshold[i]
        conditions = [kind in (3,4),kind in (2,3,4),kind==4,
                      allow and kind in (3,4),allow and codes[0]>=3,allow]
        conditions.extend(k in (3,4) for k in codes)
        origins[slot] += 2**i
        for j,ok in enumerate(conditions):
            if ok:
                bits[j] += 2**i
    return digest([bits,origins]),bits,origins


def labels(repo,d,models,tables,lock):
    cache,threshold = {},{}
    flags = [[{k:status(row,d) for k,row in f.items()} for f in t] for t in tables]
    cases = defaultdict(Counter)
    sequence = sha256()
    n = 0
    for _,user,episodes in ref.base.old.material(repo,d,False):
        for episode in episodes:
            for ids,y in ref.split(ref.base.history(d,episode)):
                coarse,key = ids[0],ids[-1]
                if coarse not in threshold:
                    threshold[coarse] = [build.predict(model,coarse)[1][1] for model in models]
                if key not in cache:
                    cache[key] = lookup(ids,flags,threshold[coarse])
                sequence.update(encoded([n,key.hex(),cache[key][0]]))
                cases[user][key,y] += 1
                n += 1
    check(sequence.hexdigest()==lock["signature"] and n==lock["steps"])
    return cache,cases


def validate(ids,cache,cases,profile):
    mask = sum(1<<i for i in ids)
    n = len(ids)
    moments = Counter()
    eligible = defaultdict(Counter)
    for group in cases.values():
        moments.update(group)
    target = Counter()
    depth = Counter()
    for (key,y),count in moments.items():
        target[y] += count
        _,actions,slices = cache[key]
        for j,v in enumerate(slices):
            depth[j] += count*(mask&v).bit_count()
        for j,v in enumerate(actions):
            eligible[j][key] = (mask&v).bit_count()
    total = sum(target.values())
    lengths = ("missing",*LEVELS)
    for j,tag in enumerate(lengths):
        check(round(depth[j]/(n*total),10)==profile["lengths"][tag])
    for j,policy in enumerate(RULES):
        diff,fees,touches = [],[],[]
        noticed = Counter()
        for tasks in cases.values():
            missed = active = emitted = 0
            denom = sum(tasks.values())*n
            for (key,y),count in tasks.items():
                num = count*eligible[j][key]
                noticed[y] += num
                emitted += num
                if y>=2:
                    missed += count*n*4
                    active += (count*n-num)*4
                else:
                    active += num
            diff.append(F(missed-active,denom))
            fees.append(F(active,denom))
            touches.append(F(emitted,denom))
        amount,unit = sum(diff,Z)/len(diff),sum(touches,Z)/len(diff)
        op,hand = F(noticed[2],n),F(noticed[3],n)
        fp = F(noticed[0]+noticed[1],n)
        candidate = dict(cost=sum(fees,Z)/len(fees),saving=amount,alerts=unit,op=op,
                         handoff=hand,fp=fp,fp1000=1000*fp/total,
                         recall=(op+hand)/(target[2]+target[3]),
                         action_recall=op/target[2],transfer_recall=hand/target[3],
                         possible_fee=amount/unit if unit else None,wins=sum(d>0 for d in diff),
                         losses=sum(d<0 for d in diff),ties=diff.count(Z),
                         best=max(diff),worst=min(diff))
        expected = profile["policies"][policy]
        check(set(expected)==set(candidate))
        for item,value in candidate.items():
            check(expected[item]==(None if value is None else round(float(value),10)))
    return len(RULES)*len(expected)


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    raw = (HERE/"results.json").read_bytes()
    scores = json.loads(raw)
    actions = (HERE/"actions.json").read_bytes()
    check(scores["lock"]==sha256(actions).hexdigest())
    models,joins,tables,sizes = prepare(repo)
    output = {}
    for d,lock in json.loads(actions)["summary"].items():
        fixtures,samples = labels(repo,d,models,tables,lock)
        groups = defaultdict(list)
        for j,(panel,_,assignment) in joins.items():
            k = sum((n!=0)==(d=="airline") for n in panel)
            role = {"000":"gpt","111":"claude","222":"o4"}.get(assignment,"three")
            groups[f"{k}/{role}"].append(j)
        checked = 0
        for name,ids in groups.items():
            view = scores["domains"][d]["profiles"][name]
            check(round(sum(sizes[i] for i in ids)/len(ids),10)==view["bytes"])
            checked += validate(ids,fixtures,samples,view)
        output[d] = dict(checked=checked,paths=len(groups)*7,states=len(fixtures))
    return dict(source=sha256(raw).hexdigest(),receipts=output),dict(total=[
                      process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    records,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(records,sort_keys=True,indent=2))
