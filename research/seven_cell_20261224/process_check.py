"""Independent arithmetic, file and transport checks. No dispatch or owner calls."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

from kernels import INPUTS
from qualification import manifest, require, verify_calls

Q = 1<<24
HERE = Path(__file__).resolve().parent


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def load(file):
    return json.loads(file.read_bytes())


def arithmetic(x):
    q = x["freeze"]
    require(q["sha"]=="0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089" and
            q["pins"]=={k:v[-1] for k,v in INPUTS.items()},"source and kernels")
    for k,name in (("protocol","PROCESS_PROTOCOL.md"),("port","bridge.py"),("kernels","kernels.py"),
                   ("harness","credit_reopen.py")):
        require(q[k]==digest(HERE/name),"driver identity")
    require(q["biases"]==[0,Q] and q["targets"]==[Q//4,0],"predeclared values")
    a,b = (x[k]["phases"] for k in ("complete","missing"))
    for case,rows,steps,usage,revision in [
            ("complete",a,["a","b","read","repeat","late-b","late-a","verify","verify"],
             [8,15,19,19,20,21,21,21],[1,2,4,4,4,4,4,4]),
            ("missing",b,["a","b","cut","uncertain","uncertain"],[8,15,16,16,16],[1,2,2,2,2])]:
        require([r["phase"] for r in rows]==steps and [r["revision"] for r in rows]==revision,
                "phase order")
        last = 0
        for r,u in zip(rows,usage,strict=True):
            require(r["calls"]==u-last and r["usage"]==([15,16,1] if u==16 else [u,u,0]),"usage")
            last = u
        require(rows[-1]==rows[-2] and x[case]["calls"]["begins"]==last
                and x[case]["calls"]["returns"]==q["budget"][case],"closure")
    require(a[2]["detail"]==a[3]["detail"] and b[-1]["detail"]["preserved_unknown"] and
            b[2]["detail"]["return_missing"], "restart")
    s = a[-1]["detail"]
    require(not s["adoption"] and s["exact_loss_native_calls"]==0 and len(s["rows"])==2,"scope")
    require(all(a[0]["detail"][k]!=a[1]["detail"][k] for k in ("origin","parent","head")),
            "separate origins")
    require(s["rows"][0]["key"]!=s["rows"][1]["key"], "distinct uses")
    delta = []
    for i,body in enumerate(s["rows"]):
        theta,y = q["biases"][i],q["targets"][i]
        source = a[i]["detail"]
        obs = a[2]["detail"]["uses"][i]
        closed = a[5-i]["detail"]
        for k in ("parent","origin","head"):
            require(source[k]==obs[k]==body[k],"read ancestry")
        require(all(closed[k]==body[k] for k in ("origin","parent","key")),"credit ancestry")
        require(obs["observed"]<=a[2]["read_deadline"]<closed["outcome_time"] and
                a[2]["start"]<=obs["observed"], "window")
        issued = theta//4
        credit = (issued-y)//2
        proposal = theta-credit
        require(source["bias"]==theta and closed["target"]==y and closed["credit"]==credit
                and obs["value"]==issued and body["proposed_bias"]==proposal, "parameters")
        require(body["before"]==(issued-y)**2 and body["after"]==(proposal//4-y)**2,"loss")
        delta.append(body["after"]-body["before"])
    return delta


def offline(x):
    changes = [("complete",0,["detail","parent"],"other"),("complete",3,["calls"],1),
               ("complete",4,["detail","credit"],0),("complete",4,["detail","outcome_time"],0),
               ("complete",6,["detail","rows",0,"after"],0),("complete",7,["detail","adoption"],True),
               ("missing",2,["usage"],[16,16,0]),("missing",4,["calls"],1)]
    for case,i,keys,v in changes:
        trial = deepcopy(x)
        t = trial[case]["phases"][i]
        for k in keys[:-1]:
            t = t[k]
        t[keys[-1]] = v
        try:
            arithmetic(trial)
        except ValueError:
            continue
        raise AssertionError("modified record accepted")
    return dict(deltas_q48=arithmetic(x),rejected=len(changes),owner_processes=13)


def custody(root,x):
    require(load(root/"freeze.json")==x["freeze"] and load(root/"result.json")==x,"published bytes")
    report = {}
    for name in ("complete","missing"):
        s = x[name]
        directory = root/name
        witness = root/(name+"-observer")
        held = witness/"inventory.json"
        known = load(held)
        require(digest(held)==s["history"] and load(witness/"completed.json")==s and
                manifest(directory)==known and len(known)==s["files"],"file history")
        for i,p in enumerate(s["phases"]):
            require(load(witness/str(i)/"answer.json")==p,"phase observation")
        calls = []
        for i in range(1,s["calls"]["begins"]+1):
            pre = directory/"calls"/f"{i:02}.begin"
            post = pre.with_suffix(".return")
            begin = load(pre)
            require(begin["index"]==i and begin["library"]==INPUTS[begin["kernel"]][-1],"begin")
            if name=="missing" and i==16:
                require(begin["kernel"]=="memory" and not post.exists(),"cut")
                continue
            returned = load(post)
            require(all(returned[k]==v for k,v in begin.items()),"return")
            calls.append(returned)
        if name=="complete":
            require(verify_calls(calls)==s["calls"]["returns"],"ABI or credit")
        require(dict(Counter(r["kernel"] for r in calls))==s["calls"]["returns"] and
                sum(r["duration_ns"] for r in calls)==s["calls"]["native_ns"],"charges")
        require(manifest(directory)==known,"retained bytes changed")
        report[name] = dict(files=len(known),bytes=sum((directory/p).stat().st_size for p in known),
                            confirmed=len(calls),unconfirmed=s["calls"]["begins"]-len(calls))
    return report


if __name__=="__main__":
    result = load(HERE/"process_recovery.json")
    check = offline(result)
    if len(sys.argv)==2:
        check["custody"] = custody(Path(sys.argv[1]),result)
    print(json.dumps(check,indent=2,sort_keys=True))
