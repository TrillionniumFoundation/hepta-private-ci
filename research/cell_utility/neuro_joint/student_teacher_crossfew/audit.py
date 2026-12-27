"""Rebuild the split, matched supervision, live decisions and exact utility independently."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import permutations,product
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import json
import sys

from prefix import encoded,root,task_root
from ..student_teacher_crosstelecom import audit as archive
from ..student_teacher_crosslongest import train as prev

HERE,check,Z = Path(__file__).parent,archive.check,F(0)
NAMES = ("gpt","claude","o4")
SCOPES = ("service_issue","mobile_data_issue","mms_issue")
PRIMARY = "ART/three/pure"
METHODS = ("pure","base","H","rate")


def source(repo):
    original,groups,_,_ = prev.t.previous.lessons(repo)
    rows = {}
    for i,panel in enumerate(prev.t.PANELS):
        positions = prev.t.p.select(original,groups[panel],"middle")
        for t in range(3):
            for j in range(3):
                rows[i,t,j] = [(prev.old.identifiers(x[t].context),min(2,x[t].truth))
                               for x in positions[j::3]]
    return rows


def label(key):
    def canonical(x):
        if x.startswith("break_app"):
            return "permissions"
        return next((name for name in ("apn","roaming","suspension") if name in x),x)
    intent,rest = key[1:].split("]",1)
    conditions = set(canonical(k) for k in rest.split("[",1)[0].split("|"))
    return intent,frozenset(conditions)


def split(repo):
    registry = json.loads((archive.HERE/"actions.json").read_bytes())["targets"]
    d = repo/"src"/"tau2"/"domains"/"telecom"
    official,user = archive.declarations(d/"tools.py"),archive.declarations(d/"user_tools.py")
    shapes = {}
    projected = defaultdict(lambda:defaultdict(dict))
    for t,name in enumerate(NAMES):
        blob = (repo/registry[name]["path"]).read_bytes()
        check(sha256(blob).hexdigest()==registry[name]["digest"])
        for ep in json.loads(blob)["simulations"]:
            key = task_root("telecom",ep["task_id"])
            trial = ep["trial"]
            meta = label(ep["task_id"])
            check(shapes.setdefault(key,meta)==meta)
            for mode in ("lookup","service_lookup"):
                session = {key:{trial:ep["messages"]}}
                trace = archive.tape(session,mode,official,user,Counter(),Counter())
                events = [(keys,y) for _,keys,y in trace]
                projected[mode][t][key,trial] = events
    check(len(shapes)==114)
    claims = json.loads((HERE/"split.json").read_bytes())
    cases = {}
    for name in SCOPES:
        testing = {k for k,(intent,atoms) in shapes.items() if intent==name}
        training = {k for k,(intent,atoms) in shapes.items() if intent!=name and
                    all(atoms.isdisjoint(shapes[x][1]) for x in testing)}
        check(root(sorted(testing))==claims["folds"][name]["test_digest"])
        check(root(sorted(training))==claims["folds"][name]["train_digest"])
        cases[name] = training,testing
    return projected,cases


def lessons(data,allowed,claim):
    selected = []
    total = 0
    for trial,k in product(range(4),sorted(allowed)):
        n = min(len(data[t][k,trial]) for t in range(3))
        total += n
        for rank in range(n):
            selected.append((rank,trial,k))
    keys = [(k,j) for i,j,k in sorted(selected)[:24]]
    check(len(keys)==24 and claim["common"]==total and root(keys)==claim["slots_digest"])
    shards = defaultdict(list)
    for t,rows in data.items():
        seen = Counter()
        indices = set()
        for i,key in enumerate(keys):
            history = rows[key]
            j = int((F(1,2)+seen[key])*len(history)/keys.count(key))
            seen[key] += 1
            check((key,j) not in indices)
            indices.add((key,j))
            x,y = history[j]
            shards[14,t,i%3].append((x,min(2,y)))
    return shards


def serialize(records):
    payload = bytearray()
    for keys,y in records:
        n = len(keys[-1])
        payload.extend(keys[0].to_bytes(2,"big"))
        payload.extend(bytes([n if n<256 else 0,y]))
        if n>=256:
            payload.extend(n.to_bytes(2,"big"))
        payload.extend(keys[-1])
    return bytes(payload)


def training(model,shards):
    # Index by contributing device first. A deployment is then an OR of these device masks.
    digest = sha256()
    masks = Counter()
    groups = Counter()
    costs = defaultdict(list)
    wire = {key:serialize(rows) for key,rows in shards.items()}
    layouts = ["".join(t) for t in product("ART",repeat=3)]
    layouts += ["".join(k if k in arm else "-" for k in row)
                for arm in ("T","AR") for row in permutations("ART")]
    i = 0
    for layout in layouts:
        arm = "".join(sorted(layout.replace("-","")))
        for panel in range(1,14):
            for teachers in archive.ref.build.CHOICES:
                origin = [({"A":0,"R":panel,"T":14}[letter],int(teachers[j]),j)
                          for j,letter in enumerate(layout) if letter!="-"]
                school = NAMES[int(teachers[0])] if len(set(teachers))==1 else "three"
                group = arm+"/"+school
                payload = b"".join(wire[key] for key in origin)
                costs[group].append(len(payload))
                for key in origin:
                    masks[key] += 2**i
                groups[group] += 2**i
                digest.update(encoded([group,8*len(origin),len(payload),sha256(payload).hexdigest()]))
                i+=1
    check(i==4563 and digest.hexdigest()==model["signature"])
    check(model["bytes"]==sum(map(len,wire.values())))
    for group,prices in costs.items():
        check(model["prices"][group]==dict(cold=sum(prices),models=len(prices),
                                          min=min(prices),max=max(prices)))
    # Build exact per-head histograms from the factorized device incidence.
    heads = [[Counter() for _ in range(4)] for _ in range(i)]
    any_key = [defaultdict(int) for d in range(6)]
    negative = [defaultdict(int) for d in range(6)]
    for key,sample in shards.items():
        bits = masks[key]
        for x,y in sample:
            for j,code in enumerate(x):
                any_key[j][code] |= bits
                if y<2:
                    negative[j][code] |= bits
        while bits:
            low = bits&-bits
            bits -= low
            rows = heads[low.bit_length()-1]
            for x,y in sample:
                for register,v in zip(rows,(-1,x[0]//288,x[0]//48,x[0]),strict=True):
                    register[v] += 1
                    if y>=2:
                        register[2000+v] += 1
    @lru_cache(None)
    def prior(h):
        smooth = rate = 0
        for i,(all_labels,role,length,local) in enumerate(heads):
            # Flatten the three successive mass-3 smoothing updates.
            u,v,w = role[h//288],length[h//48],local[h]
            p,q,r = role[2000+h//288],length[2000+h//48],local[2000+h]
            span = all_labels[-1]+3
            num = 27*(all_labels[1999]+1)+span*(9*p+3*(3+u)*q+(3+u)*(3+v)*r)
            den = span*(3+u)*(3+v)*(3+w)
            if num*5>=den:
                smooth |= 1<<i
            if w and r*5>=w:
                rate |= 1<<i
        return smooth,rate

    @lru_cache(None)
    def apply(keys):
        left = sum(groups.values())
        enabled = 0
        for j in range(5,-1,-1):
            covered = left&any_key[j].get(keys[j],0)
            enabled |= covered&~negative[j].get(keys[j],0)
            left -= covered
        smooth,empirical = prior(keys[0])
        pure = any_key[0].get(keys[0],0)&~negative[0].get(keys[0],0)
        return (enabled,smooth,pure,empirical,keys[0]//288==2)
    return apply,groups

def audit_stream(samples,validation,apply,groups,report):
    task_rows = {}
    digest = sha256()
    n = 0
    converted = {}
    pure_lengths = set()
    observed = set()
    for key in sorted(validation):
        observations = []
        counts = Counter()
        for i in range(4):
            for states,y in samples[key,i]:
                prediction = apply(states)
                digest.update(encoded([n,states[0],states[-1].hex(),root(prediction)]))
                pure_lengths.add(states[0])
                observed.add(states[-1])
                counts[y] += 1
                n += 1
                if prediction not in converted:
                    converted[prediction] = {
                        group+"/"+rule:(bitmask&prediction[j]).bit_count()
                        for group,bitmask in groups.items()
                        for j,rule in enumerate(METHODS)}
                observations.append((prediction,y))
        hits = defaultdict(Counter)
        for bits,y in observations:
            hits["always"][y] += 1
            hits["detail"][y] += int(bits[-1])
            hits["never"][y] += 0
            for policy,value in converted[bits].items():
                hits[policy][y] += value
        task_rows[key] = (counts,hits)
    check(n==report["steps"] and digest.hexdigest()==report["signature"])
    check(len(observed)==report["fine"] and len(pure_lengths)==report["coarse"])
    return task_rows


def risk(records,groups):
    truth = Counter()
    for targets,hits in records.values():
        truth += targets
    answers = {}
    size = len(records)
    for name in next(iter(records.values()))[1]:
        totals = Counter()
        q = groups[name.rsplit("/",1)[0]].bit_count() if "/" in name else 1
        cost,volume,difference = [],[],[]
        for target,hits in records.values():
            alerts = hits[name]
            totals += alerts
            miss = q*(target[2]+target[3])
            penalty = 4*(miss-alerts[2]-alerts[3])+alerts[0]+alerts[1]
            d = q*target.total()
            cost.append(F(penalty,d))
            difference.append(F(4*miss-penalty,d))
            volume.append(F(alerts.total(),d))
        mean = sum(difference)/size
        fee = sum(volume)/size
        a,b = F(totals[2],q),F(totals[3],q)
        c = F(totals[0]+totals[1],q)
        all_gain = a+b
        rate = all_gain/(truth[2]+truth[3]) if truth[2]+truth[3] else None
        answers[name] = (mean,sum(cost)/size,fee,a,b,c,rate,a/truth[2] if truth[2] else None,
                         b/truth[3] if truth[3] else None,c*1000/truth.total(),
                         sum(x>0 for x in difference),difference.count(0),sum(x<0 for x in difference),
                         min(difference),max(difference),mean/fee if fee else None)
    chosen = answers[PRIMARY]
    delta = [(chosen[0]-x[0],label) for label,x in answers.items() if label!=PRIMARY]
    same = min(item for item in delta if item[1].count("/")==2 and len(item[1].split("/")[0])==3)
    strongest = min(delta)
    flags = dict(source=chosen[0]>answers["AAR/three/pure"][0],silent=chosen[0]>0,
                 target=chosen[0]>answers["T/three/pure"][0],all_controls=strongest[0]>0,
                 strong=same[0]>0,per_task=chosen[12]==0)
    return dict(tasks=size,steps=truth.total(),labels=[truth[j] for j in range(4)],metrics=answers,
                decision=flags,worst_budget=same,worst_all=strongest)


def run(repo):
    t = process_time_ns(),perf_counter_ns()
    blob = (HERE/"results.json").read_bytes()
    output = json.loads(blob)
    receipts = (HERE/"actions.json").read_bytes()
    register = json.loads(receipts)
    model = (HERE/"models.json").read_bytes()
    check(sha256(model).hexdigest()==register["train"])
    check(sha256(receipts).hexdigest()==output["actions"])
    for summary in (register,json.loads(model)):
        for k,digest in summary["files"].items():
            check(sha256((HERE/k).read_bytes()).hexdigest()==digest)
    fixed = source(repo)
    pool,folds = split(repo)
    expected = {}
    for mode in pool:
        studies = {name:{} for name in NAMES}
        union = {name:{} for name in NAMES}
        passed = Counter()
        for intent,(allowed,testing) in folds.items():
            record = json.loads(model)["folds"][intent]
            local = lessons(pool[mode],allowed,record["scope"])
            inference,groups = training(record[mode],{**fixed,**local})
            check(register["cohorts"]=={k:v.bit_count() for k,v in groups.items()})
            for i,name in enumerate(NAMES):
                actual = audit_stream(pool[mode][i],testing,inference,groups,
                                      register["tapes"][name][mode][intent])
                check(union[name].keys().isdisjoint(actual))
                union[name].update(actual)
                measures = risk(actual,groups)
                studies[name][intent] = measures
                passed.update(measures["decision"])
            del inference
        for name in NAMES:
            check(len(union[name])==114)
            studies[name]["all"] = risk(union[name],groups)
        expected[mode] = dict(studies=studies,passed=dict(passed))
    check(archive.render(expected)==output["results"])
    check(archive.ref.ref.base.sign(expected)==output["exact"])
    count = sum(len(record["metrics"]) for mode in expected.values()
                for study in mode["studies"].values() for record in study.values())
    return dict(source=sha256(blob).hexdigest(),streams=18,groups=count,
                metrics=count*16),dict(total=[process_time_ns()-t[0],perf_counter_ns()-t[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,clock = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
