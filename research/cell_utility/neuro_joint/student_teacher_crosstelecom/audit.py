"""Direct reconstruction from raw user/assistant logs, using declared operation types."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import ast
import json
import sys

from prefix import encoded,root,task_root
from ..student_teacher_crosslongest import audit as ref

HERE = Path(__file__).parent
check = ref.check
SCHEMES = ("lookup","profile","service_lookup","service_profile")
TYPES = ("pure","base",*ref.LEVELS)
MAIN = "1/three/pure"
ZERO = F(0)


def declarations(path):
    roles = {}
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node,ast.FunctionDef):
            for deco in node.decorator_list:
                if isinstance(deco,ast.Call) and ast.unparse(deco.func)=="is_tool":
                    roles[node.name] = deco.args[0].attr
    return roles


def tape(tasks,variant,agent,user,counters,labels):
    def kind(name):
        if name in user:
            if user[name]=="WRITE" and not variant.startswith("service_"):
                return 4
            return 3
        if name=="get_available_plan_ids":
            counters["helper"] += 1
            return 3
        if agent[name]!="READ":
            return 4
        if name.startswith("get_customer_by_"):
            return int(name.endswith("_id") or variant.endswith("profile"))
        return 2

    for task in sorted(tasks):
        for _,raw in sorted(tasks[task].items()):
            visible = []
            for msg in raw:
                role = msg["role"]
                if role=="user" and msg.get("tool_calls"):
                    counters["hidden_calls"] += 1
                elif role=="tool" and msg["requestor"]!="assistant":
                    check(msg["requestor"]=="user")
                    counters["hidden_results"] += 1
                else:
                    visible.append(msg)
            steps,history,trace,seen_user = [],[],[],False
            for i,row in enumerate(visible):
                if row["role"]=="tool":
                    counters["results"] += 1
                    continue
                if row["role"]=="user":
                    counters["users"] += 1
                    seen_user = True
                    trace.append(0)
                    continue
                check(row["role"]=="assistant")
                calls = row.get("tool_calls") or []
                if not calls:
                    counters["reply"] += 1
                    trace.append(1)
                    continue
                counters["batches"] += 1
                counters["parallel"] += int(len(calls)>1)
                name = calls[0]["name"]
                if name in user:
                    counters["user_only_"+user[name].lower()] += 1
                ids = [item["id"] for item in calls]
                j = i+1+len(calls)
                results = visible[i+1:j]
                slots = [ids.index(obj["id"]) for obj in results]
                check(all(obj["role"]=="tool" for obj in results))
                if len(results)<len(calls):
                    counters["incomplete"] += 1
                    break
                check(sorted(slots)==list(range(len(calls))))
                family = kind(name)
                broad = 6*family+3*(len(ids)>1)+min(2,len(history))
                code = 48*broad+8*(history[-1] if history else 5)
                state = code+4*seen_user+2*(2 in history)+(4 in history)
                trace += [family+2,len(ids)]+[32+slot for slot in slots]
                prefix = bytes(trace)
                ids = [state]
                for size in (1,2,4,8):
                    cut = steps[-size] if len(steps)>=size else 0
                    ids.append((state,int(cut>0),prefix[cut:]))
                counters["predicted"] += 1
                check(j<len(visible) and visible[j]["role"]=="assistant")
                actions = visible[j].get("tool_calls") or []
                if actions:
                    nxt = actions[0]["name"]
                    y = 3 if nxt=="transfer_to_human_agents" else 2 if kind(nxt)==4 else 1
                    if nxt in user:
                        labels[user[nxt]] += 1
                else:
                    y = 0
                yield task,tuple(ids+[prefix]),y
                history.append(family)
                steps.append(len(trace))
                seen_user = False


def tables(repo):
    models,joins,library,sizes = ref.prepare(repo)
    groups = defaultdict(list)
    for idx,(panels,_,school) in joins.items():
        m = sum(bool(t) for t in panels)
        label = {"000":"gpt","111":"claude","222":"o4"}.get(school,"three")
        groups[f"{m}/{label}"].append(idx)
    check(len(groups)==16 and len(joins)==936)
    mask = {key:sum(1<<i for i in ids) for key,ids in groups.items()}
    prices = {key:F(sum(sizes[i] for i in ids),len(ids)) for key,ids in groups.items()}
    # Keep a list of all contributors to each key, and only the all-positive subset.
    represented = [defaultdict(int) for l in ref.LEVELS]
    positives = [defaultdict(int) for l in ref.LEVELS]
    for idx,table in enumerate(library):
        for pos,rows in enumerate(table):
            for key,cases in rows.items():
                represented[pos][key] += 2**idx
                if all(truth for _,_,truth in cases):
                    positives[pos][key] += 2**idx
    @lru_cache(None)
    def posterior(h):
        return sum(2**j for j,model in enumerate(models) if ref.build.predict(model,h)[1][1])

    @lru_cache(None)
    def decisions(keys):
        whole = 2**len(models)-1
        unseen = whole
        accumulated = 0
        direct = [tab.get(k,0) for tab,k in zip(positives,keys,strict=True)]
        for i in range(len(keys)-1,-1,-1):
            accumulated += unseen & direct[i]
            unseen &= ~represented[i].get(keys[i],0)
        report = (accumulated,posterior(keys[0]),*direct,whole-unseen,
                  whole if 576<=keys[0]<864 else 0)
        return ref.digest(report),report
    return decisions,mask,prices

def objective(trials,masks):
    # One row per task, with a count for every action and rule in every deployment group.
    sizes = {key:value.bit_count() for key,value in masks.items()}
    passes = {key+"/"+rule:[] for key in masks for rule in TYPES}
    passes.update({name:[] for name in ("always","detail","never","local")})
    coverage = Counter()
    target = Counter()
    baseline = []
    for history in trials.values():
        n = len(history)
        totals = Counter(y for _,y in history)
        target += totals
        baseline.append(F(4*(totals[2]+totals[3]),n))
        for name,mask in masks.items():
            count = [[0]*4 for rule in TYPES]
            supported = 0
            for results,y in history:
                supported += (results[8]&mask).bit_count()
                for k in range(len(TYPES)):
                    count[k][y] += (results[k]&mask).bit_count()
            coverage[name] += F(supported,n*sizes[name]*len(trials))
            for rule,vector in zip(TYPES,count,strict=True):
                passes[name+"/"+rule].append((n,sizes[name],vector))
        detail = Counter(y for results,y in history if results[9])
        passes["always"].append((n,1,[totals[y] for y in range(4)]))
        passes["detail"].append((n,1,[detail[y] for y in range(4)]))
        for tag in ("never","local"):
            passes[tag].append((n,1,[0]*4))
    n = target.total()
    costs = {}
    average = sum(baseline)/len(trials)
    for name,rows in passes.items():
        gain,mass = [],[]
        tp,xfer,fp = ZERO,ZERO,ZERO
        for steps,ncases,(reply,read,act,hand) in rows:
            tp += F(act,ncases)
            xfer += F(hand,ncases)
            fp += F(reply+read,ncases)
            mass.append(F(reply+read+act+hand,ncases*steps))
            gain.append(F(4*(act+hand)-reply-read,ncases*steps))
        mean = sum(gain)/len(trials)
        freq = sum(mass)/len(trials)
        costs[name] = (mean,average-mean,freq,tp,xfer,fp,
                       (tp+xfer)/(target[2]+target[3]) if target[2]+target[3] else None,
                       tp/target[2] if target[2] else None,xfer/target[3] if target[3] else None,
                       fp*1000/n,sum(q>0 for q in gain),sum(q==0 for q in gain),
                       sum(q<0 for q in gain),min(gain),max(gain),mean/freq if freq else None)
    margin = min((costs[MAIN][0]-scores[0],name) for name,scores in costs.items() if name!=MAIN)
    decision = dict(never=costs[MAIN][0]>0,per_task=costs[MAIN][12]==0,strong=margin[0]>0,
                    minimum=margin)
    return dict(tasks=len(trials),steps=n,labels=[target[y] for y in range(4)],coverage=coverage,
                metrics=costs,decision=decision)


def render(obj):
    if isinstance(obj,F):
        return round(float(obj),10)
    if isinstance(obj,(tuple,list)):
        return [render(v) for v in obj]
    if isinstance(obj,dict):
        return {k:render(v) for k,v in obj.items()}
    return obj


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    source = (HERE/"actions.json").read_bytes()
    doc = json.loads(source)
    result = (HERE/"results.json").read_bytes()
    claim = json.loads(result)
    check(claim["actions"]==sha256(source).hexdigest())
    for file,expected in doc["files"].items():
        check(sha256((HERE/file).read_bytes()).hexdigest()==expected)
    check(doc["source"]==sha256((ref.HERE/"models.json").read_bytes()).hexdigest())
    declarations_home = repo/"src"/"tau2"/"domains"/"telecom"
    agent = declarations(declarations_home/"tools.py")
    user = declarations(declarations_home/"user_tools.py")
    observed = json.loads((HERE.parents[1]/"recheck"/"exposure.json").read_bytes())
    decisions,masks,prices = tables(repo)
    check(render(prices)==claim["bytes"])
    check(claim["fields"]=="saving cost volume op handoff fp recall op_recall handoff_recall fp1000 wins ties losses worst best max_fee".split())
    studies = {s:dict(full={},common={}) for s in SCHEMES}
    extra = {}
    count = 0
    for name in ("gpt","claude","o4"):
        target = doc["targets"][name]
        filename = target["path"]
        check("_telecom_default_" in filename and Path(filename).name.startswith(name+"-"))
        contents = (repo/filename).read_bytes()
        check(sha256(contents).hexdigest()==target["digest"] in observed["assets"]["tau_telecom"])
        tasks = defaultdict(dict)
        histories = json.loads(contents)["simulations"]
        for episode in histories:
            key = task_root("telecom",episode["task_id"])
            tasks[key][episode["trial"]] = episode["messages"]
        check(root(sorted(tasks))==target["keys"] and len(histories)==456)
        check(len(tasks)==target["task_overlap"]==114 and all(len(v)==4 for v in tasks.values()))
        check(set(tasks)<=set(observed["telecom_tasks"]))
        stamps = {}
        for variant in SCHEMES:
            documented = doc["coverage"][name][variant]
            counters,labels = Counter(),Counter()
            digest = sha256()
            by_task = defaultdict(list)
            coarse,seen = set(),set()
            length = 0
            for code,keys,y in tape(tasks,variant,agent,user,counters,labels):
                stamp,bits = decisions(keys)
                coarse.add(keys[0])
                seen.add(keys[-1])
                digest.update(encoded([length,keys[0],keys[-1].hex(),stamp]))
                length += 1
                by_task[code].append((bits,y))
            check(length==documented["steps"] and set(by_task)==set(tasks))
            check(len(coarse)==documented["coarse"] and len(seen)==documented["distinct"])
            check(digest.hexdigest()==documented["signature"])
            check(not counters.pop("helper",0))
            counts = {k:v for k,v in documented.items()
                      if k not in ("steps","coarse","distinct","empty","signature")}
            check(counters==Counter(counts) and documented["empty"]==0)
            if name in extra:
                check(extra[name]==labels)
            extra[name] = labels
            stamps[variant] = digest.hexdigest()
            full = objective(by_task,masks)
            studies[variant]["full"][name] = full
            # Every one of the 114 tasks occurs for each teacher.
            common = {k:v for k,v in full.items() if k!="metrics"}
            studies[variant]["common"][name] = {**common,"primary":full["metrics"][MAIN]}
            count += len(full["metrics"])*len(claim["fields"])
        if name!="claude":
            check(stamps["lookup"]==stamps["service_lookup"])
            check(stamps["profile"]==stamps["service_profile"])
    for study in studies.values():
        study["overall"] = {tag:all(x["decision"][tag] for x in study["full"].values())
                            for tag in ("never","per_task","strong")}
    check(render(studies)==claim["studies"])
    check(ref.ref.base.sign(studies)==claim["exact"])
    return dict(source=sha256(result).hexdigest(),checked=count,unregistered_labels=extra,
                shared_tasks=len(tasks),action_streams=12),dict(total=[
                process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(timing,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
