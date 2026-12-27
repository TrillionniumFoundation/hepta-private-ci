"""Reconstruct the native byte fixture, status changes, and every timed output checksum."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crosscoalition import audit as ref

HERE,check = Path(__file__).parent,ref.check
ORDERS = list(permutations(range(3)))
LOADS = (-2,-1,0,1,16,64)
ALGORITHMS = ("edit","cold","direct","cold_mean","warm_mean","step","cached")


def unsigned(n,k):
    return n.to_bytes(k,"little")


def histories(cases,testing):
    indexed = {}
    plain = []
    sessions = []
    for t in range(3):
        for k in sorted(testing):
            for j in range(4):
                request = []
                for ids,_ in cases[t][k,j]:
                    request.append(indexed.setdefault(ids,len(indexed)))
                plain.append((k,j,t,request))
    for _,_,_,sequence in sorted(plain):
        sessions.append(sequence)
    ordered = [r for sequence in sessions for r in sequence]
    mixed = [sequence[h] for h in range(max(map(len,sessions)))
             for sequence in sessions if len(sequence)>h]
    check(Counter(ordered)==Counter(mixed))
    return (ordered,mixed),list(indexed)


def states(matrix):
    by_mask = []
    minimum = 1.0
    for mask in range(8):
        values = {}
        for j,records in enumerate(matrix):
            if not mask&(1<<j):
                continue
            for ids,fail in records:
                for code in ids:
                    values[code] = (values.get(code,0.0)+fail)*0.5
        minimum = min(minimum,min((v for v in values.values() if v>0),default=1.0))
        by_mask.append({k:(1 if v==0 else 2) for k,v in values.items()})
    # For each addition edge there are two occurrences per order, including withdrawal.
    changed = 0
    for initial,prior in enumerate(by_mask):
        for slot in range(3):
            if initial&(1<<slot):
                continue
            after = by_mask[initial|(1<<slot)]
            flips = sum(prior.get(key)!=value for key,value in after.items())
            changed+=flips*(2 if initial.bit_count()==1 else 4)
    return changed,minimum


def phases(index):
    seen = []
    for offset in range(6):
        x,y,z = [1<<j for j in ORDERS[(index+offset)%6]]
        seen += [x,x+y,7,x+y,x,0]
    return seen


def feed(signatures,ordinal,requests,expected):
    path = phases(ordinal)
    for order,queue in enumerate(requests):
        for q in (1,16,64):
            offset = (ordinal*17)%(len(queue)-36*q+1)
            trace = signatures[order,q]
            for mask in path:
                for index in queue[offset:offset+q]:
                    trace = (trace*65599+((expected[index]>>mask)&1))%2**64
                offset += q
            signatures[order,q] = trace


def replay(repo):
    local = json.loads((ref.retail.HERE/"models.json").read_bytes())
    archive = json.loads((ref.HERE/"transfer.json").read_bytes())
    references = ref.retail.source(repo)
    material,cases = ref.retail.split(repo)
    signatures = {(i,q):13 for i in range(2) for q in LOADS}
    stream = sha256(b"HED1")
    changed = ordinal = distinct = 0
    smallest = 1.0
    reports = json.loads((HERE/"input.json").read_bytes())
    for report in reports["records"]:
        fold,mode = report["scope"],report["mode"]
        chosen,testing = cases[fold]
        lessons = ref.retail.lessons(material[mode],chosen,local["folds"][fold]["scope"])
        packets = {**references,**lessons}
        profile,_ = ref.paths(packets,archive["folds"][fold][mode])
        oracle = ref.formulas(packets,profile)
        queues,vocab = histories(material[mode],testing)
        stream.update(unsigned(len(queues[0]),4)+unsigned(len(vocab),4)+unsigned(len(profile),2))
        for queue in queues:
            stream.update(b"".join(unsigned(k,2) for k in queue))
        projected = [oracle(ids)[0] for ids in vocab]
        distinct+=len(profile)*len(projected)*8
        for rank,(locations,_) in enumerate(profile):
            lookup = {}
            # The dictionary follows physical arrangement. Encoded shards follow A, R, T.
            encoded = {}
            for where in sorted(locations,key=lambda item:item[2]):
                examples = []
                for x,y in packets[where]:
                    ids = tuple(lookup.setdefault((j,key),len(lookup)+1) for j,key in enumerate(x))
                    examples.append((ids,int(y<2)))
                encoded[where] = examples
            matrix = [encoded[source] for source in locations]
            changes,minimum = states(matrix)
            changed+=changes
            smallest = min(minimum,smallest)
            stream.update(bytes([len(lookup)]))
            for rows in matrix:
                for ids,flag in rows:
                    stream.update(bytes(ids+(flag,)))
            stream.update(bytes(lookup.get((j,key),0) for x in vocab for j,key in enumerate(x)))
            answers = bytes(sum(((m>>rank)&1)<<j for j,m in enumerate(row))
                            for row in projected)
            stream.update(answers)
            feed(signatures,ordinal,queues,answers)
            ordinal+=1
        del oracle
    check(ordinal==2808 and stream.hexdigest()==reports["packet"])
    return dict(changed=changed,min_step=smallest,packet=stream.hexdigest(),
                distinct_queries=distinct),signatures

def validate(report,traces):
    for key,digest in report["source"].items():
        check(sha256((HERE/key).read_bytes()).hexdigest()==digest)
    raw = report["native"]
    check(raw["opportunities"]==76123008 and raw["transitions"]==101088)
    check(raw["max_error"]<2e-15 and raw["status"]==145*(2808+101088))
    samples = defaultdict(list)
    for order,q,r,direction,label,(changes,count,signature,cpu,wall) in raw["runs"]:
        check((order,q) in traces and label in ALGORITHMS)
        check(signature==traces[order,q])
        check(changes==(-1==q)*2808+(q>=0)*101088 and count==max(q,0)*101088)
        samples[order,q,direction,label].append((r,cpu,wall))
    check(len(samples)==168 and len(raw["runs"])==504)
    for (order,q,direction,label),values in samples.items():
        check(sorted(k for k,cpu,wall in values)==[0,1,2])
        middle = [sorted(items)[1] for items in list(zip(*values,strict=True))[1:]]
        check(report["medians"][str(order)][str(q)][label][direction]==middle)
    flags = {}
    for q in LOADS:
        versus = {}
        for method in ALGORITHMS[1:]:
            deltas = []
            for sched in ("0","1"):
                row = report["medians"][sched][str(q)]
                deltas.extend(row[method][i][j]-row["edit"][i][j] for i in (0,1) for j in (0,1))
            versus[method] = min(deltas)>0
        ok = all(versus[k] for k in ALGORITHMS[1:-1])
        check(report["stable"][str(q)]==dict(against=versus,best=ok))
        flags[q] = ok
    return flags


def run(repo):
    starts = process_time_ns(),perf_counter_ns()
    raw = (HERE/"results.json").read_bytes()
    observed = json.loads(raw)
    features,schedules = replay(repo)
    for k in ("changed","min_step","distinct_queries"):
        check(observed["native"][k]==features[k])
    stable = validate(observed,schedules)
    return dict(source=sha256(raw).hexdigest(),summary=features,
                traces=[[a,b,v] for (a,b),v in schedules.items()],stable=stable),dict(
                total=[process_time_ns()-starts[0],perf_counter_ns()-starts[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    entry,elapsed = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(elapsed,sort_keys=True,indent=2),file=f)
    print(json.dumps(entry,sort_keys=True,indent=2))
