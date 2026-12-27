"""Independently verify full-column primal and dual inequalities, without a solver."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, permutations
import json
from pathlib import Path
import sys
from time import process_time_ns, perf_counter_ns
from struct import unpack
import numpy as np
from ..student_teacher_crossdeadline.audit import events, check, digest

HERE = Path(__file__).parent
D = HERE.parent/"student_teacher_crossdeadline"
PROGRAM = HERE/"results.json"
ORDER = tuple(permutations(range(3)))
ZERO = F(0)


def ledger(repo,packet,ledger):
    source = json.loads((HERE/"support.json").read_bytes())
    controls = json.loads((D/"pair.json").read_bytes())
    check(digest(packet)==source["packet"] and digest(ledger)==json.loads((D/"actions.json").read_bytes())["ledger"])
    raw = events(repo)
    digestor, joined = sha256(b"RCH1"), sha256()
    index = 0
    packed = []
    with packet.open("rb") as data, ledger.open("rb") as tape:
        check(data.read(4)==b"HED1" and tape.read(4)==b"DLC1")
        for panel in source["cases"]:
            n,u,m = unpack("<IIH",data.read(10))
            check((n,u,m)==unpack("<IIH",tape.read(10)))
            positions = data.read(2*n)
            check(positions==tape.read(2*n))
            data.seek(2*n,1)
            prior = np.frombuffer(tape.read(u*63),np.uint8).reshape(u,9,7)
            opportunities = np.zeros((u,9,5),dtype=np.uint8)
            opportunities[:,:,:3] = prior[:,:,[6,1,2]]
            for _ in range(m):
                data.seek(1,1)
                example = np.frombuffer(data.read(168),np.uint8).reshape(6,4,7)
                req = np.frombuffer(data.read(6*u),np.uint8).reshape(u,6)
                data.seek(u,1)
                i,j,_ = ORDER[index%6]
                parity = (index//6)%2
                index += 1
                for phase in (3,5):
                    ids = ([x for x in range(6) if x//2!=j and x%2!=parity] if phase==3
                           else [x for x in range(6) if x!=2*i+parity])
                    bucket = j if phase==3 else 3+2*i+parity
                    bits = np.zeros(145,dtype=np.uint8)
                    for row in example[ids].reshape(-1,7):
                        bits[row[:6]] |= 2 if row[6] else 1
                    levels = bits[req]
                    opportunities[:,bucket,3] += (levels==1).any(axis=1)
                    opportunities[:,bucket,4] += (levels%2).any(axis=1)
            digestor.update(opportunities)
            mode,intent = panel["mode"],panel["intent"]
            saved = raw[intent]
            labels = bytes(row[4 if mode=="service_lookup" else 5] for row in saved)
            joined.update(positions)
            joined.update(labels)
            keys = sorted({x[0] for x in saved})
            signed = np.zeros((3,len(keys),u),dtype=np.int64)
            sizes = np.zeros((3,len(keys)),dtype=np.int64)
            target = np.zeros((3,4,u),dtype=np.int64)
            for event,x,y in zip(saved,np.frombuffer(positions,"<u2"),labels,strict=True):
                t,k = event[2],keys.index(event[0])
                signed[t,k,x] += -1 if y<2 else 4
                sizes[t,k] += 1
                target[t,y,x] += 1
            packed.append((mode,intent,opportunities,signed,sizes,target))
        check(not tape.read(1) and not data.read(1) and index==2808)
    check(digestor.hexdigest()==source["archive"] and joined.hexdigest()==controls["paired"])
    return packed


def priced(a,counts):
    return [sum((F(int(a[t,j]),int(counts[t])) for t in np.nonzero(a[:,j])[0]),ZERO)
            for j in range(a.shape[1])]


def check_one(a,counts,b,target,cap,caption,record):
    lo,hi,safe,lower,upper = map(F,caption[:5])
    denom = 468*len(counts)
    check(lo==sum(b[j]*int(cap[j]) for j in range(len(cap)))/denom)
    usable = [int(i) for i in np.where((cap>0)&(a.max(axis=0)>0))[0]]
    check(hi==sum((b[j]*int(cap[j]) for j in usable if b[j]>0),ZERO)/denom)
    check(safe==sum((b[j]*int(cap[j]) for j in usable if (a[:,j]>=0).all()),ZERO)/denom)
    check(caption[7:]==[int(target[2]@cap),int(target[3]@cap),int((target[0]+target[1])@cap)])
    trail = []
    initial = list(usable)
    while usable:
        bad = [int(i) for i in np.where(a[:,usable].max(axis=1)<=0)[0]]
        eliminate = [j for j in usable if np.any(a[bad,j]<0)]
        if not eliminate:
            break
        trail.append((bad,eliminate))
        usable = [x for x in usable if x not in eliminate]
    check(record["cuts"]==[len(group) for _,group in trail] and len(usable)==caption[6])
    if caption[5]=="direct":
        z = {j:F(int(cap[j])) for j in usable if b[j]>0}
        dual = {}
    else:
        z = {j:F(v) for j,v in record["policy"]}
        dual = {j:F(v) for j,v in record["deltas"]}
    check(set(z)<=set(usable) and all(0<=v<=int(cap[j]) for j,v in z.items()))
    check(all(0<=i<len(a) and y>=0 for i,y in dual.items()))
    for t in range(len(a)):
        check(sum(v*int(a[t,j]) for j,v in z.items())>=0)
    primal = sum((b[j]*v for j,v in z.items()),ZERO)/denom
    check(max(safe,primal)==lower)
    # Complete the multipliers backwards. At a removed column the affected
    # rows are nonpositive, and on all surviving columns they are exactly zero.
    def cost(j):
        return b[j]+sum(eta*int(a[i,j]) for i,eta in dual.items() if a[i,j])
    for rows,removed in reversed(trail):
        shift = max([ZERO]+[cost(j)/(-int(a[rows,j].sum())) for j in removed])
        if shift:
            for i in rows:
                if a[i,removed].min()<0:
                    dual[i] = dual.get(i,ZERO)+shift
    # All other columns have no positive entries, including in the dual sum.
    check(all(cost(j)<=0 for j in set(initial)-set(usable)))
    absolute = sum((max(ZERO,cost(j))*int(cap[j]) for j in initial),ZERO)/denom
    check(absolute==upper and upper==lower)
    return len(dual),initial


def small(a,initial):
    if not initial:
        return []
    check(len(initial)==2)
    columns = a[:,initial]
    rows = [tuple(map(int,row)) for row in columns if max(row)<=0 and min(row)<0]
    for count in (1,2):
        for selected in combinations(rows,count):
            if max(map(sum,zip(*selected)))<0:
                return selected
    raise ArithmeticError("task certificate not found")


def gates(x,phase):
    span = x[:,:3] if phase==3 else x[:,3:]
    for i in range(1<<span.shape[1]):
        bits = np.array([1-(i>>j&1) for j in range(span.shape[1])])
        yield "hard"+str(i),span[:,:,0]@bits
    for k,tag in enumerate(("confirmed","cold","some_pure","some_positive"),1):
        yield tag,span[:,:,k].astype(np.int64).sum(axis=1)
    yield "unrestricted",np.full(len(x),468,dtype=np.int64)


def verify(repo,packet,ledger_path,witness):
    prior = json.loads(PROGRAM.read_bytes())
    check(digest(witness)==prior["exact"])
    tests,mini = Counter(),{}
    max_size=0
    with witness.open("r") as lines:
        for mode,intent,opportunities,signed,sizes,labels in ledger(repo,packet,ledger_path):
            for phase in (3,5):
                for i,name in enumerate(("gpt","claude","o4","shared")):
                    key=f"{name}/{intent}/{phase}"
                    a = signed[i] if i<3 else signed.reshape(-1,len(opportunities))
                    n = sizes[i] if i<3 else sizes.ravel()
                    y = labels[i] if i<3 else labels.sum(axis=0)
                    price = priced(a,n)
                    for rule,cap in gates(opportunities,phase):
                        ids=json.loads(next(lines))
                        check(ids[:3]==[mode,key,rule])
                        caption,proof=ids[3:]
                        display=[round(float(F(x)),10) for x in caption[:5]]+caption[5:]
                        check(prior["tables"][mode][key][rule]==display)
                        num,cols = check_one(a,n,price,y,cap,caption,proof)
                        max_size=max(max_size,num)
                        tests[caption[5]] += 1
                        if mode=="service_lookup" and key=="gpt/service_issue/5" and rule in ("hard0","cold"):
                            mini[rule]=dict(tasks=small(a,cols),columns=len(cols),macro=caption[1])
        check(not lines.read(1))
    return dict(files={k:digest(HERE/k) for k in ("audit.py","results.json")},checked=tests,
                largest_dual=max_size,small=mini)


if __name__=="__main__":
    check(len(sys.argv)==6)
    cpu,wall=process_time_ns(),perf_counter_ns()
    result=verify(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
