"""Learn which branch to inspect first on A. No held task enters this fit."""
from collections import Counter,defaultdict
from pathlib import Path
import sys

from project_cases import item
from tele_policy import (HERE,NAMES,Ops,PLAN,RESET,Reader,Simulator,Ticket,check,decide,digest,
                         disclosed,dump,fixed,json,load,pin)

ROUTES = ("line","device","mixed")
METHODS = ("nearest","mode","passive","all","table",*ROUTES,"pooled","learnt")
LOSS = 832


def read(name):
    return json.loads((HERE/name).read_bytes())


def sources():
    refs = read("tele_checks.json")
    for k,want in refs["code"].items():
        check(digest(HERE/k)==want,"frozen "+k)
    return {k:digest(HERE/k) for k in ("tele_fit.py","tele_checks.json","project_cases.py","gepa_cases.py")}


def context(task,reasons):
    phone,away,reason = disclosed(task)
    check(reason in reasons,"unknown reason")
    index = reasons.index(reason)
    check(reason.startswith("Your phone")== (index==2),"case convention")
    return phone,2*index+int(away)


def bits(task):
    entry = item(task)
    check(entry is not None,"missing reference")
    return sum(1<<j for j,n in enumerate(NAMES) if n in entry[2]),len(entry[2]-set(NAMES))


def assess(out,goal,unknown,cost):
    if out is None:
        return [0,0,LOSS,-LOSS,1]
    check(0<=out<32 and 0<=cost<=LOSS,"range")
    size = goal.bit_count()+out.bit_count()+unknown
    score = 20000*(goal&out).bit_count()//size if size else 10000
    return [score,int(out==goal and not unknown),cost,score-cost,0]


def bill(audit):
    check(len(audit)<=10 and audit.count(RESET)<=1,"budget")
    return sum(256 if k==RESET else 64 for k in audit)


def total(entries):
    v = dict(zip(("f1","hit","cost","net","failed"),map(sum,zip(*entries,strict=True)),strict=True))
    check(v["f1"]-v["cost"]==v["net"],"accounting")
    return dict(v,n=len(entries))


def modal(xs):
    values = Counter(xs)
    return min(values,key=lambda a:(-values[a],a))


def key(xs):
    return "".join(map(str,xs))


def train(repo,folder):
    known = sources()
    ops = Ops(folder)
    try:
        sim = Simulator(repo)
        check(sim.snapshot.names==read("tele_checks.json")["bindings"],"upstream")
        tasks,parts = load(repo,"telecom")
        cases = [tasks[i] for i in parts["A"]]
        reasons = sorted(set(disclosed(t)[2] for t in cases))
        check(len(reasons)==3 and len(cases)==55,"calibration")
        modes = defaultdict(list)
        table = defaultdict(list)
        base,all_scores = [],defaultdict(list)
        groups = defaultdict(list)
        counters = defaultdict(Counter)
        setups = Counter()
        stream = []
        for task in cases:
            phone,x = context(task,reasons)
            goal,unknown = bits(task)
            check(unknown==0,"unexpected training label")
            base.append(goal)
            modes[str(x)].append(goal)
            outputs = {}
            for method in ("all","passive",*ROUTES):
                case = sim.open(task["initial_state"])
                setups[method] += case.started
                sensor = Reader(Ticket(case).invoke,phone)
                if method=="all":
                    state = key([x,*sensor.all()])
                    table[state].append(goal)
                    from tele_policy import direct
                    out = direct(x>=4,x%2,sensor.line,sensor.card,sensor.roam,sensor.usage)
                elif method=="passive":
                    out = fixed(sensor,x>=4,x%2,False)
                else:
                    out = decide(ops,sensor,x>=4,x%2,ROUTES.index(method))
                counters[method].update(case.audit)
                values = assess(out,goal,unknown,bill(case.audit))
                all_scores[method].append(values)
                outputs[method] = out,case.audit,values
            check(len({outputs[m][0] for m in ("all",*ROUTES)})==1,"answer invariance")
            groups[str(x)].append([outputs[m][2][3] for m in ROUTES])
            stream.append([x,state,goal,outputs])

        def optimize(pack):
            sums = list(map(sum,zip(*pack,strict=True)))
            return dict(order=ops.choose(sums,len(pack)),values=sums,n=len(pack))
        grouped = {k:optimize(vals) for k,vals in groups.items()}
        pooled = optimize(sum(groups.values(),[]))
        tables = {k:modal(vals) for k,vals in table.items()}
        return dict(phase="A",code=known,plan=PLAN,ids=pin(dump(parts["A"])),record=pin(dump(stream)),
              ordered_reasons=pin(dump(reasons)),grouped=grouped,pooled=pooled,
              initializations=dict(setups),calls={k:dict(v) for k,v in counters.items()},
              scores={k:total(v) for k,v in all_scores.items()},tables=tables,global_mode=modal(base),
              modes={k:modal(v) for k,v in modes.items()},conflicts=sum(len(set(v))>1 for v in table.values()))
    finally:
        ops.close()


if __name__=="__main__":
    print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
