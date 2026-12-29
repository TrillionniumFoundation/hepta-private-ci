"""Intervention replay. Only aggregate predictions, counts and coverage leave the process."""
from hashlib import sha256
import json
from math import fsum, log
from pathlib import Path
import sys

from transfer_input import Counts, HERE, NAMES, TARGET, TEACHERS, check, donors, ordered, project, stream, train
from transfer_forecast import START, MASKS, forecast, losses, metrics, normalize, weighted, wire
from transfer_score import digest
from workflow_collect import items, verify


PLAN = "e6cb9f56a1161d8f646de80b9fbb796f264c6091"
METHODS = ("preserve","support","original")
TEACHER_IDS = (1,3)


def parse_panel(root,f):
    path = root/f["name"]
    verify(path,f)
    obj = json.loads(path.read_bytes())
    ids = {str(t["id"]) for t in obj["tasks"]}
    check(ids and len(ids)==len(obj["tasks"]), "task set")
    groups = {name:{} for name in ids}
    dropped = 0
    for e in obj["simulations"]:
        name, trial = str(e["task_id"]), e["trial"]
        check(name in ids and type(trial) is int and 0<=trial<4 and trial not in groups[name],
              "task coverage")
        records, skipped = project(e["messages"])
        groups[name][trial] = records
        dropped += skipped
    out = {}
    for key in ordered(ids):
        check(len(groups[key])==4, "all trials required")
        out[key] = [r for i in range(4) for r in groups[key][i]]
    return out,dict(tasks=len(out),trials=4*len(out),scored=sum(map(len,out.values())),
                    no_context=dropped,empty=sum(not v for v in out.values()))


def identify(f):
    t, = [i for i in TEACHER_IDS if f["name"].startswith(TEACHERS[i])]
    kind,flag = f["name"].split("_")[1:3]
    check(kind in ("telecom","telecom-workflow") and flag in
          ("default","op","no-user","no-user-op"),"panel tag")
    check((kind,flag)!=("telecom","default"), "old panel")
    return t,"/".join([NAMES[t],kind,flag])


def cal(p,q,n):
    candidate = p+(8/(8+n))*(q-p)
    return (p if (candidate>=.5)!=(p>=.5) else candidate),candidate,q


def evaluate(tasks,refs):
    logs = [log(p) for p in START]
    bank = Counts()
    moves = [0,0,0]
    switched = [0,0,0]
    steps = 0
    per_task = []
    magnitudes = []
    for rows in tasks:
        if not rows:
            continue
        steps += len(rows)
        w = normalize(logs,MASKS[0])
        cache = {}
        risk = [[] for _ in range(7)]
        displacement = [[],[],[]]
        for key,y in rows:
            if key not in cache:
                base = [forecast(bank,prior,key)[0] for prior in refs]
                cache[key] = (*base,*cal(base[0],weighted(w,base),bank.total[key]))
            ps = cache[key]
            for score,p in zip(risk,ps,strict=True):
                score.append(losses(p,y))
            for i,p in enumerate(ps[4:]):
                moves[i] += p!=ps[0]
                switched[i] += (p>=.5)!=(ps[0]>=.5)
                displacement[i].append(abs(p-ps[0]))
        magnitudes.append([fsum(v)/len(rows) for v in displacement])
        scores = list(map(metrics,risk))
        for i in range(4):
            logs[i] -= scores[i][0]
        per_task.append([scores[0],*scores[4:]])
        bank.add(rows)
    if not per_task:
        return None
    check(steps==bank.total[()] and switched[0]==0,"coverage or changed class")
    avg = metrics(magnitudes)
    original,*systems = [
        metrics([r[i] for r in per_task]) for i in range(4)]
    out = {}
    for i,label in enumerate(METHODS):
        gain = [fsum(r[0][j]-r[i+1][j] for r in per_task)/len(per_task) for j in range(3)]
        check(all(abs(a-b-c)<1e-12 for a,b,c in zip(original,systems[i],gain,strict=True)),"gain")
        out[label]=[gain,moves[i],switched[i],avg[i]]
    return [original,out]


def passed(report,k):
    if report is None:
        return False
    gain,moved,flips,_ = report[1][k]
    return gain[0]>0 and gain[1]>0 and gain[2]>=0 and moved>0 and (k!="preserve" or flips==0)


def orders(rows):
    yield list(rows.values())
    for i in range(24):
        ids = sorted(rows,key=lambda k:sha256(("cell-reorder/"+str(i)+"/"+k).encode()).digest())
        yield [rows[name] for name in ids]


def main(corpus,intervention,out):
    files = items()
    cells,_ = train(corpus)
    original = {i:set(stream(corpus,TARGET,i)[0]) for i in TEACHER_IDS}
    panel = {}
    covers = {}
    out.mkdir(mode=0o700)
    for f in files:
        t,k = identify(f)
        check(k not in panel,"unique")
        data,dims = parse_panel(intervention,f)
        covers[k] = set(data)
        refs = donors(cells,t)
        results = [evaluate(blocks,refs) for blocks in orders(data)]
        check(len(results)==25,"orders")
        panel[k] = dict(coverage=dims,overlap=len(original[t]&covers[k]),blob=f["git_blob"],
                        path=results,counts={n:sum(passed(z,n) for z in results[1:]) for n in METHODS})
        print("completed",len(panel),flush=True)
    check(len(panel)==14,"panels")
    matrix = {p:{r:len(v&covers[r]) for r in panel} for p,v in covers.items()}
    summary = {n:[sum(passed(v["path"][j],n) for v in panel.values()) for j in range(25)]
               for n in METHODS}
    for t in TEACHER_IDS:
        selected = {k:v for k,v in panel.items() if k.startswith(NAMES[t]+"/")}
        check(len(selected)==7,"group")
        with (out/("intervention_"+NAMES[t]+".json")).open("x") as handle:
            print(wire(selected),file=handle)
    scripts = ("workflow_sources.json","WORKFLOW_PLAN.md","workflow_forecast.py","workflow_collect.py",
               "transfer_input.py","transfer_forecast.py","transfer_collect.py","transfer_score.py",
               "transfer_sources.json","intervention_check.py")
    report = dict(summary=summary,overlap=matrix,controls={NAMES[i]:len(ids) for i,ids in original.items()},
                  plan=PLAN,scripts={n:digest(HERE/n) for n in scripts},
                  files={p.name:digest(p) for p in out.glob("intervention_*.json")},
                  passes=summary["preserve"][0]==14,stable=min(summary["preserve"])==14,
                  external_users=0,training_payments=0)
    with (out/"intervention_summary.json").open("x") as handle:
        print(wire(report),file=handle)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
