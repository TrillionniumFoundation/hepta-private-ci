"""Eight rounds, disjoint source lessons. All forecasts committed before current labels."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import sys
import calc_program as p

check = p.check
N = 1318
ARMS = ("local","shared","human","combined","modal","silent","drop1","drop2","drop3")


@dataclass(frozen=True)
class Unit:
    index: int
    owner: int
    words: frozenset
    width: int
    plan: tuple


def unit(index,owner,feat,program):
    # Slot values and numeric labels are not kept by the learner.
    return Unit(index,owner,feat.terms,len(feat.values),program)


class Cell:
    def __init__(self,owner):
        self.owner = owner
        self.groups = defaultdict(list)
        self.postings = defaultdict(list)
        self.by_id = {}

    def add(self,record):
        check(record.owner==self.owner and record.index not in self.by_id)
        self.by_id[record.index] = record
        self.groups[record.width].append(record)
        for word in record.words:
            self.postings[record.width,word].append(record.index)

    def bid(self,feat):
        votes = Counter()
        width = len(feat.values)
        for w in feat.terms:
            votes.update(self.postings.get((width,w),()))
        found = None
        for i,t in votes.items():
            record = self.by_id[i]
            n = len(feat.terms)+len(record.words)-t
            if found is None or t*found[1]>found[0]*n or (t*found[1]==found[0]*n and i<found[2].index):
                found = (t,n,record)
        return found


def merge(bids):
    usable = [b for b in bids if b]
    if not usable:
        return None
    return max(usable,key=lambda b:(F(b[0],b[1]),-b[2].index))[2]


def fallback(records):
    freq = Counter(u.plan for u in records)
    return min(records,key=lambda u:(-freq[u.plan],u.index)) if freq else None


def slow(records,terms):
    best = None
    for r in records:
        same = len(r.words & terms)
        if not same:
            continue
        score = (F(same,len(r.words|terms)),-r.index)
        if best is None or score>best[0]:
            best = score,r
    return None if best is None else best[1]


def choices(index,feat,peers,manual,*,verify=True):
    receiver = index%4
    width = len(feat.values)
    q = [c.bid(feat) for c in peers]
    h = manual.bid(feat)
    all_rows = [u for c in peers for u in c.groups.get(width,())]
    result = dict(local=merge([q[receiver]]),shared=merge(q),human=merge([h]),combined=merge([h,*q]),
                  modal=fallback(all_rows),silent=None)
    for j in range(1,4):
        removed = (receiver+j)%4
        chosen = merge(v for k,v in enumerate(q) if k!=removed)
        if verify:
            rebuilt = slow([w for w in all_rows if w.owner!=removed],feat.terms)
            check(chosen==rebuilt,"drop disagrees")
        result["drop"+str(j)] = chosen
    if verify:
        check(result["shared"]==slow(all_rows,feat.terms),"shared disagrees")
    check(tuple(result)==ARMS)
    return result


def public_training(raw):
    manual = Cell(-1)
    counts = Counter()
    for i,line in enumerate(raw):
        d = json.loads(line)
        feat = p.features(d["question"])
        prog,status = p.lesson(feat,d["answer"],p.final(d["answer"]))
        counts[status] += 1
        if prog:
            manual.add(unit(i-len(raw),-1,feat,prog))
    return manual,counts


def queries(lines):
    # Strip everything but question text before the planning stage.
    out = []
    for raw in lines[1:]:
        m = re.match(rb'\s*\{\s*"question"\s*:\s*("(?:[^"\\]|\\.)*")\s*,',raw)
        check(m is not None,"question field")
        out.append(json.loads(m[1]))
    return out


def predict(u,values):
    if u is None:
        return None
    steps = []
    try:
        result = str(p.execute(u.plan,values,steps))
    except ValueError:
        result = None
    return [u.index,u.owner,u.plan,len(steps),result]


def stream(questions,manual,resolve,seal,*,verify=True):
    peers = [Cell(k) for k in range(4)]
    reports = []
    training = [Counter() for _ in peers]
    for batch in range(8):
        ids = [j for j in range(len(questions)) if 8*j//len(questions)==batch]
        inputs = {j:p.features(questions[j]) for j in ids}
        ready = [len(c.by_id) for c in peers]
        output = []
        for j in ids:
            feat = inputs[j]
            offers = choices(j,feat,peers,manual,verify=verify)
            for u in offers.values():
                if u is not None:
                    check(u.index<0 or 8*u.index//len(questions)<batch,"future example")
            output.append([j,[predict(u,feat.values) for u in offers.values()]])
        before = p.digest(output)
        seal(batch,output)
        check(before==p.digest(output),"seal changed predictions")
        # No test label or test demonstration is used above this boundary.
        readings = []
        next_rows = []
        for j,rollouts in output:
            owner = j%4
            truth,lesson = resolve(j,owner,questions[j])
            prog,status = p.lesson(inputs[j],lesson,truth,model=True)
            training[owner][status] += 1
            if prog is not None:
                next_rows.append(unit(j,owner,inputs[j],prog))
            outcomes = []
            for proposal in rollouts:
                if proposal is None:
                    outcomes.append([1,0,0,0,0,0])
                else:
                    i,k,steps,calls,value = proposal
                    outcomes.append([1,1,int(value is not None),int(value==str(truth)),calls,int(k>=0 and k!=owner)])
            readings.append([j,outcomes])
        for row in next_rows:
            peers[row.owner].add(row)
        reports.append(dict(batch=batch,before=ready,seal=before,results=readings))
    return reports,training


def summarize(reports):
    table = []
    for report in reports:
        z = {}
        for col,arm in enumerate(ARMS):
            rows = [r[col] for _,r in report["results"]]
            z[arm] = list(map(sum,zip(*rows,strict=True)))
        table.append(dict(batch=report["batch"],before=report["before"],seal=report["seal"],scores=z))
    receivers,paired = [],[]
    for owner in range(4):
        rows = [v for group in reports for j,v in group["results"] if j%4==owner]
        receivers.append({arm:list(map(sum,zip(*(v[k] for v in rows),strict=True))) for k,arm in enumerate(ARMS)})
        paired.append([[sum((v[1][3],v[k][3])==z for v in rows) for z in ((1,1),(1,0),(0,1),(0,0))]
                       for k in (0,2)])
    total = {arm:list(map(sum,zip(*(x[arm] for x in receivers),strict=True))) for arm in ARMS}
    for arm,q in total.items():
        check(q[0]==N and q==list(map(sum,zip(*(r["scores"][arm] for r in table),strict=True))))
        check(q[0]>=q[1]>=q[2]>=q[3] and q[4]>=q[1]>=q[5])
    passed = (total["shared"][3]>max(total["local"][3],total["human"][3]) and
              all(r["shared"][3]>=r["local"][3] for r in receivers))
    return dict(rounds=table,total=total,receivers=receivers,paired=paired,passed=passed)


def report(folder,destination=None):
    data = p.data(folder)
    questions = queries(data["test"])
    check(len(questions)==len(set(questions))==N)
    manual,meta = public_training(data["train"])
    if destination:
        destination.mkdir(exist_ok=False,mode=0o700)
    sealed = set()
    def seal(batch,answers):
        check(batch==len(sealed))
        if destination:
            path = destination/("batch%d.json"%batch)
            with path.open("xb") as f:
                f.write(p.canonical(answers).encode())
                f.flush()
                os.fsync(f.fileno())
            check(sha256(path.read_bytes()).hexdigest()==p.digest(answers))
        sealed.add(batch)
    def resolve(j,owner,text):
        check(8*j//N in sealed and owner==j%4)
        ref = json.loads(data["test"][j+1])
        histories = json.loads(data["example_model_solutions"][j+1])
        check(ref["question"]==histories["question"]==text)
        return p.final(ref["answer"]),histories[p.TEACHERS[owner]]["solution"]
    reports,training = stream(questions,manual,resolve,seal)
    return summarize(reports)|dict(human=meta,accepted=training,counts=[sum(x.values()) for x in training],
                                  source_drop_checks=3*N,production=False,settlement=False)


if __name__=="__main__":
    print(p.canonical(report(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)))
