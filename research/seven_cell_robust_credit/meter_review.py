"""Independent reconstruction. No import of the first implementation or HIA."""
from collections import defaultdict
from datetime import datetime,timedelta
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
STEM = "f6c4d0e0df12ecdb9ea008dd6eef3518adb52c559d04a9bac2e1b81dcfc8d4e1"


def check(truth,where):
    if not truth:
        raise ValueError(where)


def wire(v):
    return (json.dumps(v,separators=(",",":"),sort_keys=True)+"\n").encode("ascii")


def key(v):
    return sha256(wire(v)).hexdigest()


def loads(folder,g,phase):
    days,offset = {"A":(35,0),"B":(28,35),"C":(42,63)}[phase]
    name = f"{g}-{phase}"
    root = json.loads((HERE/"meter_index.json").read_bytes())
    buf = (folder/name).read_bytes()
    check(root["source"]==STEM and sha256(buf).hexdigest()==root["raw_hashes"][name],"window")
    result = {}
    base = datetime(2012,1,1)+timedelta(days=g*105+offset)
    data = {}
    ids = [k for k in range(1,371) if (k-1)%10==g]
    for line in buf.decode("ascii").splitlines():
        date,*values = line.split(";")
        stamp = datetime.fromisoformat(date.strip('"'))
        check(stamp not in data and len(values)==370,"unique timestamp")
        data[stamp] = {i:int(1000*Fraction(values[i-1].replace(",","."))+Fraction(1,2)) for i in ids}
    check(len(data)==4*days,"timestamp count")
    for i in ids:
        pairs = []
        for day in range(7,days):
            for j,h in enumerate((2,8,14,20)):
                t = base+timedelta(days=day,hours=h,minutes=15)
                pairs.append((j+(4 if t.isoweekday() in (6,7) else 0),
                              data[t-timedelta(hours=168)][i],data[t][i]))
        result[i] = pairs
    return result


def calibrate(rows,p):
    xs = sorted({x for _,x,_ in rows})
    errors = [abs(x-y) for _,x,y in rows]
    pref = [0]
    gain = defaultdict(int)
    for _,x,y in rows:
        gain[x] += p-abs(x-y)
    for x in xs:
        pref.append(pref[-1]+gain[x])
    top,l,r = min((pref[i]-pref[j],i,j) for i in range(len(pref)) for j in range(i,len(pref)))
    cut = max((k,v) for k,v in zip(pref,[-1]+xs,strict=True))[1]
    return dict(lo=xs[l] if top<0 else 1,hi=xs[r-1] if top<0 else 0,cut=cut,
                avg=int(sum(errors)>len(rows)*p),d=sum(errors),m=max(errors),
                total=sum(r[1]+p for r in rows))


