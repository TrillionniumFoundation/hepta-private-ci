"""Which observed positive steps even have a source witness? Exposed diagnostic only."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from . import audit as raw

HERE,check = raw.HERE,raw.check
Z = F(0)
CONDITIONS = ("any","positive","pure")


def support(repo):
    heads,joins,library,sizes = raw.ref.prepare(repo)
    main = [i for i,(order,_,t) in joins.items() if sum(bool(k) for k in order)==1
            and len(set(t))==3]
    check(len(main)==234)
    layers = [defaultdict(lambda:[0,0,0]) for _ in raw.ref.LEVELS]
    for i,tree in enumerate(library):
        for table,rows in zip(tree,layers,strict=True):
            for key,witnesses in table.items():
                signs = [positive for j,d,positive in witnesses]
                rows[key][0]+=1<<i
                if any(signs):
                    rows[key][1]+=1<<i
                if all(signs):
                    rows[key][2]+=1<<i

    @lru_cache(None)
    def base(h):
        mask = 0
        for i,(counts,by_type,by_size,by_history) in enumerate(heads):
            num,den = 1+counts[2],counts.total()+3
            for group,k in ((by_type,h//288),(by_size,h//48),(by_history,h)):
                vector = group.get(k)
                if vector:
                    num,den = 3*num+den*vector[2],den*(3+vector.total())
            if 5*num>=den:
                mask |= 1<<i
        return mask
    return len(heads),main,layers,base


def ceiling(columns,n,main,truth,oracle):
    # Each column combines an action support mask with observed masses at one key.
    # Gains use only positive columns for the relaxed upper bound. Recall can use every hit.
    aggregate = defaultdict(lambda:[Z,0,0])
    for support,(value,op,hand) in columns:
        if support:
            row = aggregate[support]
            row[0]+=max(value,Z) if oracle else value
            row[1]+=op
            row[2]+=hand
    returns = []
    for i in range(n):
        total = [Z,0,0]
        for mask,w in aggregate.items():
            if mask>>i&1:
                for j in range(3):
                    total[j] += w[j]
        returns.append(total)
    def ratios(amount,op,handoff):
        return (amount,F(op+handoff,truth[2]+truth[3]),F(op,truth[2]),F(handoff,truth[3]))
    rates = [ratios(*row) for row in returns]
    primary = tuple(sum(q[i] for q in (rates[j] for j in main))/len(main) for i in range(4))
    peak = tuple(max(row[i] for row in rates) for i in range(4))
    report = dict(primary=primary,peak=peak,positive=sum(q[0]>0 for q in rates),
                  recall_possible=sum(q[1]>0 for q in rates),digest=raw.ref.ref.base.sign(rates))
    if oracle:
        report["union"] = ratios(*(sum(row[i] for row in aggregate.values()) for i in range(3)))
    return report


def study(sessions,source,record):
    n,main,layers,base = source
    counts = Counter()
    totals = Counter()
    for examples in sessions.values():
        for x,y in examples:
            counts[x,y] += F(1,len(sessions)*len(examples))
            totals[y] += 1
    elements = [defaultdict(lambda:[Z,0,0]) for layer in layers]
    # An R key determines every shallower key. Keep all arguments for the support ceiling.
    arguments = {}
    for examples in sessions.values():
        for x,y in examples:
            check(arguments.setdefault(x[-1],x)==x)
            for i,k in enumerate(x):
                elements[i][k][1] += y==2
                elements[i][k][2] += y==3
    for (x,y),mass in counts.items():
        for i,key in enumerate(x):
            elements[i][key][0] += (4 if y>=2 else -1)*mass
    results = {}
    def put(key,columns,oracle=False):
        results[key] = ceiling(columns,n,main,totals,oracle)
        if not oracle:
            v = record["metrics"]["1/three/"+key]
            check(raw.render(results[key]["primary"])==[v[0],*v[6:9]])
    def data(i,j):
        for k,values in elements[i].items():
            yield layers[i].get(k,(0,0,0))[j],values
    for i,tag in enumerate(raw.ref.LEVELS):
        put(tag,data(i,2))
        for j,condition in enumerate(CONDITIONS):
            put(tag+"/"+condition,data(i,j),True)
    for j,condition in enumerate(CONDITIONS):
        put("H_R/"+condition,((layers[0].get(arguments[k][0],(0,0,0))[j],values)
                              for k,values in elements[-1].items()),True)
    def longest():
        for k,values in elements[-1].items():
            bits = 0
            for table,item in zip(layers,arguments[k],strict=True):
                any_row,positive,all_row = table.get(item,(0,0,0))
                bits = (bits&~any_row)|all_row
            yield bits,values
    put("pure",longest())
    put("base",((base(k),v) for k,v in elements[0].items()))
    return results


def run(repo):
    old = (HERE/"results.json").read_bytes()
    claim = json.loads(old)
    register = json.loads((HERE/"actions.json").read_bytes())
    tick = process_time_ns(),perf_counter_ns()
    source = support(repo)
    d = repo/"src"/"tau2"/"domains"/"telecom"
    official,acting = raw.declarations(d/"tools.py"),raw.declarations(d/"user_tools.py")
    tables = {}
    for name,target in register["targets"].items():
        data = (repo/target["path"]).read_bytes()
        check(sha256(data).hexdigest()==target["digest"])
        tasks = defaultdict(dict)
        for episode in json.loads(data)["simulations"]:
            tasks[raw.task_root("telecom",episode["task_id"])][episode["trial"]] = episode["messages"]
        tables[name] = {}
        for mode in ("lookup","service_lookup"):
            sessions = defaultdict(list)
            for task,x,y in raw.tape(tasks,mode,official,acting,Counter(),Counter()):
                sessions[task].append((x,y))
            check(len(sessions)==114)
            tables[name][mode] = study(sessions,source,claim["studies"][mode]["full"][name])
    return dict(source=sha256(old).hexdigest(),fields=["saving","recall","operation","handoff"],
                studies=tables),dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    output,runtime = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(runtime,sort_keys=True,indent=2),file=out)
    print(json.dumps(output,sort_keys=True,default=str,separators=(",",":")))
