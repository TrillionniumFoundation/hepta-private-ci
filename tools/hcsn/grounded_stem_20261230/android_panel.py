"""Deterministic, sealed AndroidControl offline evaluation. No action executor."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unicodedata

from . import android_control_records as data

HERE=Path(__file__).resolve().parent
ARMS=("compact","direct","words","first")
MODELS="tools.hcsn.grounded_stem_20261230.android_policy"
WORKER="""
import sys, json
sys.path[:0]=json.loads(sys.stdin.readline())
from tools.hcsn.grounded_stem_20261230.android_policy import MODES, predict
print("ready",flush=True)
for line in sys.stdin:
    request=json.loads(line)
    outputs=[predict(request,m) for m in MODES]
    print(json.dumps(outputs,allow_nan=False),flush=True)
"""


def digest(b):
    return hashlib.sha256(b).hexdigest()


def norm(x):
    return " ".join(unicodedata.normalize("NFKC",x).casefold().split())


def matches(p,r,w,h,bound):
    if not p or p.get("action_type")!=r["action_type"]:
        return False
    typ=r["action_type"]
    if typ in ("click","long_press"):
        return math.hypot(p["x"]-r["x"],p["y"]-r["y"])<=bound*min(w,h)
    if typ=="open_app":
        return norm(p["app_name"])==norm(r["app_name"])
    if typ=="scroll":
        return p["direction"]==r["direction"]
    if typ=="input_text":
        return p["text"]==r["text"]
    if typ in ("navigate_back","navigate_home","wait"):
        return True
    return False


def verify_freeze():
    path=HERE/"ANDROID_FROZEN.sha256"
    for row in path.read_text().splitlines():
        expected,name=row.split()
        if digest((HERE/name).read_bytes())!=expected:
            raise ValueError("changed source: "+name)
    return digest(path.read_bytes())


def predict(files,folder,vm):
    observations=[]
    with tempfile.TemporaryDirectory(prefix="android-panel-") as cwd:
        proc=subprocess.Popen([sys.executable,"-B","-I","-u","-c",WORKER],cwd=cwd,
            encoding="utf8",text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        try:
            print(json.dumps([str(HERE.parents[2]),str(HERE),str(vm.resolve())]),file=proc.stdin,flush=True)
            if proc.stdout.readline().strip()!="ready":
                raise RuntimeError("worker")
            for source in files:
                rows=[]
                for d in data.observations(source,allow_prefix=True):
                    print(json.dumps(d,allow_nan=False),file=proc.stdin,flush=True)
                    response=json.loads(proc.stdout.readline())
                    if len(response)!=len(ARMS):
                        raise ValueError("wrong arms")
                    rows.append(response)
                raw=json.dumps(rows,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
                path=folder/(source.name+".pred.json")
                with path.open("xb") as f:
                    f.write(raw)
                path.chmod(0o400)
                observations.append((source,path,digest(raw)))
        finally:
            proc.stdin.close()
            proc.stdout.close()
            if proc.wait()!=0:
                raise RuntimeError("worker failed")
    return observations


def score(sealed):
    totals=Counter()
    arm={m:Counter() for m in ARMS}
    typ=defaultdict(lambda:{m:Counter() for m in ARMS})
    pairstep={m:Counter() for m in ARMS[1:]}
    pairtask={m:Counter() for m in ARMS[1:]}
    details=[]
    signatures={m:hashlib.sha256() for m in ARMS}
    per_shard=[]
    for source,path,seal in sealed:
        obs=data.observations(source,allow_prefix=True)
        labels=data.references(source,path,seal,allow_prefix=True)
        lens=list(data.task_lengths(source,allow_prefix=True))
        stream=iter(zip(obs,labels,json.loads(path.read_bytes()),strict=True))
        per=Counter()
        for length in lens:
            if not length:
                raise ValueError("no actions in task")
            totals["tasks"]+=1
            passed={m:True for m in ARMS}
            for _ in range(length):
                d,r,outs=next(stream)
                totals["steps"]+=1
                kind=r["action_type"]
                per["steps"]+=1
                ok={}
                for m,p in zip(ARMS,outs,strict=True):
                    signatures[m].update(json.dumps(p,sort_keys=True).encode()+b"\n")
                    w,h=d["width"],d["height"]
                    ok[m]=matches(p,r,w,h,.05)
                    passed[m]&=ok[m]
                    for dest in (arm[m],typ[kind][m]):
                        dest["steps"]+=1
                        dest["verb"]+=int(p is not None and p["action_type"]==kind)
                        dest["abstain"]+=int(p is None)
                        dest["joint"]+=int(ok[m])
                        dest["joint10"]+=int(matches(p,r,w,h,.1))
                        dest["wrong_proposal"]+=int(bool(p) and not ok[m])
                    if kind in ("click","long_press"):
                        arm[m]["point_n"]+=1
                        arm[m]["point_ok"]+=int(ok[m])
                per["joint"]+=int(ok["compact"])
                totals["compact_direct_difference"]+=int(outs[0]!=outs[1])
                for m in ARMS[1:]:
                    pairstep[m]["compact_only"]+=int(ok["compact"] and not ok[m])
                    pairstep[m]["other_only"]+=int(not ok["compact"] and ok[m])
            per["tasks"]+=1
            per["perfect"]+=int(passed["compact"])
            for m in ARMS:
                arm[m]["perfect"]+=int(passed[m])
                if m!="compact":
                    pairtask[m]["compact_only"]+=int(passed["compact"] and not passed[m])
                    pairtask[m]["other_only"]+=int(not passed["compact"] and passed[m])
        if next(stream,None) is not None:
            raise ValueError("tail")
        per_shard.append(dict(shard=source.name,counts=per,bytes=source.stat().st_size,
                              sha256=digest(source.read_bytes()),predictions=seal))
    for v in arm.values():
        if v["joint"]+v["wrong_proposal"]+v["abstain"]!=totals["steps"]:
            raise ValueError("accounting")
    return dict(total=totals,arms=arm,by_type=typ,paired_steps=pairstep,paired_tasks=pairtask,
                summaries=per_shard,output_sha={k:h.hexdigest() for k,h in signatures.items()})


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("group",choices=("dev","test"))
    parser.add_argument("data",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("vm",type=Path)
    args=parser.parse_args()
    freeze=verify_freeze()
    names=["dev0.part"] if args.group=="dev" else ["test%d.part"%i for i in range(1,6)]
    files=[args.data/name for name in names]
    if any(p.stat().st_size!=(32 if args.group=="dev" else 64)*(1<<20) for p in files):
        raise ValueError("range length")
    args.out.mkdir(mode=0o700,exist_ok=False)
    sealed=predict(files,args.out,args.vm)
    receipts={s.name:d for s,_,d in sealed}
    (args.out/"sealed.json").write_text(json.dumps(receipts,indent=2))
    if verify_freeze()!=freeze:
        raise ValueError("freeze changed")
    report=score(sealed)
    report.update(group=args.group,freeze=freeze,device_actions=0)
    print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))