def trained(rows):
    p = max(sum(r[1] for r in rows)//112//10,1)
    summaries = [calibrate([r for r in rows if r[0]==j],p) for j in range(8)]
    return dict(p=p,groups=summaries,shared=calibrate(rows,p))


def cutoff(f,x,p):
    def large(e):
        return e>0 and x>p*f["total"]//e-p
    return [int(x<f["lo"] or x>f["hi"]),int(x>f["cut"]),f["avg"],
            int(large(f["d"])),int(large(f["d"]-f["m"]))]


def acts(f,s,x):
    shared = cutoff(f["shared"],x,f["p"])
    local = cutoff(f["groups"][s],x,f["p"])
    return [1,0]+[row[i] for i in range(5) for row in (shared,local)]


def work(samples,models):
    tape = sha256()
    reads = seen = 0
    events = {}
    for i,questions in samples.items():
        f = models[str(i)]
        p = f["p"]
        items = []
        for position,(group,x,y) in enumerate(questions):
            bits = acts(f,group,x)
            row = [y if v else None for v in bits]
            tape.update(wire([i,position,group,x,row]))
            items.append((abs(x-y),bits))
            reads += sum(bits)
            seen += 1
        events[i] = []
        for index in range(12):
            labels = [int(d>p) for d,_ in items]
            stream = bytes(bits[index] for d,bits in items)
            accuracy = sum(int(a==b) for a,b in zip(labels,stream,strict=True))
            weeks = []
            for start in range(0,len(items),28):
                block = items[start:start+28]
                amount = sum(d for d,_ in block)
                value = amount+sum(p-d for d,bits in block if bits[index])
                weeks.append(1000000*value//(amount+28*p))
            events[i].append((weeks,accuracy,sum(stream),stream))
    return events,dict(queries=seen,decisions=12*seen,reads=reads,bytes=reads*8,
                       receipt=tape.hexdigest())


def decide(program,parent,rows,history,n,limit=False):
    options = []
    for j,scores in enumerate(rows):
        if limit and (j^parent).bit_count()>1:
            continue
        risk = program%2
        sequence = list(scores)*(3-risk)
        if risk:
            sequence.extend([max(scores)]*len(scores))
        if program>=4 and n:
            sequence.extend([history[j]//n]*3)
        fee = 10000 if j!=parent and program in (2,3,6,7) else 0
        options.append((sum(v+fee for v in sequence),j!=parent,j))
    return min(options)[-1]


def scores(rows):
    per = [sum(v) for v in zip(*(r[0] for r in rows),strict=True)]
    seq = b"".join(e[3] for e in rows)
    return dict(cost=sum(per),week=per,hits=sum(v[1] for v in rows),
                reads=seq.count(1),actions=sha256(seq).hexdigest())


def replay(folder,count):
    owner = old = 0
    previous = [0]*8
    arm_past,rule_past = [0]*12,[0]*8
    n = 0
    link = STEM
    receipts = []
    for g in range(count):
        def state():
            return dict(arms=list(arm_past),rules=list(rule_past),previous=list(previous),
                        count=n,owner=owner,completed=n//185)
        b,c = (json.loads((HERE/f"meter_{letter}{g}.json").read_bytes()) for letter in "bc")
        check(b["before"]==state() and b["link"]==link and b["g"]==g,"prior state")
        check(c["action"]==key(b) and c["g"]==g,"action commitment")
        train = loads(folder,g,"A")
        models = {str(i):trained(v) for i,v in train.items()}
        check(b["training"]==key(train) and b["models"]==models,"A calibration")
        validation,usage = work(loads(folder,g,"B"),models)
        check(usage==b["budget"],"B actions")
        picks = {}
        for i,values in validation.items():
            loss,hits,calls,_ = (list(a) for a in zip(*values,strict=True))
            picks[i] = [decide(v,5,loss,arm_past,n) for v in range(8)]
            check(b["meter"][str(i)]==dict(pick=picks[i],scores=loss,hits=hits,paid=calls),
                  "B model choice")
        rulers = dict(inherited=owner,follow=rule_past.index(min(rule_past)),
                      last=previous.index(min(previous)))
        check(b["programs"]==rulers and b["hia"]==3552,"rule assignment")
        detail,spent = work(loads(folder,g,"C"),models)
        check(spent==c["budget"] and c["source"]==owner and c["prior_owner"]==old,"C custody")
        arms = [scores([v[k] for v in detail.values()]) for k in range(12)]
        assignments = [[detail[i][picks[i][j]] for i in detail] for j in range(8)]
        rules = list(map(scores,assignments))
        check(c["fixed"]==arms and c["learners"]==rules,"C result")
        check(c["applied"]=={name:rules[r] for name,r in rulers.items()},"counterfactuals")
        def different(first):
            return sum(a!=b for left,right in zip(assignments[first],assignments[owner],strict=True)
                       for a,b in zip(left[-1],right[-1],strict=True))
        check(c["delta"]==rules[owner]["cost"]-rules[old]["cost"] and
              c["changed"]==different(old) and c["vs_start"]==different(0),"switch test")
        values = [[w//37 for w in q["week"]] for q in rules]
        next_ids = [decide(j,j,values,rule_past,n,True) for j in range(8)]
        check(c["successors"]==next_ids and c["weeks"]==values and c["hia"]==32,"inheritance")
        old,owner = owner,next_ids[owner]
        n += 185
        previous = [v["cost"] for v in rules]
        arm_past = [s+v["cost"] for s,v in zip(arm_past,arms,strict=True)]
        rule_past = [s+t for s,t in zip(rule_past,previous,strict=True)]
        check(c["after"]==state(),"next state")
        link = key(c)
        receipts.append(link)
    return dict(through=count-1,cohorts=receipts,subjects=37*count,
                calls=3584*count,decisions=37*224*12*count)


if __name__=="__main__":
    print(json.dumps(replay(Path(sys.argv[1]),int(sys.argv[2])),indent=2,sort_keys=True))
