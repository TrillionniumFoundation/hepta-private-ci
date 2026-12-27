"""Reconstruct all hypotheses from archive records without the replacement modules."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from prefix import encoded
from ..student_teacher_crossmemory import audit as ref

HERE = Path(__file__).parent
check = ref.check
CHOICES = ("000","111","222")+tuple("".join(t) for t in permutations("012"))


def mean(seq):
    values = list(seq)
    return sum(values,F(0))/len(values)


def source(pool,slots,t,j):
    tags = [code for _,code in slots]
    for i in range(j,24,3):
        key = tags[i]
        roll = pool[key][t]
        nth = tags[:i].count(key)
        yield refkey(roll[int((nth+F(1,2))*len(roll)/tags.count(key))])


def refkey(event):
    x,y = event
    return x[1],min(2,y)


def build(rows):
    fine = defaultdict(Counter)
    totals = Counter()
    family = defaultdict(Counter)
    broad = defaultdict(Counter)
    for key,y in rows:
        fine[key][y] += 1
        totals[y] += 1
        family[key//288][y] += 1
        broad[key//48][y] += 1
    raw = bytes(broad[c][i] for c in range(30) for i in range(3))+bytes([len(fine)])
    for k in sorted(fine):
        raw += k.to_bytes(2,"big")+bytes(fine[k][i] for i in range(3))
    return (totals,family,broad,fine),raw


def reconstruct(repo,register):
    pool,refsets = ref.groups(repo)
    panels = refsets["retail"]+refsets["airline"]
    sources = {(g,i,j):list(source(pool,slots,i,j))
               for g,slots in enumerate(panels) for i in range(3) for j in range(3)}
    sizes = {k:2+len(build(v)[1]) for k,v in sources.items()}
    models = []
    loads = {}
    cold,hot,used = [],[],set()
    for panel in range(1,len(panels)):
        for mask in range(8):
            for choice in CHOICES:
                g = [panel if (mask>>j)%2 else 0 for j in range(3)]
                keys = [(v,int(choice[j]),j) for j,v in enumerate(g)]
                model,blob = build([row for k in keys for row in sources[k]])
                model_sizes = [sizes[k] for k in keys]
                record = [sha256(blob).hexdigest(),model_sizes,len(blob)]
                cold.append(record+[sum(model_sizes)])
                hot.append(record+[sum(sizes[k] for k in keys if k not in used)])
                used.update(keys)
                models.append(model)
                loads[len(models)-1] = g,model_sizes,choice
    check(len(models)==register["fits"] and len(used)==126)
    for name,series,digest in zip(("cold","reuse"),(cold,hot),register["digests"],strict=True):
        check(sha256(encoded(series)).hexdigest()==digest)
        check(sum(row[-1] for row in series)+3*(24*42+2+1+17)==register[name]["bytes"])
    return models,loads


def predict(model,k):
    total,family,broad,fine = model
    probability = tuple(F(total[y]+1,27) for y in range(3))
    forecasts = []
    for v in (family.get(k//288,Counter()),broad.get(k//48,Counter()),fine.get(k,Counter())):
        probability = tuple((3*probability[y]+v[y])/(3+sum(v.values())) for y in range(3))
        forecasts.append((probability,5*probability[-1]>=1))
    return forecasts[1:]


def archive(repo,d,models,lock):
    mapping = {}
    seq = sha256()
    n = 0
    customers = defaultdict(Counter)
    for _,uid,episodes in ref.old.material(repo,d,False):
        for ep in episodes:
            for x,y in ref.history(d,ep):
                code = x[1]
                if code not in mapping:
                    values = [predict(m,code) for m in models]
                    mapping[code] = ref.sign(values),values
                seq.update(encoded([n,code,mapping[code][0]]))
                customers[uid][code,y] += 1
                n += 1
    check(n==lock["steps"] and seq.hexdigest()==lock["sequence"])
    return mapping,list(customers.values())


def interval(lines):
    points = {F(0)}
    for b,s in lines:
        if s and -b/s>=0:
            points.add(-b/s)
    points = sorted(points)
    spans = []
    for i,a in enumerate(points):
        b = points[i+1] if i+1<len(points) else None
        test = a+1 if b is None else (a+b)/2
        if all(intercept+slope*test>0 for intercept,slope in lines):
            spans.append(dict(lower=str(a),inclusive=all(
                intercept+slope*a>0 for intercept,slope in lines),
                strict_upper=None if b is None else str(b)))
    check(len(spans)<=1)
    return spans[0] if spans else None


def check_domain(repo,name,models,loads,report,lock):
    table,accounts = archive(repo,name,models,lock)
    counts = sum(accounts,Counter())
    mass = {k:mean(F(row[k],sum(row.values())) for row in accounts) for k in counts}
    never = [4*F(sum(n for (x,y),n in row.items() if y>=2),sum(row.values()))
             for row in accounts]
    arm = defaultdict(list)
    remote,wire = {},{}
    for idx,(g,sizes,t) in loads.items():
        ids = [k for k,row in enumerate(g) if (name=="retail")==bool(row==0)]
        mode = "three" if len(set(t))>1 else ("gpt","claude","o4")[int(t[0])]
        arm[f"{len(ids)}/{mode}"].append(idx)
        remote[idx] = sum(sizes[j] for j in ids)
        wire[idx] = sum(sizes)
    labels = {"never":(never,F(0),None,None)}
    checked = 0
    for level,label in enumerate(("C","H")):
        for profile,indices in arm.items():
            brier = fee = rate = F(0)
            hits = Counter()
            warnings = {}
            squares = {}
            for k,(_,pred) in table.items():
                guesses = [pred[i][level] for i in indices]
                warnings[k] = mean(a for p,a in guesses)
                first = [mean(p[j] for p,a in guesses) for j in range(3)]
                second = mean(sum(v*v for v in p) for p,a in guesses)
                squares[k] = tuple(1+second-2*u for u in first)
            penalties = {}
            for (k,y),cnt in counts.items():
                wt = mass[k,y]
                prob = warnings[k]
                brier += wt*squares[k][min(y,2)]
                rate += wt*prob
                hits[y] += cnt*prob
                penalties[k,y] = 4*(1-prob) if y>=2 else prob
            sums = [sum(penalties[k]*cnt for k,cnt in row.items())/sum(row.values()) for row in accounts]
            fee = mean(sums)
            pos = sum(n for (k,y),n in counts.items() if y>=2)
            gross = mean(wire[i] for i in indices) if level else F(276)
            abroad = mean(remote[i] for i in indices) if level else 92*int(profile[0])
            saved = mean(never)-fee
            original = report["comparison"][label][profile]
            if level:
                labels[profile] = sums,rate,brier,(hits[2]+hits[3])/pos
            for key,value in dict(brier=brier,cost=fee,tp=hits[2]+hits[3],op=hits[2],
                    handoff=hits[3],fp=hits[0]+hits[1],alerts=rate,recall=(hits[2]+hits[3])/pos,
                    wire=gross,remote=abroad,saving=saved,per_byte=saved/gross,
                    per_remote=saved/abroad if abroad else None,count=len(indices)).items():
                check(original[key]==(None if value is None else round(float(value),10)))
                checked += 1
    primary,rate,prob,recall = labels["1/three"]
    lines = []
    decision = report["decision"]
    labels.pop("1/three")
    labels.pop("2/three")
    for k,(sums,volume,_,_) in labels.items():
        delta = [x-y for x,y in zip(sums,primary,strict=True)]
        line = mean(delta),volume-rate
        lines.append(line)
        locked = decision["against"][k]
        check((F(locked["first"]),F(locked["rate"]))==line)
        check(sum(v>0 for v in delta)==locked["wins"] and sum(v<0 for v in delta)==locked["losses"])
        check(delta.count(0)==locked["ties"])
        check(locked["best"]==round(float(max(delta)),10))
        check(locked["worst"]==round(float(min(delta)),10))
    check(len(lines)==15 and interval(lines)==decision["cost_interval"])
    aux = prob<=labels["0/three"][2] and recall>=labels["0/three"][3]
    passed = aux and all(b>0 for b,m in lines)
    check(decision["auxiliary"]==aux and decision["passed"]==passed)
    return dict(cells=len(table),profiles=2*len(arm),metrics=checked,
                exact_cost_lines=len(lines),passed=passed),lines


def run(repo):
    start = process_time_ns(),perf_counter_ns()
    raw = {k:(HERE/(k+".json")).read_bytes() for k in ("models","actions","results")}
    acts,report = [json.loads(raw[k]) for k in ("actions","results")]
    models,loads = reconstruct(repo,json.loads(raw["models"]))
    out,lines = {},[]
    for d in ("airline","retail"):
        out[d],rows = check_domain(repo,d,models,loads,report["domains"][d],acts["domains"][d])
        lines.extend(rows)
    check(interval(lines)==report["prices"])
    check(all(row["passed"] for row in out.values())==report["both"])
    check(round(float(min(b for b,m in lines)),10)==report["min_margin"])
    receipt = dict(files={k:sha256(body).hexdigest() for k,body in raw.items()},
                   models=len(models),joint_prices=interval(lines),verified=out)
    return receipt,dict(total=[process_time_ns()-start[0],perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
