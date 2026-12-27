"""Cold six-archive verification. Rebuild the 14 panels and all modes without the menu scorer."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import struct
import sys
from time import process_time_ns, perf_counter_ns

from prefix import encoded,root
from ..student_teacher_crossturn import match_review as m

a,g,check = m.a,m.g,m.check
HOME = Path(__file__).parent
NUMBERS = tuple(map("".join,product("012",repeat=3)))


def training(repo):
    _,_,_,owners,_ = g.host.load(repo)
    grid = m.slots(repo,"retail",owners)
    people = {u for group in grid.values() for _,u,_ in group}
    candidates = []
    for subset in combinations(people,3):
        staged = []
        for i,count in enumerate((9,9,5,1)):
            rows = [row for row in grid[i] if row[1] in subset]
            staged.extend(rows[:count])
        if sorted(Counter(u for _,u,_ in staged).values())==[7,8,9]:
            candidates.append((sorted(root(["post-turn-owner",u]) for u in subset),staged))
    check(len(candidates)==13)
    fitted = {"airline-00":a.supervised(repo,"airline")[:24]}
    for i,(_,rows) in enumerate(sorted(candidates)):
        fitted["retail-%02d"%i] = [r[-1] for r in rows]
    encoded_tables = json.loads((HOME/"models.json").read_bytes())["tables"]
    for key,items in fitted.items():
        for i,index in product(range(3),repeat=2):
            expected = a.tally([r[index] for r in items[i::3]])
            check(bytes.fromhex(encoded_tables[key][i][index])==struct.pack("<90H",*expected))
    return fitted


def card(p):
    return (p,max(range(3),key=p.__getitem__),
            tuple(int(p[2]>=F(1,z)) for z in (2,5,10)))


def prob(lessons,x):
    original = a.fit(lessons,x)
    n = Counter(y for _,y in lessons)
    raw = [v/(n[i]+1) for i,v in enumerate(original)]
    clean = tuple(v/sum(raw) for v in raw)
    return card(original),card(clean)


def matrix(rows):
    book = {key:[t[int(key[i%3])] for i,t in enumerate(rows)] for key in NUMBERS}
    table = []
    for i in range(30):
        items = {key:prob(training,i) for key,training in book.items()}
        for name,guess in (("uniform",(F(1,3),)*3),("reply",(F(2,3),F(1,6),F(1,6))),
                           ("rule",(F(1,6),F(2,3),F(1,6)) if i<12 else (F(2,3),F(1,6),F(1,6)))):
            items[name] = (card(guess),)*2
        table.append(items)
    return table


def observations(repo,d,ref,matrices):
    users = defaultdict(Counter)
    signatures = [sha256(json.dumps({k:t[i] for k,t in matrices.items()},
                  default=str,sort_keys=True,separators=(",",":")).encode()).hexdigest() for i in range(30)]
    check(signatures==ref["response_rows"])
    stream = sha256()
    for j,(_,owner,replays) in enumerate(a.material(repo,d,False)):
        for t,ep in enumerate(replays):
            for k,(x,y) in enumerate(a.observe(ep)):
                stream.update(encoded([j,t,k,x,signatures[x]]))
                check(y is not None)
                users[owner][x,y] += 1
            history = ep["messages"]
            for i,row in enumerate(history[1:],1):
                if row["role"]!="assistant" or history[i-1]["role"]!="tool":
                    continue
                calls = row.get("tool_calls") or ()
                if calls and calls[0]["name"]=="transfer_to_human_agents":
                    order = sum(r["role"]=="assistant" and bool(r.get("tool_calls"))
                                for r in history[:i])-1
                    x,y = list(a.observe(ep))[order]
                    check(y==2)
                    users[owner][x,2] -= 1
                    users[owner][x,3] += 1
    check(stream.hexdigest()==ref["approved_sequenced"])
    counts = sum(users.values(),Counter())
    mass = {k:sum(F(data[k],sum(data.values())) for data in users.values())/len(users) for k in counts}
    check(sum(counts.values())==ref["labels"] and sum(mass.values())==1)
    return mass,counts


def charges(samples,table,t,v):
    w,n = samples
    metrics = [F(0)]*16
    for k,amount in n.items():
        x,truth = k
        label = min(truth,2)
        positive = truth>=2
        row,guess,flags = table[x][t][v]
        metrics[0] += w[k]*sum((p-int(i==label))**2 for i,p in enumerate(row))
        metrics[1] += w[k]*(guess==label)
        for b,r,alarm in ((2,4,int(guess==2)),(5,1,flags[0]),(8,4,flags[1]),(13,9,flags[2])):
            if alarm and positive:
                metrics[b+1] += amount
                if b==8:
                    metrics[11+truth-2] += amount
            if alarm and not positive:
                metrics[b] += w[k]
                metrics[b+2] += amount
            if not alarm and positive:
                metrics[b] += w[k]*r
    # Zero counts not incremented in the main implementation are anonymous integers.
    for i in (3,4,6,7,9,10,11,12,14,15):
        check(metrics[i].denominator==1)
        metrics[i] = int(metrics[i])
    return tuple(metrics)


def mean(seq):
    return tuple(sum(q,F(0))/len(q) for q in zip(*seq,strict=True))


def compare(saved,values):
    check(len(saved)==len(values) and all(abs(float(x)-y)<1e-9 for x,y in zip(values,saved,strict=True)))


def verify(samples,panels,answer):
    measured = {}
    members = {"gpt":["000"],"claude":["111"],"o4":["222"],
               "one":[k for k in NUMBERS if len(set(k))==1],
               "two":[k for k in NUMBERS if len(set(k))==2],
               "three":list(filter(lambda k:len(set(k))==3,NUMBERS)),
               "cycle":["012","120","201"],"reply":["reply"],"rule":["rule"],"uniform":["uniform"]}
    for v,key in enumerate(("raw","balanced")):
        info = answer["versions"][key]
        raw = {name:{t:charges(samples,table,t,v) for t in info["assignment_order"]}
               for name,table in panels.items()}
        for i,t in enumerate(info["assignment_order"]):
            compare(info["assignments"][i],mean([q[t] for q in raw.values()]))
        grouped = {name:{kind:mean([values[k] for k in codes]) for kind,codes in members.items()}
                   for name,values in raw.items()}
        for name,g in grouped.items():
            for i,kind in enumerate(info["group_names"]):
                compare(info["cohorts"][name][i],[g[kind][j] for j in (0,8,9,10,3,4)])
        combined = {kind:mean([g[kind] for g in grouped.values()]) for kind in members}
        for name,group in combined.items():
            compare([info["comparison"][name][x] for x in info["assignment_fields"]],group)
        measured[key] = combined["three"]
    before,after = measured.values()
    check((after[0]<=before[0] and after[8]<before[8] and after[9]>before[9])==answer["correction_better"])
    return len(panels)*30*2


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    raw = {k:(HOME/(k+".json")).read_bytes() for k in ("models","actions","results")}
    models = training(repo)
    refs = json.loads(raw["actions"])["domains"]
    summary = json.loads(raw["results"])["domains"]
    counts = {}
    for d in ("airline","retail"):
        tables = {k:matrix(v) for k,v in models.items() if not k.startswith(d)}
        data = observations(repo,d,refs[d],tables)
        counts[d] = verify(data,tables,summary[d])
    return dict(summary_vectors=counts,hashes={k:sha256(v).hexdigest() for k,v in raw.items()}),dict(
                total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    data,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))
