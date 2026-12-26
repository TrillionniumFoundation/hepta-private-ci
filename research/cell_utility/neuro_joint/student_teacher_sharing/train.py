"""Run real local workers, lock all policy choices and restore each active-set total."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys
from time import perf_counter_ns

from . import devices as d

n,i,t,check = d.n,d.i,d.t,d.check
HERE = n.HERE
SLOTS = tuple(range(d.COUNT))
MODES = ("fixed_group","per_128","per_2048")
FILES = ("PLAN.md","aggregate.hepta","native.py","devices.py","train.py","test_native.py","test_devices.py",
         "test_train.py","../../replay.rs","../../moments.py","../student_teacher_probe/results.json",
         "../student_teacher_feedback/lock.json","../student_teacher_feedback/selection.json")


def identity():
    for path in ("../student_teacher_feedback/lock.json","../student_teacher_probe/results.json"):
        base = HERE/path
        for name,digest in json.loads(base.read_bytes())["files"].items():
            check(sha256((base.parent/name).read_bytes()).hexdigest()==digest)
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def permutations():
    stream = list(SLOTS)
    result = {"homogeneous":SLOTS,
              "mixed":tuple(a*16+b for b in range(16) for a in range(3))}
    for idx in range(16):
        random = Random(f"feedback-grouping-v1/{idx}")
        order = stream.copy()
        random.shuffle(order)
        result["random_"+str(idx)] = tuple(order)
    check(len(set(result.values()))==18)
    return result


def groups(order,size):
    check(tuple(sorted(order))==SLOTS and size in d.SIZES)
    for j in range(0,len(order),size):
        yield order[j:j+size]


def length(mode,size):
    check(mode in MODES)
    return 2048//size if mode=="fixed_group" else int(mode[4:])


def split(service,kernel,binary,verified):
    audit = {name:([],[]) for name in d.CONDITIONS}
    commitment = []
    for k in d.SIZES:
        block = 2048//k
        slots = [j for j in SLOTS if d.source(j)[1]<k]
        parts = service.query(slots,"reshard",d.SPLIT,k)
        for ci,name in enumerate(d.CONDITIONS):
            table,checks = audit[name]
            received = [d.Block.unpack(parts[16*ci+j],block) for j in range(k)]
            aggregate = kernel.aggregate([v.scores for v in received])
            ref = verified[2048][16*ci]
            check(aggregate==ref.scores)
            for field in ("points","correct","reads","bits"):
                check(sum(getattr(v,field) for v in received)==getattr(ref,field))
            checks.append((tuple(range(len(table),len(table)+k)),aggregate))
            table.extend(v.scores for v in received)
            commitment.append((k,n.winner(aggregate),n.root(aggregate)))
    rust = [n.rust(binary,*audit[name]) for name in d.CONDITIONS]
    return dict(panels=len(commitment),digest=n.root(commitment),matched=True,rust=rust,
                participant_blocks=sum(d.SIZES)*3,events=2048*len(d.SIZES)*3)


def collect(service):
    wire = service.query(SLOTS,"train",d.COLLECT)
    width = n.ROW.size+d.BILL.size
    check(all(len(packet)==width*len(d.PREFIXES) for packet in wire.values()))
    return {count:{slot:d.Block.unpack(packet[j*width:(j+1)*width],count)
                   for slot,packet in wire.items()} for j,count in enumerate(d.PREFIXES)}


def vote(snapshots,kernel):
    requests = defaultdict(list)
    choices = {}
    for mode in MODES:
        decisions = choices[mode] = {}
        for size in d.SIZES:
            panels = decisions[str(size)] = {}
            count = length(mode,size)
            rows = snapshots[count]
            for ordering,order in permutations().items():
                outcome = [None]*d.COUNT
                for subset in groups(order,size):
                    data = kernel.aggregate([rows[j].scores for j in subset])
                    choice = n.winner(data)
                    requests[count].append((subset,data))
                    for slot in subset:
                        outcome[slot] = choice
                check(all(v is not None for v in outcome))
                panels[ordering] = bytes(outcome).hex()
    return choices,requests


def cold(seed,selection,snapshots):
    # Audit only, after the HIA decisions. Reconstruct the original full feedback path.
    proof = {}
    for slot in SLOTS:
        condition,index = d.source(slot)
        validation = selection["trials"][condition][index]
        learner = i.c.Learner()
        for count,world in enumerate(t.s.stream(seed,condition,index,2048),1):
            learner.feedback(i.c.probe(t.s.Device(world,True),True))
            if count in d.PREFIXES:
                want = tuple(s+10*count for s in learner.scores[:n.ARMS])
                check(snapshots[count][slot].scores==want)
                if count in t.STEPS:
                    check(validation[str(count)]["digest"]==n.root(learner.scores))
                proof[slot,count] = want
    return proof


def withdraw(service,snapshots,kernel,oracle,binary):
    requests = []
    available = list(SLOTS)
    expected = n.reference([oracle[j,2048] for j in available])
    for slot in SLOTS:
        service.require([slot],"withdraw",d.WITHDRAW,d.OK)
        service.require([slot],"post_withdraw",d.COLLECT,d.NO)
        removed = snapshots[2048][slot].scores
        for rows in snapshots.values():
            del rows[slot]
        available.remove(slot)
        expected = tuple(a-b for a,b in zip(expected,removed,strict=True))
        if available:
            rebuilt = kernel.aggregate([snapshots[2048][j].scores for j in available])
            check(rebuilt==expected==n.reference([oracle[j,2048] for j in available]))
            requests.append((tuple(available),rebuilt))
        else:
            check(not any(expected) and all(not part for part in snapshots.values()))
    # The independent Rust verifier is given public replay rows and the active masks.
    checked = n.rust(binary,[oracle[slot,2048] for slot in SLOTS],requests)
    return dict(revoked=d.COUNT,nonempty=len(requests),no_model=True,rust=checked)


def measure(chain,hepta,compiler,binary):
    files = identity()
    selection = json.loads((t.HERE/"selection.json").read_bytes())
    raw = (t.HERE/"seed.txt").read_bytes()
    check(selection["seed"]==sha256(raw).hexdigest())
    seed = t.parse(raw)
    times = {}
    start = last = perf_counter_ns()
    def mark(label):
        nonlocal last
        now = perf_counter_ns()
        times[label] = now-last
        last = now
    model = d.frozen()
    mark("policy_setup")
    with d.session(SLOTS,seed,model) as service:
        mark("start_and_grant")
        snapshots = collect(service)
        mark("train")
        with n.compile_hia(chain,hepta,compiler) as kernel:
            exercise = kernel.exercise()
            mark("compile_test")
            replica = split(service,kernel,binary,snapshots)
            mark("reshard_and_verify")
            bills = {str(k):[[b.correct,b.reads,b.bits,b.points] for j in SLOTS for b in (data[j],)]
                     for k,data in snapshots.items()}
            local = {str(k):bytes(n.winner(rows[j].scores) for j in SLOTS).hex() for k,rows in snapshots.items()}
            start_ticks = kernel.ticks
            choices,requests = vote(snapshots,kernel)
            core = kernel.ticks-start_ticks
            mark("vote")
            audit = {str(k):n.rust(binary,[snapshots[k][j].scores for j in SLOTS],query)
                     for k,query in requests.items()}
            mark("rust_vote")
            vectors = sum(len(q) for q in requests.values())
            indices = n.root(sorted((k,n.root(v)) for k,v in requests.items()))
            del requests
            evidence = cold(seed,selection,snapshots)
            mark("cold")
            withdrawal = withdraw(service,snapshots,kernel,evidence,binary)
            mark("withdraw_and_verify")
            check(kernel.calls==vectors+replica["panels"]+withdrawal["nonempty"])
    mark("exit")
    times.update(total=perf_counter_ns()-start,hia_vote=core,hia_all=kernel.ticks)
    check(identity()==files)
    return dict(files=files,hia=kernel.info,rust_binary=sha256(binary.read_bytes()).hexdigest(),
                exercise=exercise,choices=choices,local=local,bills=bills,wire=service.wire,processes=len(service.processes),
                concurrent_requests=service.peak,events=d.COUNT*2048,checks=len(evidence),
                order_digest=n.root(permutations()),rust_vote=audit,hia_calls=kernel.calls,
                vote_vectors=vectors,validation=indices,reshard=replica,withdrawal=withdrawal),times


if __name__=="__main__":
    report,timings = measure(*map(Path,sys.argv[1:5]))
    if len(sys.argv)>5:
        with Path(sys.argv[5]).open("x") as out:
            json.dump(timings,out,sort_keys=True,indent=2)
            out.write("\n")
    print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
