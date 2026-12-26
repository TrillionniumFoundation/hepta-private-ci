"""Check task assignments, decisions and the Agentd exchange without native kernels."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from cache_audit import NAMES,baseline,check,draw,source
from cache_tasks import HERE,ref,tasks

N = {"clock":8,"hour":4,"weekend":2,"value":1}


def prefix(name,i):
    if name=="clock":
        return i
    if name=="hour":
        return i-4*(i>=4)
    if name=="weekend":
        return int(i>=4)
    check(name=="value")
    return 0


def route(name,grid,i,x):
    head = prefix(name,i)
    return head*(8//N[name])+sum(x>c for c in grid[head])


def assign(phase,name,cuts):
    rows = [[] for i in range(8)]
    for stamp,i,h,x,y in sorted(phase):
        rows[route(name,cuts,i,x)].append((h,x,y))
    return rows


def prepare(path):
    chrono = []
    abc = source(path)
    for tag,tbl in zip("ABC",abc,strict=True):
        data = tasks(path,tag)[0]
        entries = []
        for i,group in enumerate(data):
            check([(ref(t),t.x,t.y) for t in group]==tbl[i])
            entries.extend((t.stamp,i,ref(t),t.x,t.y) for t in group)
        chrono.append(entries)
    raw = (HERE/"sensor_routes.json").read_bytes()
    config = json.loads(raw)
    plan = sha256(raw).hexdigest()
    check(config["features"]==len(chrono[0]))
    out = {}
    for name,n in N.items():
        rules = config["modes"][name]
        grid = []
        for i in range(n):
            v = sorted(x for stamp,h,k,x,y in chrono[0] if prefix(name,h)==i)
            width = 8//n
            grid.append([v[(len(v)*j)//width-1] for j in range(1,width)])
        check(grid==rules["cuts"])
        a,b,c = [assign(part,name,grid) for part in chrono]
        check([list(map(len,x)) for x in (a,b)]==rules["eligible"])
        fixed = []
        probes = []
        for j,cell in enumerate(rules["cells"]):
            left,right = draw(a[j],3),draw(b[j],5)
            flags,threshold = baseline(left,right,cell)
            probes.extend(left+right)
            fixed.append((flags,threshold))
        check(len({h for h,x,y in probes})==64)
        out[name] = dict(grid=grid,parts=(a,b,c),fixed=fixed,probes=probes)
    probe_file = (HERE/"sensor_probes.json").read_bytes()
    probes = json.loads(probe_file)
    check(probes["plan"]==plan)
    slots = {h:i for phase in chrono[:2] for _,i,h,x,y in phase}
    for name,entry in out.items():
        brief = probes["sets"][name]
        rows = entry["probes"]
        # Directly search all legal integer thresholds rather than observed values.
        def cost(t):
            return sum(20 if x>t else abs(x-y) for _,x,y in rows)
        cut = min(range(-1,max(x for _,x,y in rows)+1),key=lambda v:(cost(v),-v))
        candidates = [-1]+[x for h,x,y in rows if x<=cut]
        entry["cut"] = max(candidates)
        check(cost(cut)==cost(entry["cut"]) and entry["cut"]==brief["pooled"])
        entry["cross"] = {}
        for other,p in out.items():
            bins = [[] for j in range(8)]
            for h,x,y in rows:
                bins[route(other,p["grid"],slots[h],x)].append(abs(x-y))
            mask = [int(sum(g)>20*len(g)) for g in bins]
            check(brief["configs"][other]==dict(sizes=list(map(len,bins)),mask=mask))
            entry["cross"][other] = mask
    return chrono[2],out,plan,sha256(probe_file).hexdigest()


def host(data,plan,name):
    a,b,c = data[name]["parts"]
    tape = sha256()
    words = ("abstain","read")
    records = [Counter() for phase in range(3)]
    slots = []
    def mark(index,row,actions):
        h,x,y = row
        tape.update(h.encode())
        flag = int(abs(y-x)>20)
        stats = records[index]
        for v in actions:
            stats.update(calls=1,correct=int(v==flag),reads=v,loss=20 if v else abs(y-x))
        return words[flag]
    def wire(question,answer):
        tape.update((question+"\n"+json.dumps(answer,separators=(",",":"))+"\n").encode())
    for i in range(8):
        labels = [mark(0,t,[1,0]) for t in draw(a[i],3)]
        held = draw(b[i],5)
        wire(f"A {i}",labels+[h for h,_,_ in held])
        step = int(labels.count("read")>=2)
        score = 0
        for j,t in enumerate(held):
            truth = mark(1,t,[step,0])
            score += int(words[step]==truth)-int(words[0]==truth)
            wire(f"B {i} {j} {words[step]} abstain",[truth])
        choice = int(score>2)
        action = words[choice]
        check(choice==data[name]["fixed"][i][0][0])
        truth = mark(2,c[i][0],[choice])
        wire(f"C {i} {action}",[truth])
        wire(f"R {i} {action} {6+choice} 34",["recorded"])
        slots.append(dict(group=i,candidate=step,selected=choice,cold_action=action,
                          use_correct=int(truth==action),receipts=6+choice))
    totals = {k:[t[k] for t in records] for k in ("calls","reads","correct","loss")}
    return dict(mode=name,gate=plan,**totals,slot_count=8,ledger_records=2*sum(totals["calls"]),
                slots=slots,restarts=8,transcript=tape.hexdigest(),paid_bytes=sum(totals["reads"])*4)


if __name__=="__main__":
    _,data,plan,_ = prepare(Path(sys.argv[1]))
    print(json.dumps(host(data,plan,sys.argv[2]),sort_keys=True,indent=2))
