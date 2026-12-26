"""New workflow panel and descriptive default replays. No target supervision."""
from collections import Counter,defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import process_time_ns as clock

import numpy as np

import prefix
from transfer_domain import adapt,freeze,visibility
from ...data import require
from ..telecom import corpus
from .fit import prepare,predict,hits,first_errors,emit,HERE
from .state import Panel,MISSING

PRIMARY = ("workflow_gpt","workflow_o4")
OTHER = ("default_o4","default_mini")


def workflow(repo,teacher,roster):
    raw = subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),"cat-file",
                                   "blob",adapt.WORKFLOW[teacher]],
                                  env=dict(os.environ,GIT_NO_LAZY_FETCH="1"))
    report = json.loads((freeze.HERE/f"workflow_{teacher}.json").read_text())
    require(hashlib.sha256(raw).hexdigest()==report["archive"],"fixed workflow source")
    data = json.loads(raw)
    require(data["info"]["git_commit"]==visibility.ARCHIVE_COMMIT,"generator")
    index = {(prefix.task_root("telecom",e["task_id"]),e["trial"]):e for e in data["simulations"]}
    require(len(index)==len(data["simulations"])==456 and
            sorted({k for k,t in index})==roster and
            all((k,i) in index for k in roster for i in range(4)),"workflow roster")
    episodes = []
    for task,key in enumerate(roster[76:]):
        for trial in range(4):
            [e] = visibility.agent_view([index[key,trial]])
            episodes.append(corpus.Episode(task,trial,-1,e["messages"],0))
    return episodes


def check_independent(items,panel):
    """Recompute task, trial, role and first-action labels without using state traces."""
    expected = []
    for i,e in enumerate(items):
        previous = None
        for m in e.messages:
            require(visibility.keep(m),"visibility")
            role = m["role"]
            if role=="assistant" and previous in ("user","tool"):
                names = [c["name"] for c in m.get("tool_calls") or []]
                label = 0 if not names else -1
                if len(names)==1 and names[0] in panel.schema.names:
                    label = panel.schema.names.index(names[0])+1
                expected.append((e.task,i,previous=="tool",label))
            previous = role
    actual = np.column_stack((panel.task,panel.trial,panel.after_tool,panel.y))
    require(np.array_equal(np.array(expected),actual),"independent inventory")
    require(np.array_equal(np.bincount(panel.trial).shape,(152,)) and
            np.array_equal(panel.task[panel.ordinal==0],np.repeat(np.arange(38),4)),
            "four attempts per task")


def ceilings(panel):
    results = {}
    n = np.bincount(panel.task)
    for name,x in panel.x.items():
        by_state = defaultdict(Counter)
        impossible = []
        ids = defaultdict(dict)
        for i,row in enumerate(x):
            code = np.ascontiguousarray(row).tobytes()
            label = panel.y[i]
            trial = panel.trial[i]
            if label<0 or ids[trial].setdefault(code,label)!=label:
                impossible.append(trial)
            if label>=0:
                by_state[code][label] += 1./n[panel.task[i]]/len(n)
        results[name] = dict(task_accuracy=float(sum(max(f.values()) for f in by_state.values())),
                             feasible_trials=int(len(ids)-len([t for t in set(impossible) if t in ids])),
                             conflicts=sum(len(f)>1 for f in by_state.values()))
    for left,right in zip(list(results),list(results)[1:]):
        require(results[left]["task_accuracy"]<=results[right]["task_accuracy"]+1.e-10 and
                results[left]["feasible_trials"]<=results[right]["feasible_trials"],"refinement")
    return results


def metrics(panel,pred):
    method,both,ref = hits(panel,pred)
    target = panel.y==panel.detail
    group = panel.task[panel.ordinal==0]
    def whole(rows):
        trials = np.bincount(panel.trial,weights=1-rows)==0
        return np.bincount(group,weights=trials)/np.bincount(group)
    action = np.bincount(panel.task,weights=method)/np.bincount(panel.task)
    rate = dict(actions=action,trials=whole(method),with_details=whole(both))
    item = dict(macro=float(action.mean()),correct=int(method.sum()),first=int(method[panel.ordinal==0].sum()),
                calls=int(method[panel.y!=0].sum()),after_user=int(method[~panel.after_tool].sum()),
                after_tool=int(method[panel.after_tool].sum()),detail_method=int(method[target].sum()),
                detail_position_given_method=int(ref[target].sum()),detail_joint=int(both[target].sum()),
                with_details=int(round(4*rate["with_details"].sum())),
                trials=int(round(4*rate["trials"].sum())),tasks=int((rate["trials"]==1).sum()),
                tasks_with_details=int((rate["with_details"]==1).sum()),
                any_trial=int((rate["trials"]>0).sum()),errors=first_errors(panel,pred))
    return item,rate


def evaluate(repo,tag,frozen):
    start = clock()
    fits,mapping,definitions,roster = frozen
    require(len(roster)==114 and len(set(roster[:76])&set(roster[76:]))==0,"training overlap")
    archive,teacher = tag.split("_")
    items = (workflow(repo,teacher,roster) if archive=="workflow" else
             corpus.stage(repo,"held",roster,teacher)[0])
    panel = Panel(items,mapping,definitions)
    check_independent(items,panel)
    times = dict(projection_ns=clock()-start)
    start = clock()
    guesses = predict(fits,panel)
    times["predict_ns"] = clock()-start
    upper = ceilings(panel)
    scores,rates = {},{}
    for name,pred in guesses.items():
        scores[name],rates[name] = metrics(panel,pred)
        key = name if name in upper else (
            name[:-6] if name.endswith("_ridge") else "full")
        require(scores[name]["macro"]<=upper[key]["task_accuracy"]+1.e-9 and
                scores[name]["trials"]<=upper[key]["feasible_trials"],"state bound")
    return dict(population=panel.counts(),ceilings=upper,models=scores),rates,times


def comparisons(rates):
    pairs = [(name,key,base) for name in PRIMARY for key in ("trials","actions","with_details")
             for base in ("history","length")]
    matrix = np.column_stack([rates[name]["full"][k]-rates[name][b][k] for name,k,b in pairs])
    require(matrix.shape==(38,12),"primary panels")
    rng = np.random.default_rng(24122982)
    boot = np.empty((20000,12))
    for i in range(0,len(boot),200):
        boot[i:i+200] = matrix[rng.integers(38,size=(200,38))].mean(1)
    lo,hi = np.quantile(boot,[.025/12,1-.025/12],axis=0)
    items = []
    for j,(source,metric,reference) in enumerate(pairs):
        d = matrix[:,j]
        items.append(dict(source=source,metric=metric,reference=reference,change=float(d.mean()),
                          interval=[float(lo[j]),float(hi[j])],passed=bool(lo[j]>0),
                          wins=int((d>0).sum()),ties=int((d==0).sum()),losses=int((d<0).sum())))
    return items,all(q["passed"] for q in items if q["metric"]=="trials")


def study(repo):
    manifest,cost,frozen = prepare(repo)
    require(manifest==json.loads((HERE/"lock.json").read_text()),"training lock")
    result,rates = {},{}
    for tag in PRIMARY+OTHER:
        result[tag],rates[tag],cost[tag] = evaluate(repo,tag,frozen)
    items,passed = comparisons(rates)
    return dict(panels=result,tests=items,passed=passed),cost


if __name__=="__main__":
    data,timing = study(Path(sys.argv[1]))
    print(json.dumps(timing,sort_keys=True),file=sys.stderr)
    emit(data)
