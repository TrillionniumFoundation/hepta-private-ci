"""Cold audit from raw messages, without Endpoint, the streaming learner or its scoring functions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from prefix import DOMAINS,encoded,root,task_root
from ..student_teacher_lift import gateway as g

check = g.check
DIR = Path(__file__).parent
TEACHERS = ("gpt","claude","o4")


def material(repo,d,learning):
    if d=="airline":
        archive,fit,cases,grant = g.inventory(repo,g.environment(repo)[1])
        keep = set(fit)
    else:
        _,_,archive,fit,cases = g.host.load(repo)
        ids = sorted(set(fit.values()),key=lambda x:root(["authorized-replay-1",x]))
        keep = {k for k in fit if ids.index(fit[k])%4!=3}
    db = defaultdict(dict)
    for teacher in TEACHERS:
        for msg in archive[teacher]:
            key = task_root(d,msg["task_id"])
            if key not in (keep if learning else cases):
                continue
            if learning and msg["reward_info"]["reward"]!=1:
                continue
            db[key,msg["trial"]][teacher] = msg
    return [(pair,cases[pair[0]].owner if not learning else None,
             [db[pair][t] for t in TEACHERS]) for pair in sorted(db) if len(db[pair])==3]


def tool(name):
    if name.startswith("find_user_id_by_"):
        return 0
    if name=="get_user_details":
        return 1
    if name in ("get_reservation_details","get_order_details"):
        return 2
    if name.startswith(("list_","search_","get_")) or name=="calculate":
        return 3
    return 4


def observe(episode):
    messages = episode["messages"]
    ordinal = 0
    for j,message in enumerate(messages):
        if message["role"]!="assistant":
            continue
        calls = message.get("tool_calls") or ()
        if not calls:
            continue
        t = j+1+len(calls)
        check(t<=len(messages) and all(m["role"]=="tool" for m in messages[j+1:t]))
        check(sorted(c["id"] for c in calls)==sorted(m["id"] for m in messages[j+1:t]))
        x = tool(calls[0]["name"])*6+3*int(len(calls)>1)+min(ordinal,2)
        ordinal += 1
        if t==len(messages):
            yield x,None
            continue
        check(messages[t]["role"]=="assistant")
        nxt = messages[t].get("tool_calls") or ()
        yield x,(0 if not nxt else 2 if tool(nxt[0]["name"])==4 else 1)


def supervised(repo,d):
    labels = []
    for key,_,episodes in material(repo,d,True):
        stamp = root(["post-tool-matched-1",d,*key])
        rows = [[(x,y) for x,y in observe(ep) if y is not None] for ep in episodes]
        for j,row in enumerate(zip(*rows)):
            labels.append((j,stamp,row))
    return [v for _,_,v in sorted(labels)]


def tally(examples):
    table = Counter(examples)
    return [table[x,y] for x in range(30) for y in range(3)]


def train(rows,expected):
    controls = [[triple[t] for triple in rows] for t in range(3)]
    check(expected["single"]==[tally(group) for group in controls])
    mixtures = []
    for i in range(3):
        selected = [(t,evidence[t]) for j,evidence in enumerate(rows) for t in range(3)
                    if (t-j)%3==i]
        merged = [v for _,v in selected]
        shards = [[point for t,point in selected if t==k] for k in range(3)]
        official = expected["mixed"][i]
        check(official["central"]==tally(merged) and official["half"]==tally(merged[:len(rows)//2]))
        check(official["shards"]==[tally(rows) for rows in shards])
        mixtures.append((merged,shards))
    return controls,mixtures


def fit(rows,x,level=2):
    levels = (rows,[a for a in rows if x//6==a[0]//6],[a for a in rows if x==a[0]])
    prior = (F(1,3),)*3
    for block in levels[:1+level]:
        hist = Counter(y for _,y in block)
        prior = tuple((hist[y]+3*prior[y])/(3+len(block)) for y in range(3))
    return prior


def alternatives(source,target,x):
    controls,mixtures = source
    base = (F(2,3),F(1,6),F(1,6))
    out = {"reply":[base],"uniform":[(F(1,3),)*3],
           "rule":[(base[1],base[0],base[2]) if x<12 else base]}
    for name,packet in zip(TEACHERS,controls,strict=True):
        out[name] = [fit(packet,x)]
    for (old,pieces),(new,_) in zip(mixtures,target[1],strict=True):
        independent = [fit(v,x) for v in pieces]
        shifted = [(i+6 if 6<=i<18 else i-12 if 18<=i<24 else i,j) for i,j in old]
        half = len(old)//2
        for name,entry in (("source",fit(old,x)),("central",fit(sum(pieces,[]),x)),
                           ("target",fit(new,x)),("blend",fit(old[:half]+new[:half],x)),
                           ("permuted",fit(shifted,x)),("frequency",fit(old,x,0)),
                           ("average",tuple(sum(s)/3 for s in zip(*independent,strict=True)))):
            out.setdefault(name,[]).append(entry)
        out.setdefault("device",[]).extend(independent)
    return out


def audit(repo,d,table,archive,report):
    def freeze(x):
        return json.dumps(x,sort_keys=True,separators=(",",":"),default=str).encode()
    cached = [freeze(x) for x in table]
    expected = archive["summary"][d]
    check(sha256(b"\n".join(cached)).hexdigest()==expected["response"])
    dig = sha256()
    by_user = defaultdict(Counter)
    by_group = defaultdict(Counter)
    for n,(_,owner,episodes) in enumerate(material(repo,d,False)):
        for t,ep in enumerate(episodes):
            for j,(x,y) in enumerate(observe(ep)):
                dig.update(encoded([n,t,j,x]))
                dig.update(cached[x])
                if y is not None:
                    by_user[owner][x,y]+=1
                    by_group[TEACHERS[t]][x,y]+=1
                    by_group["succeeded" if ep["reward_info"]["reward"]==1 else "failed"][x,y]+=1
    check(dig.hexdigest()==expected["forecasts"])
    pooled = sum(by_user.values(),Counter())
    check(sum(pooled.values())==report["labels"] and len(by_user)==report["owners"])
    improve = {}
    for name,metrics in report["metrics"].items():
        charge,success = {},{}
        for x,y in pooled:
            options = table[x][name]
            raw = sum(1-2*p[y]+sum(w*w for w in p) for p in options)
            charge[x,y] = raw/len(options)
            success[x,y] = F(sum(p.index(max(p))==y for p in options),len(options))
        def score(y,rows):
            return sum(y[k]*q for k,q in rows.items())/sum(rows.values())
        def aggregate(fn):
            return [score(fn,w) for w in by_user.values()]
        def same(expected,actual):
            check(abs(expected-float(actual))<1e-9)
        improve[name] = aggregate(charge)
        for fn,label in ((charge,"brier"),(success,"accuracy")):
            same(metrics[label],sum(aggregate(fn))/len(by_user))
            same(metrics["micro_"+label],score(fn,pooled))
        for key,sample in by_group.items():
            same(metrics["micro_slices"][key],score(charge,sample))
    for name,stats in report["comparisons"].items():
        paired = [x-y for x,y in zip(improve[name],improve["source"],strict=True)]
        same(stats["improvement"],sum(paired)/len(paired))
        same(stats["leave_one_min"],(sum(paired)-max(paired))/(len(paired)-1))
        same(stats["leave_one_max"],(sum(paired)-min(paired))/(len(paired)-1))
        check(stats["wins"]==sum(gain>0 for gain in paired))
        check(stats["ties"]==sum(gain==0 for gain in paired))
        check(stats["losses"]==sum(gain<0 for gain in paired))
    return dict(owners=len(by_user),predictions=sum(pooled.values()),modes=len(improve),
                slices=len(by_group))


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    raw = {k:(DIR/(k+".json")).read_bytes() for k in ("models","actions","results")}
    models,actions,results = [json.loads(v) for v in raw.values()]
    check(all(not block.get("protocol_rejected",0) for block in models["accounts"].values()))
    check(all(not s["counts"].get("protocol_rejected",0) for s in actions["summary"].values()))
    rows = {d:supervised(repo,d) for d in DOMAINS}
    n = min(map(len,rows.values()))//6*6
    check(n==models["budget"])
    models2 = {d:train(rows[d][:n],models["tables"][d]) for d in DOMAINS}
    output = {}
    for d in DOMAINS:
        other, = [v for v in DOMAINS if v!=d]
        forecasts = [alternatives(models2[other],models2[d],x) for x in range(30)]
        output[d] = audit(repo,d,forecasts,actions,results["domains"][d])
    return dict(inputs={k:sha256(v).hexdigest() for k,v in raw.items()},checked=output),dict(
        total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    data,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))
