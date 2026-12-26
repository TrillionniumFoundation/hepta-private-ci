"""Re-evaluate frozen students and split each unnormalized contribution by trigger role."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from bridge import panel
from grow_trial import dump
from roles_eval import FIELDS
from roles_fit import run,predict,MODES
from roles_input import features,matrix
from teachers import HERE,require
from tele_data import TOPICS,partition
from workflow_check import check,workflow
from workflow_eval import grouped,SCOPE
from workflow_fit import AMOUNTS,PILOTS,TARGETS

PIN="9175673c8fc8975c5b4d51760d2bfcf26af39bd7683f053749121999d3148191"


def entries(y,d,mask,groups,base,self_choice):
    pos=y>0
    call=d>0
    hit=y==d
    def n(v):
        return int((mask&v).sum())
    def diffs(old):
        good=y==old
        return [n(hit&~good),n(~hit&good),n(pos&good&call&~hit),n(pos&hit&(old>0)&~good)]
    return dict(n=int(mask.sum()),targets=n(pos),hits=n(hit),right_tool=n(hit&pos),
                false_tool=n(~pos&call),miss=n(pos&~call),wrong_name=n(pos&call&~hit),
                full=grouped(groups["full"],mask&hit),binary=grouped(groups["full"],mask&(pos==call)),
                tools=grouped(groups["tools"],mask&hit),reply=grouped(groups["reply"],mask&hit),
                vs_flat=diffs(base),vs_learned=diffs(self_choice))


def split(x,y,groups,model,prev):
    heads,route=model
    pred={k:predict(x,k,heads[k]) for k in MODES}
    pred["reply"]=np.zeros_like(y)
    role=x[:,0]
    choice=np.where(role,pred[route[1]],pred[route[0]])
    selectors={**{k:(k,k) for k in pred}, "learned":tuple(route),"typed":("U","T")}
    by_role=[{name:entries(y,d,role==j,groups,pred["flat"],choice) for name,d in pred.items()}
             for j in (0,1)]
    for tag,(a,b) in selectors.items():
        combined={k:by_role[0][a][k]+by_role[1][b][k] for k in FIELDS}
        require(dump(combined)==dump(prev[tag]),"reference")
    return by_role


def evaluate(topic,who,ordinary,test,reg,extra,models,parent):
    values={}
    for group,corpus,bank in (("ordinary",ordinary,reg),("workflow",test,extra)):
        study=partition(corpus,topic)
        rows=study.collect(who,2)
        p=panel(study,who,2)
        x=matrix(rows,bank)
        y=np.array([r.y for r in rows])
        require(tuple(r.sample for r in rows)==p.sample and (x[:,:65]==p.raw).all(),"inputs")
        for size in AMOUNTS:
            key=group+"_"+size
            values[key]={t:split(x,y,p.group,models[topic,t,size],parent[key]["by_pilot"][t]) for t in PILOTS}
    return values


def main(tele,wf,out):
    score=(HERE/"roles_score.json").read_bytes()
    require(sha256(score).hexdigest()==PIN,"parent")
    manifest=json.loads(score)
    models,ordinary,reg,sealed=run(tele)
    require(sha256(sealed).hexdigest()==manifest["lock"],"training")
    test=workflow(wf)
    require(sha256(dump(check(ordinary,test))).hexdigest()==SCOPE,"scope")
    extra=features(wf,"workflow")
    data={}
    for t in TOPICS:
        for teacher in TARGETS:
            stem=t+"_"+teacher+".json"
            src="roles_"+stem
            raw=(HERE/src).read_bytes()
            require(sha256(raw).hexdigest()==manifest["files"][src],"input fold")
            data["parts_"+stem]=dump(evaluate(t,teacher,ordinary,test,reg,extra,models,json.loads(raw)))
    data["parts_index.json"]=dump(dict(parent=PIN,lock=manifest["lock"],
            script=sha256((HERE/"roles_parts.py").read_bytes()).hexdigest(),
            files={k:sha256(v).hexdigest() for k,v in data.items()}))
    out.mkdir(exist_ok=True,parents=True)
    for name,raw in data.items():
        with (out/name).open("xb") as f:
            f.write(raw)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
