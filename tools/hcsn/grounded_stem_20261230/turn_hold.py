"""Isolated thirteen-arm transfer test, all user turns and paired synthetic inputs."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import argparse,sys,json,shutil
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_trial as trial
from turn_trial import require,digest
TOPICS="a381230d96c88e8541909e98786a605abf8307bda2b7fedf9acfde66e4496c6b"
ANSWERS="4716fc4968c535ba00aa6eaa119e212cd135c4b2f841bd043ee96f5b2d067057"
FILES=trial.FILES+("turn_patch.py","turn_transaction.py","turn_resolve.py",
                    "turn_resolve_physical.json","turn_final.py")
ARMS={k:("current" if k in ("null","current") else "last" if k=="last" else "history")
      for k in "theta single recent current last never null old previous before base full plain".split()}


def verify(vm=None):
    trial.protocol(vm)
    for f in ("turn_dev.sha256","turn_patch.sha256","turn_resolution.sha256","turn_hold.sha256"):
        for line in (HERE/f).read_text().splitlines():
            pin,name=line.split()
            require(digest(HERE/name)==pin,name)
    return digest(HERE/"turn_hold.sha256")


def install(folder,vm):
    pin=verify(vm)
    folder.mkdir(mode=0o700)
    for name in FILES:
        shutil.copyfile(HERE/name,folder/name)
    (folder/"turn_vm").symlink_to(vm.resolve(),target_is_directory=True)
    clients={}
    for arm in ARMS:
        f=folder/(arm+".py")
        f.write_text("from turn_final import apply\ndef predict(history,text):\n    return apply("+repr(arm)+",history,text)\n")
        clients[arm]=digest(f)
    return dict(lock=pin,clients=clients,checks=trial.run([folder/"turn_final.py"]))


def predict(work,cache,vm,split):
    require(split in ("dev","test"),"split")
    work.mkdir(mode=0o700)
    folder=work/"model"
    info=install(folder,vm)
    def one(arm):
        report=trial.invoke_sgd("predict",split,cache,["--model",folder/(arm+".py"),"--mode",
            ARMS[arm],"--out",work/(arm+".jsonl")])
        require(report["model"]==info["clients"][arm],"client")
        report.pop("elapsed_seconds")
        return report
    with ThreadPoolExecutor(5) as pool:
        reports=dict(zip(ARMS,pool.map(one,ARMS),strict=True))
    require(info["lock"]==verify(vm),"protocol drift")
    for name in FILES:
        require(digest(HERE/name)==digest(folder/name),"file drift")
    return dict(**info,split=split,reports=reports,device_actions=0,production=False)


def synthetic(work,vm,topics):
    require(digest(topics)==TOPICS and topics.stat().st_size==14864,"topic pin")
    work.mkdir(mode=0o700)
    folder=work/"model"
    info=install(folder,vm)
    p=trial.run([folder/"turn_final.py",topics])
    require(info["lock"]==verify(vm) and p.keys()==ARMS.keys(),"synthetic protocol")
    for name in FILES:
        require(digest(HERE/name)==digest(folder/name),"file drift")
    return p


def score(work,cache,record,pin):
    require(digest(record)==pin,"prediction pin")
    state=json.loads(record.read_bytes())
    require(state["lock"]==verify(),"code changed")
    split=state["split"]
    def one(arm):
        r=state["reports"][arm]
        d=trial.invoke_sgd("score",split,cache,["--pred",work/(arm+".jsonl"),
            "--sha256",r["predictions_sha256"]])
        require(d["model"]==r["model"]==state["clients"][arm] and d["config"]["mode"]==ARMS[arm]
                and d["counts"]["user_turns"]==r["user_turns"],"arm mismatch")
        return d["counts"]
    with ThreadPoolExecutor(5) as pool:
        counts=dict(zip(ARMS,pool.map(one,ARMS),strict=True))
    return dict(split=split,seal=pin,counts=counts,gates=trial.decide(counts))


def summarize(ref,record,pin):
    require(digest(ref)==ANSWERS and ref.stat().st_size==22726,"label pin")
    require(digest(record)==pin,"predictions")
    rows=list(map(json.loads,ref.read_bytes().splitlines()))
    q=json.loads(record.read_bytes())
    truth=[r["expected"] for r in rows]
    groups={}
    for i,r in enumerate(rows):
        key=json.dumps([r["history"][-1],r["utterance"]],sort_keys=True)
        groups.setdefault(key,[]).append(i)
    groups=[v for v in groups.values() if len(v)>1]
    require(len(rows)==72 and q.keys()==ARMS.keys() and sorted(map(len,groups))==[2]*4+[3]*6,"groups")
    for g in groups:
        require(len({json.dumps(truth[i],sort_keys=True) for i in g})==len(g),"pair")
    require(sum(x["commit"] for x in truth)==sum(x["correct"] for x in truth)==12,"support")
    def arm(values):
        pairs=list(zip(truth,values,strict=True))
        exact=[x==y for x,y in pairs]
        return dict(exact=sum(exact),pairs=sum(all(exact[i] for i in g) for g in groups),
            fields={k:sum(x[k]==y[k] for x,y in pairs) for k in truth[0]},
            confirmed=sum(x["commit"] and x==y for x,y in pairs),
            missed=sum(x["commit"] and not y["commit"] for x,y in pairs),
            misbound=sum(x["commit"] and y["commit"] and x["time"]!=y["time"] for x,y in pairs),
            spurious=sum(not x["commit"] and y["commit"] for x,y in pairs),
            corrected=sum(x["correct"] and x==y for x,y in pairs),
            errors=[i for i,e in enumerate(exact) if not e])
    return dict(seal=pin,counts={k:arm(q[k]) for k in q},groups=groups)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=("predict","synthetic","score","summarize"))
    parser.add_argument("work",type=Path)
    parser.add_argument("data",type=Path)
    parser.add_argument("--vm",type=Path)
    parser.add_argument("--split",choices=("dev","test"))
    parser.add_argument("--record",type=Path)
    parser.add_argument("--pin")
    a=parser.parse_args()
    if a.phase=="predict":
        r=predict(a.work,a.data,a.vm,a.split)
    elif a.phase=="synthetic":
        r=synthetic(a.work,a.vm,a.data)
    elif a.phase=="score":
        r=score(a.work,a.data,a.record,a.pin)
    else:
        r=summarize(a.data,a.record,a.pin)
    print(json.dumps(r,sort_keys=True))
