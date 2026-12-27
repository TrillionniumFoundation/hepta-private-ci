"""Rebuild source positions, pipe receipts, and direct coalition decisions from raw archives."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import json
import sys

from prefix import encoded,root
from ..student_teacher_crossfew import audit as retail

HERE,check = Path(__file__).parent,retail.check
AXES = {"sources":"ART","teachers":retail.NAMES}
ORDER = list(permutations(range(3)))


def compact(rows):
    # Independently construct the one-bit labels and role prefixes as received.
    parts = [bytes([sum(2**i for i,(_,y) in enumerate(rows) if y>=2)])]
    for keys,y in rows:
        b = keys[-1]
        parts += [bytes([len(b)]) if len(b)<=255 else b"\0"+len(b).to_bytes(2,"big"),b]
    return sha256(b"".join(parts)).hexdigest()


def paths(shards,receipt):
    layout,digest = sha256(),sha256()
    parts = {k:compact(v) for k,v in shards.items()}
    old = {k:retail.serialize(v) for k,v in shards.items()}
    size,summary = 0,[]
    for letters in permutations("ART"):
        for panel in range(1,14):
            for teachers in ORDER:
                positions = tuple(({"A":0,"R":panel,"T":14}[letter],teachers[j],j)
                                  for j,letter in enumerate(letters))
                size += sum(len(old[k]) for k in positions)
                layout.update(encoded([positions,[sha256(old[k]).hexdigest() for k in positions]]))
                series = sha256()
                for order in ORDER:
                    current = 0
                    for j in order+order[::-1]:
                        current ^= 1<<j
                        stamp = parts[positions[j]] if current&(1<<j) else ""
                        series.update(encoded([j,current,stamp]))
                    check(current==0)
                digest.update(encoded([positions,series.hexdigest()]))
                summary.append((tuple(positions[letters.index(k)] for k in "ART"),
                                tuple(positions[teachers.index(t)] for t in range(3))))
    check(layout.hexdigest()==receipt["source"] and digest.hexdigest()==receipt["received"])
    check(len(summary)==receipt["models"]==468)
    return summary,size


def formulas(shards,layouts):
    index = {}
    for tag,items in shards.items():
        store = [dict() for layer in range(6)]
        for keys,y in items:
            for j,k in enumerate(keys):
                store[j][k] = store[j].get(k,True) and y>=2
        index[tag] = store

    @lru_cache(None)
    def outcomes(keys):
        matches = {}
        for key,levels in index.items():
            rank = next((i for i in range(5,-1,-1) if keys[i] in levels[i]),None)
            matches[key] = (0 if rank is None else
                            1+rank if levels[rank][keys[rank]] else -1-rank)
        both = []
        for axis in range(2):
            types = Counter()
            for i,row in enumerate(layouts):
                types[tuple(matches[k] for k in row[axis])] += 2**i
            alerts = [0]*8
            for statuses,mask in types.items():
                for subset in range(1,8):
                    longest = max(abs(v) for j,v in enumerate(statuses) if subset&(1<<j))
                    if longest and all(v!=-longest for j,v in enumerate(statuses) if subset&(1<<j)):
                        alerts[subset]+=mask
            both.append(tuple(alerts))
        check(both[0][7]==both[1][7])
        return tuple(both)
    return outcomes


def report(items):
    return sha256(json.dumps(items,default=str,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def direct(cases):
    # Average the six explicit orders. No compressed transition indexing is used.
    visits = Counter()
    all_masks = [0]*8
    for (masks,y),count in cases.items():
        for subgroup,out in enumerate(masks):
            all_masks[subgroup]+=count*out.bit_count()*(4 if y>=2 else -1)
        for order in ORDER:
            initial = 0
            for rank,member in enumerate(order):
                after = initial|(1<<member)
                rising = (masks[after]&~masks[initial]).bit_count()*count
                falling = (masks[initial]&~masks[after]).bit_count()*count
                improves,harm = ((5,2) if y<=1 else (0,3) if y==2 else (1,4))
                for stage in (rank,3):
                    visits[member,stage,improves] += rising
                    visits[member,stage,harm] += falling
                initial = after
    n = cases.total()*468
    values = [F(c,n) for c in all_masks]
    actions = []
    for who in range(3):
        credit = []
        for r in range(4):
            factors = [F(visits[who,r,k],n*(6 if r==3 else 2)) for k in range(6)]
            a,b,c,d,e,f = factors
            credit.append(factors+[4*(a+b-d-e)+c-f,a+b+f-c-d-e])
        actions.append(credit)
    check(sum(c[3][6] for c in actions)==values[-1])
    return values,actions


def columns(events):
    return [sum(v,F(0))/len(events) for v in zip(*events,strict=True)]


def calculate(task_table,axis):
    rows = [task_table[k] for k in sorted(task_table)]
    numbers = columns([row[0] for row in rows])
    parts = {}
    for i,name in enumerate(AXES[axis]):
        parts[name] = {}
        for j,stage in enumerate(("single","second","last","shapley")):
            changes = [x[1][i][j] for x in rows]
            score = [x[6] for x in changes]
            checks = [sum(x>0 for x in score),sum(x==0 for x in score),
                      sum(x<0 for x in score),min(score),max(score)]
            parts[name][stage] = columns(changes)+checks
    return dict(tasks=len(rows),proof=report(rows),values=numbers,parts=parts,
                excess=numbers[-1]-sum(numbers[i] for i in (1,2,4)))

def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    blob = (HERE/"results.json").read_bytes()
    published = json.loads(blob)
    raw = (HERE/"actions.json").read_bytes()
    receipt = json.loads(raw)
    wire = (HERE/"transfer.json").read_bytes()
    transport = json.loads(wire)
    original = (retail.HERE/"models.json").read_bytes()
    check(sha256(original).hexdigest()==transport["source"])
    check(sha256(raw).hexdigest()==published["files"])
    check(sha256(wire).hexdigest()==receipt["transfer"])
    for manifest in (receipt,transport):
        for file,expected in manifest["files"].items():
            check(sha256((HERE/file).read_bytes()).hexdigest()==expected)
    fixed = retail.source(repo)
    raw_tapes,folds = retail.split(repo)
    meter = 0
    completed = 0
    studies = {}
    for mode,tapes in raw_tapes.items():
        results = {t:{axis:{} for axis in AXES} for t in retail.NAMES}
        overview = {t:{axis:{} for axis in AXES} for t in retail.NAMES}
        passed = {axis:{k:Counter() for k in names} for axis,names in AXES.items()}
        for scope,(allowed,testing) in folds.items():
            metadata = json.loads(original)["folds"][scope]["scope"]
            shards = {**fixed,**retail.lessons(tapes,allowed,metadata)}
            layouts,volume = paths(shards,transport["folds"][scope][mode])
            meter += volume
            predict = formulas(shards,layouts)
            for t,name in enumerate(retail.NAMES):
                checkpoints = receipt["modes"][name][mode][scope]
                trace = sha256()
                n = 0
                book = {item:{} for item in AXES}
                for key in sorted(testing):
                    records = [Counter(),Counter()]
                    for trial in range(4):
                        for ids,y in tapes[t][key,trial]:
                            pair = predict(ids)
                            trace.update(encoded([n,ids[0],ids[-1].hex(),root(pair)]))
                            for j in (0,1):
                                records[j][pair[j],y]+=1
                            n+=1
                    for axis,events in zip(AXES,records,strict=True):
                        book[axis][key] = direct(events)
                check(n==checkpoints["count"] and trace.hexdigest()==checkpoints["seal"])
                completed += n
                for axis,data in book.items():
                    result = calculate(data,axis)
                    results[name][axis][scope] = result
                    overview[name][axis].update(data)
                    for tag,c in result["parts"].items():
                        passed[axis][tag].update(shapley=int(c["shapley"][6]>0),
                                                 last=int(c["last"][6]>0),each=int(c["last"][10]==0))
            del predict
        for name in retail.NAMES:
            for axis,cases in overview[name].items():
                check(len(cases)==114)
                results[name][axis]["all"] = calculate(cases,axis)
        studies[mode] = dict(studies=results,passes=passed)
    expected = 3*468*6
    check(transport["models"]==expected//3 and transport["changes"]==12*expected)
    # Each deployment includes one load, one clear and twelve changes per device.
    headers = 7*(2*expected*14+3+2*3)
    check(transport["bytes"]==headers+meter+(meter-23*expected)*6)
    check(report(studies)==published["exact"] and retail.archive.render(studies)==published["results"])
    return dict(source=sha256(blob).hexdigest(),steps=completed,axes=len(AXES),
                arrivals=transport["changes"],tasks=114*2*2*3,
                digest=report(studies)),dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    record,clock = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,indent=2,sort_keys=True),file=f)
    print(json.dumps(record,indent=2,sort_keys=True))
