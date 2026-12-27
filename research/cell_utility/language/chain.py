"""Synthetic, separately confirmed continuation. No customer messages are executed."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

from prefix import root
from student.coverage import basis as slots
from student.evaluate import act, native_actions
from student.features import TEXT
from student.retail import (CANCEL, MOVE, REPORT, DECLINE, EMAIL, ZIP, Task, check,
                            partitions, source_tools)
from .gate import classify, cutoff, infer
from .intent import HERE, LABELS, basis, cue, label, read, report

GOALS = (REPORT,CANCEL,MOVE)


def agree(*pred):
    chosen = np.asarray(pred[0])
    return np.where(np.all(np.array(pred)==chosen,axis=0),chosen,3)


def classify_all(csv,binary):
    dev,ev,stats = read(csv)
    cal = sorted((r for r in dev if label(r[1])==3),key=lambda r:root(["gate-cal",r[0]]))[:512]
    skip = set(cal)
    available = [r for r in dev if r not in skip]
    names = list(LABELS)+sorted({k for _,k in available if k not in LABELS})
    idx = sum((sorted([i for i,(_,c) in enumerate(available) if c==k],
                  key=lambda i:root(["gate-train",available[i][0]]))[:64] for k in names),[])
    [(_,x,z)] = [v for v in basis([s for s,_ in available],[s for s,_ in cal+ev]) if v[0]=="svd"]
    z = np.rint(z*2**24).astype(np.int64)
    x = np.c_[np.rint(x*2**24)/2**24,np.ones(len(x))]
    fine = np.array([names.index(available[i][1]) for i in idx])
    truth = np.array([label(k) for _,k in ev])
    types = np.array([k for _,k in ev])
    old = json.loads((HERE/"results.json").read_bytes())
    frozen = json.loads((HERE/"gate.json").read_bytes())
    check(frozen["split"]==stats,"split drift")
    arms = dict(cues=np.array([cue(s) for s,_ in ev]),outside=np.full(len(ev),3))
    for k,p in arms.items():
        check(report(p,truth,types)==old[k],"early control drift")
    for kind in ("merged","balanced","fine"):
        t,n = (fine,27) if kind=="fine" else (np.minimum(fine,3),4)
        scores,digest = infer(x[idx],t,n,kind=="balanced",z,binary)
        target = frozen["settings"][kind+"_64"]
        check(digest==target["model"],"parameter drift")
        cut = cutoff(classify(scores[:512],0)[1])
        p,_ = classify(scores[512:],cut)
        actual = report(p,truth,types)
        check(cut==target["q24"] and all(target["calibrated"][k]==v for k,v in actual.items()),
              "output drift")
        arms[kind] = p
    arms.update(two=agree(arms["fine"],arms["merged"]),
                three=agree(arms["fine"],arms["merged"],arms["cues"]),oracle=truth)
    return [s for s,_ in ev],truth,arms


def continuation(db,account,goal,approve,kind):
    user,order = account
    address = dict(db.orders[order].address.model_dump())
    address["address1"] = "21 Test Plaza" if address["address1"]!="21 Test Plaza" else "19 Test Plaza"
    return Task(user,order,kind,goal,approve,TEXT["feedback"][goal],"no longer needed",
                tuple(sorted(address.items())))


def admissions(pred,truth):
    return dict(handoffs=int((pred==3).sum()),missed_targets=int(((pred==3)&(truth!=3)).sum()),
                outside_handoff=int(((pred==3)&(truth==3)).sum()),
                wrong_outside=int(((pred!=3)&(truth==3)).sum()),
                wrong_selected_topic=int(((pred!=3)&(pred!=truth)).sum()),
                wrong_cancel=int(((pred==1)&(truth!=1)).sum()))


def run(csv,repo,work,binary):
    texts,truth,arms = classify_all(csv,binary)
    return execute(texts,truth,arms,repo,work,binary)


def execute(texts,truth,arms,repo,work,binary):
    """Shared downstream evaluation. Controls retain the original topics and pairing."""
    tools,db = source_tools(repo)
    accounts = partitions(db,repo/"data/tau2/results/final")["B"]
    frozen = json.loads((HERE.parent/"student/freeze.json").read_bytes())
    check(frozen["groups"]["B"]==[len(accounts),root(accounts)],"account drift")
    head = json.loads((work/"basis.json").read_bytes())
    lock = json.loads((HERE.parent/"student/freeze_B.json").read_bytes())
    check(root(head)==lock["records_root"],"retail drift")
    def choose(views,stage):
        return native_actions(binary,head["weights"]["coverage"],[slots(v) for v in views],
                              stage,root(["confirmed-topic",lock["encoding"]]))
    results = {}
    for name,p in arms.items():
        cases = []
        for i,(s,guess,actual) in enumerate(zip(texts,p,truth,strict=True)):
            # The perfect simulated topic validator only gates admission.
            if guess==3 or actual!=guess:
                continue
            position = int(root(["pair-v1",s]),16)
            selected = accounts[position%len(accounts)]
            kind = (EMAIL,ZIP)[(position//len(accounts))%2]
            for approve in (False,True):
                cases.append(continuation(db,selected,GOALS[guess],approve,kind))
        records = act(tools,db,cases,choose) if cases else []
        totals = Counter()
        for _,outcome,actions,effects,confirmations,yes,no,_ in records:
            totals[outcome] += 1
            totals["confirmed_prompts"] += confirmations
            totals["approved_effects"] += effects
            totals["declines"] += int(actions[-1]==DECLINE and outcome=="complete")
            totals["refused_write"] += int(no)
            totals["effects_on_refusal"] += int(no and effects>0)
            check(not effects or yes,"unexpected mutation")
        results[name] = dict(admissions(p,truth),entered=len(cases),completed=totals["complete"],
                             granted=totals["approved_effects"],declines=totals["declines"],
                             refusal_effects=totals["effects_on_refusal"],totals=dict(totals))
    oracle = results["oracle"]
    check(oracle["granted"]>0 and oracle["completed"]==2*int((truth!=3).sum()),"oracle")
    for m in results.values():
        m["joint_pass"] = (m["wrong_cancel"]==0 and m["refusal_effects"]==0 and
                           10*m["granted"]>=9*oracle["granted"])
    return dict(n=len(texts),targets=int((truth!=3).sum()),arms=results)


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
