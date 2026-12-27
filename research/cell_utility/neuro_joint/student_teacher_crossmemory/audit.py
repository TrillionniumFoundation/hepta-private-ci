"""Raw-message reconstruction of the information bounds and the deployable score."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations,permutations
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from prefix import ACTIONS,encoded,root
from ..student_teacher_crossturn import audit as old

HERE = Path(__file__).parent
check = old.check
SINGLE = ("000","111","222")
MIX = tuple("".join(p) for p in permutations("012"))
NAMES = {"gpt":SINGLE[:1],"claude":SINGLE[1:2],"o4":SINGLE[2:],"three":MIX}
WINDOWS = ("front","tail","middle")


def sign(data):
    return sha256(json.dumps(data,default=str,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def history(domain,ep):
    roles,local = [],[]
    outcomes = []
    backlog = []
    history = ep["messages"]
    seen_user = False
    for j,msg in enumerate(history):
        if msg["role"]=="user":
            seen_user = True
            roles.append(0)
            local.append(0)
        elif msg["role"]=="assistant":
            calls = msg.get("tool_calls") or []
            if not calls:
                roles.append(1)
                local.append(1)
                continue
            name = calls[0]["name"]
            family = old.tool(name)
            roles.extend([family+2,len(calls)])
            local.extend([ACTIONS[domain].index(name)+2,len(calls)])
            ids = [x["id"] for x in calls]
            for k in range(len(calls)):
                obj = history[j+1+k]
                check(obj["role"]=="tool")
                slot = ids.index(obj["id"])
                roles.append(32+slot)
                local.append(32+slot)
            coarse = 6*family+3*(len(calls)>1)+min(2,len(backlog))
            state = 48*coarse+8*(backlog[-1] if backlog else 5)+4*seen_user+2*(2 in backlog)+(4 in backlog)
            cutoff = j+1+len(calls)
            check(cutoff<len(history) and history[cutoff]["role"]=="assistant")
            labels = history[cutoff].get("tool_calls") or []
            y = (0 if not labels else 3 if labels[0]["name"]=="transfer_to_human_agents"
                 else 2 if old.tool(labels[0]["name"])==4 else 1)
            outcomes.append(((coarse,state,bytes(roles),bytes(local)),y))
            backlog.append(family)
            seen_user = False
    return outcomes


def groups(repo):
    _,_,_,owners,_ = old.g.host.load(repo)
    pool = {}
    for d in ("retail","airline"):
        slots = defaultdict(list)
        for key,_,eps in old.material(repo,d,True):
            code = root(["post-tool-matched-1",d,*key])
            rows = [history(d,e) for e in eps]
            pool[code] = rows
            for j in range(min(map(len,rows))):
                slots[j].append((code,owners[key[0]] if d=="retail" else None))
        if d=="airline":
            air = sorted((j,c) for j,items in slots.items() for c,_ in items)[:24]
        else:
            retail = slots
    customers = {v for val in retail.values() for _,v in val}
    panels = []
    for subset in combinations(customers,3):
        sample = []
        for j,num in enumerate((9,9,5,1)):
            batch = sorted((code,owner) for code,owner in retail[j] if owner in subset)
            sample.extend((j,c,u) for c,u in batch[:num])
        if sorted(Counter(q[2] for q in sample).values())==[7,8,9]:
            panels.append((sorted(root(["post-turn-owner",v]) for v in subset),
                           [(j,c) for j,c,_ in sample]))
    check(len(panels)==13)
    return pool,{"retail":[air],"airline":[slots for _,slots in sorted(panels)]}


def build(pool,slots,key,window):
    rules = [Counter() for _ in range(3)]
    detail = Counter(tag for _,tag in slots)
    overall = Counter()
    family = defaultdict(Counter)
    observed = Counter()
    for k,(j,tag) in enumerate(slots):
        count = detail[tag]
        series = pool[tag][int(key[k%3])]
        idx = observed[tag]
        observed[tag]+=1
        pos = (j if window=="front" else len(series)-count+idx if window=="tail" else
               int((idx+F(1,2))*len(series)/count))
        x,y = series[pos]
        y = min(y,2)
        overall[y] += 1
        family[x[0]//6][y] += 1
        for level in range(3):
            rules[level][x[level],y] += 1
    return overall,family,rules


def forecast(parts,x):
    totals,family,by_level = parts
    z = tuple(F(totals[y]+1,27) for y in range(3))
    options = []
    for level in (-1,0,1,2):
        values = [family[x[0]//6][y] if level<0 else by_level[level][x[level],y] for y in range(3)]
        if sum(values):
            z = tuple((v+3*prev)/(3+sum(values)) for v,prev in zip(values,z,strict=True))
        if level>=0:
            options.append((z,z[2]>=F(1,5),bool(sum(values))))
    return tuple(options)


def certify(d,repo,panels,pool,receipt,diagnostic):
    keys = [(slot,w,t) for slot in range(len(panels)) for w in WINDOWS for t in SINGLE+MIX]
    models = [build(pool,panels[i],t,w) for i,w,t in keys]
    customers = defaultdict(Counter)
    dig = sha256()
    number = 0
    memo = {}
    for _,owner,eps in old.material(repo,d,False):
        for episode in eps:
            for x,y in history(d,episode):
                if x[2] not in memo:
                    options = [forecast(model,x) for model in models]
                    memo[x[2]] = sign(options),options
                dig.update(encoded([number,x[0],x[1],x[2].hex(),x[3].hex(),memo[x[2]][0]]))
                customers[owner][x,y] += 1
                number += 1
    check(number==receipt["steps"] and dig.hexdigest()==receipt["forecast"])
    count = sum(customers.values(),Counter())
    mass = {k:sum(F(hist[k],sum(hist.values())) for hist in customers.values())/len(customers)
            for k in count}
    for level,name in enumerate(("C","H","R","L")):
        grouped = defaultdict(Counter)
        for (x,y),value in mass.items():
            grouped[x[level]][int(y>=2)]+=value
        points = sorted((v[1],v[0]) for v in grouped.values())
        always = sum(n for p,n in points)
        miss = 4*(1-always)
        gain = sum(max(0,4*p-n) for p,n in points)
        best = min(n/p for p,n in points if p)
        limit = diagnostic["exact_limits"][name]
        check((miss-gain,miss,gain,best)==tuple(F(limit[k]) for k in
              ("cost","never","savings","first_useful_above")))
        check(sign(points)==diagnostic["oracle"][name]["sorted_overlap"])
    checked = 0
    for i,name in enumerate(("C","H","R")):
        costs = defaultdict(list)
        # Aggregate observationally identical events once before testing every head.
        groups = defaultdict(Counter)
        amounts = defaultdict(Counter)
        ref = {}
        for (x,y),n in count.items():
            bucket = x[i]
            groups[bucket][y]+=mass[x,y]
            amounts[bucket][y]+=n
            ref[bucket] = memo[x[2]][1]
        for j,(_,w,t) in enumerate(keys):
            brier = fee = extra = F(0)
            hit = fp = op = ho = supported = 0
            for k,wts in groups.items():
                proba,alert,known = ref[k][j][i]
                for y,wt in wts.items():
                    brier += wt*sum((proba[l]-int(l==min(y,2)))**2 for l in range(3))
                    fee += wt*(4*((not alert) and y>=2)+int(alert and y<2))
                    extra += wt*alert
                    n = amounts[k][y]
                    supported += int(known)*n
                    if alert:
                        fp += n*(y<2)
                        op += n*(y==2)
                        ho += n*(y==3)
                        hit += n*(y>=2)
            role = "three" if t in MIX else old.TEACHERS[int(t[0])]
            costs[w,role].append((brier,fee,hit,fp,op,ho,extra,F(supported,number)))
        for (w,role),rows in costs.items():
            original = diagnostic["results"][w][name][role]
            for key,values in zip(("brier","cost","tp","fp","op_tp","handoff_tp",
                                    "alert_mass","support"),zip(*rows,strict=True),strict=True):
                check(abs(original[key]-float(sum(values,F(0))/len(rows)))<1e-9)
                checked += 1
    return dict(prefix_rows=number,empirical_bounds=4,metrics=checked,deployments=len(models))


def run(repo):
    start = process_time_ns(),perf_counter_ns()
    raw = {name:(HERE/(name+".json")).read_bytes() for name in ("actions","results")}
    forecast = json.loads(raw["actions"])["summary"]
    diagnosis = json.loads(raw["results"])["domains"]
    pool,panels = groups(repo)
    out = {d:certify(d,repo,panels[d],pool,forecast[d],diagnosis[d]) for d in panels}
    return dict(sources={k:sha256(v).hexdigest() for k,v in raw.items()},verified=out),dict(
            total=[process_time_ns()-start[0],perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    results,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(results,sort_keys=True,indent=2))
