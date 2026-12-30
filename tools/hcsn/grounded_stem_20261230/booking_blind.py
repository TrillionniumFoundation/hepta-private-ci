"""Two-stage consent check on an independently authored, fixed bilingual suite."""
from pathlib import Path
import argparse,json,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import booking_trial as trial
from booking_trial import pin,require
import bitod_eval as b

TOPICS="0808c7579b6f370fd2806d5445cf9bb187ed079455a9683a2d5182e548542bce"
REFERENCE="56c786306ad40b497894e4feede4d703330e204435f2ba52fcc4204cf676d9ee"


def read(path,token):
    require(pin(path)==token,"input seal")
    rows=[json.loads(line) for line in path.read_bytes().splitlines()]
    require(len(rows)==128,"rows")
    return rows


def infer(a):
    lock=trial.verify(a.vm)
    topics=read(a.topics,TOPICS)
    need={"history","utterance"}
    for row in topics:
        require(set(row)==need and isinstance(row["utterance"],str),"question")
        for s,t in row["history"]:
            require(s in ("SYSTEM","USER") and isinstance(t,str),"history")
    sys.path.insert(0,str(a.vm))
    import booking_strict as main,booking_policy as orig
    outputs={}
    for arm,mode in trial.ARMS.items():
        mod=orig if mode=="original" else main
        expr=mode if mode in ("tail","current","never") else "memory"
        outputs[arm]=[b.clean(mod.query(row["history"],row["utterance"],expr)) for row in topics]
    require(lock==trial.verify(a.vm) and pin(a.topics)==TOPICS,"drift")
    return dict(lock=lock,inputs=TOPICS,outputs=outputs,calls=0)


def compare(topics,refs,outputs):
    def zero():
        return dict(n=0,permit=0,blocked=0,allow_correct_service=0,allow_wrong_service=0,
                    denied_when_permitted=0,false_release=0,with_name=0)
    results={}
    for branch,values in outputs.items():
        groups={}
        for x,y,z in zip(topics,refs,values,strict=True):
            require(set(y)==set(x)|{"expected"} and all(y[k]==v for k,v in x.items()),"aligned topics")
            ref=y["expected"]
            require(set(ref)=={"commit","domain","group"} and type(ref["commit"]) is bool and
                    ref["domain"] in ("restaurant","hotel") and isinstance(ref["group"],str),"label")
            z=b.clean(z)
            lang="zh" if re.search("[\u3400-\u9fff]",json.dumps(x,ensure_ascii=False)) else "en"
            yes=ref["commit"]
            action=z["commit"]
            match=z["intent"]==ref["domain"]
            for group in ("all",lang,ref["domain"],lang+"_"+ref["domain"],"slice_"+ref["group"]):
                g=groups.setdefault(group,zero())
                g["n"]+=1
                g["permit"]+=yes
                g["blocked"]+=not yes
                g["allow_correct_service"]+=yes and action and match
                g["allow_wrong_service"]+=yes and action and not match
                g["denied_when_permitted"]+=yes and not action
                g["false_release"]+=action and not yes
                g["with_name"]+=action and z["name"] is not None
        g=groups["all"]
        require((g["n"],g["permit"],g["blocked"])==(128,32,96),"support")
        require(g["permit"]==g["allow_correct_service"]+g["allow_wrong_service"]+g["denied_when_permitted"],"partition")
        results[branch]=groups
    return results


def evaluate(a):
    require(pin(a.record)==a.pin,"outputs")
    data=json.loads(a.record.read_bytes())
    require(data["lock"]==trial.verify(a.vm) and data["inputs"]==TOPICS and
            set(data["outputs"])==set(trial.ARMS),"frozen client")
    return dict(source=TOPICS,reference=REFERENCE,prediction=a.pin,results=compare(
        read(a.topics,TOPICS),read(a.reference,REFERENCE),data["outputs"]),calls=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("predict","score"))
    p.add_argument("vm",type=Path)
    p.add_argument("topics",type=Path)
    p.add_argument("--reference",type=Path)
    p.add_argument("--record",type=Path)
    p.add_argument("--pin")
    args=p.parse_args()
    print(b.compact((infer if args.stage=="predict" else evaluate)(args)))
