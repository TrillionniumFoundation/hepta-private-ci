"""All changed drafts in the prior four-task panels, evidence class fixed to known."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import tempfile
sys.dont_write_bytecode=True
from lineage import Contract,Lineage,Receipt,REFUSE,check

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/"field_risk"
sys.path.insert(0,str(PREVIOUS))
from panel import ARMS,GATES,TASKS,load_all


def action(a):
    return TASKS[a] if a>=0 else REFUSE


def replay(p,g,level,reference):
    old=p.actions[ARMS[0],g][0]
    new=p.actions[ARMS[0],g][level]
    gate=Lineage("original",Contract(p.name+"-"+g,"published-labels",mode="known"))
    generation=gate.register(0,"original","deduct-"+str(level)+"-eighths")
    queue=[]
    for i,(a,b,t) in enumerate(zip(old,new,p.y,strict=True)):
        if a==b:
            continue
        case=f"{p.name}-{i}"
        gate.issue(gate.clock+1,generation,case,action(a),action(b))
        queue.append((case,action(t)))
    # The complete list was committed before reading the first reference.
    # Reverse delivery here is a constructed stress test, not a real clock.
    for case,label in reversed(queue):
        gate.receive(Receipt(generation,gate.clock+1,case,"judgement-"+case,
                             "published-labels","known",(label,)))
    s=gate.status(generation)
    counts=[s["gains"],s["child_errors"],s["losses"]]
    check(counts==reference,"old action panel mismatch")
    check(not s["may_record_promotion"] and gate.qualified_head=="original","known evidence")
    check(not s["missing"] and s["prefix"]==len(queue),"delay replay")
    return dict(changed=len(queue),correct=s["gains"],wrong=s["child_errors"],
                old_correct_lost=s["losses"],both_wrong=s["both_wrong"],
                head=gate.qualified_head,may_qualify=s["may_qualify"],ledger=gate.anchor())


def run(paths):
    reference=json.loads((PREVIOUS/"RESULTS.json").read_bytes())
    check(sha256((PREVIOUS/"panel.py").read_bytes()).hexdigest()==
          reference["pins"]["field_risk/panel.py"],"panel changed")
    rows={}
    for p in load_all(*paths):
        prior=reference["panels"][p.name]
        check(prior["published_digests"]==p.matched,"old prediction mismatch")
        rows[p.name]={}
        for g in GATES:
            r=prior[ARMS[0]][g]
            check(r["screen_levels"]==[[0,0,0]]*9,"scope changed")
            rows[p.name][g]={k:replay(p,g,k,r["reserve_levels"][k]) for k in (2,8)}
    return dict(mode="known",known_labels_only=True,panels=rows,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest()
                         for k in ("known.py","lineage.py","../field_risk/RESULTS.json")})


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        tempfile.tempdir=temp
        report=run(list(map(Path,sys.argv[1:])))
    print(json.dumps(report,sort_keys=True,indent=2))
