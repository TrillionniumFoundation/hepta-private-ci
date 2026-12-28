"""Post hoc score diagnostics. Rebuild every synthetic state before inspecting held labels."""
from collections import defaultdict
from math import fsum
from pathlib import Path
import json
import sys

from block_trial import EPOCHS,table_task
from context_edit import Edit,reference
from context_reference import Context,reference as bp_reference,scores
from hashlib import sha256
from massive_panel import body,digest,require

HERE=Path(__file__).resolve().parent


def project(x):
    values=sorted(x,reverse=True)
    require(bool(x) and all(abs(v)<=4096 for v in x),"scores")
    shift=max((fsum(values[:i])-1)/i for i in range(1,len(x)+1))
    out=[max(0.,a-shift) for a in x]
    require(abs(fsum(out)-1.)<1e-10 and max(range(len(out)),key=out.__getitem__)==
            max(range(len(x)),key=x.__getitem__),"projection")
    return out


def half(x,y):
    return fsum((a-(j==y))**2 for j,a in enumerate(x))*.5


def stats(predictions):
    parts=defaultdict(list)
    for x,y in predictions:
        p=project(x)
        correct=max(range(len(x)),key=x.__getitem__)==y
        raw=half(x,y)
        new=half(p,y)
        require(new<=raw+1.e-11,"nonexpansion")
        parts["all"].append((raw,new))
        parts["hit" if correct else "miss"].append((raw,new))
        if not correct and max(p)>=.75:
            parts["high_wrong"].append((raw,new))
        if raw>=1:
            parts["large"].append((raw,new))
    return {name:dict(n=len(z),raw_sum=fsum(x[0] for x in z),
                      projected_sum=fsum(x[1] for x in z))
            for name,z in parts.items()}


def diagnostic(doc):
    outcome={k:[] for k in ("edit8","bp32")}
    for record in doc["records"]:
        task=table_task(record["seed"],doc["name"])
        require(digest(task.lessons)==record["lessons"],"lesson identity")
        for method,epochs in EPOCHS.items():
            w=task.w
            for i in range(1,max(epochs)+1):
                if method=="edit":
                    f=Edit(task.v,task.d,w,task.lessons)
                    code,raw=reference(f)
                else:
                    f=Context(task.v,task.d,w,task.lessons)
                    code,raw=bp_reference(f)
                require(code==0,"reference update")
                w,_=f.parse(raw)
                key=method+str(i)
                if i in epochs:
                    require(sha256(raw).hexdigest()==record["values"][key]["state"],"replay")
            for a,b,y in task.tests[doc["name"]][0]:
                outcome[key].append((scores(w,task.v,task.d,a,b),y))
    result={k:stats(v) for k,v in outcome.items()}
    for key,z in result.items():
        ref=doc["summary"][doc["name"]]["results"][key]
        require(z["hit"]["n"]==ref["hits"] and
                abs(z["all"]["raw_sum"]/z["all"]["n"]-ref["loss"])<1.e-12,"loss replay")
    return result


if __name__=="__main__":
    out={k:diagnostic(json.loads((HERE/("block_"+k+".json")).read_bytes())) for k in ("cp","random")}
    sys.stdout.buffer.write(body(out)+b"\n")
