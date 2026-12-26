"""Independently reconstruct all nine new actions by calendar matching and explicit omissions."""
from collections import defaultdict
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys

from scale_audit import HERE,source,check

BASE = "threshold refresh calendar F S global freeze constant never previous majority plain H".split()
NEW = "D raw pooled weekly four median latest past self".split()
ALL = BASE+NEW


def encode(obj):
    return (json.dumps(obj,separators=(",",":"))+"\n").encode()


def sha(buf):
    return sha256(buf).hexdigest()


def review(path,root,city,report,baseline):
    p = 20 if city=="washington" else 100
    parts,sizes = source(path,city)
    requests = sorted(t for segment in parts[-1] for t in segment)
    n = len(requests)
    check(n==report["requests"] and sizes[-1]==report["hours"])
    trace = (root/"continuous").read_bytes()
    alt = (root/"altered").read_bytes()
    check(sha(trace)==report["trace"] and sha(alt)==report["altered"] and trace==(root/"resumed").read_bytes())
    check(sha((root/"visible").read_bytes())==report["visible"]==baseline["visible"])
    check(sha((root/"start").read_bytes())==report["initial"]==baseline["initial"])
    history = {}
    samples = defaultdict(list)
    errors = defaultdict(list)
    total = {k:dict(loss=0,hits=0,reads=0,max_loss=0,big=0,big_cost=0) for k in ALL}
    compare = {name:{kind:dict(n=0,wins=0,ties=0,saved=0,extra=0,tail=0)
                     for kind in ("read","keep")} for name in ["S","refresh","raw"]}
    projected = sha256()
    altered = sha256()
    oracle = touched = omitted = 0
    for j,((stamp,x,y),line,noise) in enumerate(zip(requests,trace.splitlines(),alt.splitlines(),strict=True)):
        t = datetime.fromisoformat(stamp)
        h = t.hour
        typ = h+24*int(t.isoweekday()>5)
        w = h+24*(t.isoweekday()-1)
        prev = t-timedelta(days=7)
        if prev in history:
            old,then_y = history[prev]
            check(x==then_y)
            errors[typ].append(abs(x-old))
        check(t not in history)
        history[t] = x,y
        z = samples["type",typ][-16:]
        length = len(z)
        def refresh(row):
            return sum(abs(x-v) for v in row)>=p*len(row)
        # A positive keep margin must remain after dropping each sample in turn.
        danger = length<2 or any([refresh(z[:k]+z[k+1:]) for k in range(length)])
        omitted += length if length>=2 else 0
        med = sorted(z)[(length-1)//2] if z else None
        options = [danger,refresh(z),refresh(samples["hour",h][-16:]),
                   refresh(samples["weekday",w][-16:]),refresh(z[-4:]),
                   med is None or abs(x-med)>=p,refresh(z[-1:]),
                   sum(e-p for e in errors[typ][-16:])>=0,refresh((z+[x])[-16:])]
        check(not options[1] or options[0])
        for key in [("type",typ),("hour",h),("weekday",w)]:
            samples[key].append(x)
        t0,x0,out = json.loads(line)
        check((t0,x0)==(stamp,x) and len(out)==len(ALL))
        actions = [v is not None for v in out]
        check(actions[len(BASE):]==options)
        changed = (y+int(j>=n//2))%1000001
        check(encode([stamp,x,[y if a else None for a in actions]])==line+b"\n")
        check(encode([stamp,x,[changed if a else None for a in actions]])==noise+b"\n")
        projected.update(encode([stamp,x,out[:len(BASE)]]))
        altered.update(encode([stamp,x,json.loads(noise)[2][:len(BASE)]]))
        by_name = dict(zip(ALL,actions,strict=True))
        error = abs(x-y)
        costs = {}
        for k,act in by_name.items():
            row = total[k]
            value = p if act else error
            row["reads"] += act
            row["hits"] += act==(error>p)
            row["loss"] += value
            row["max_loss"] = max(row["max_loss"],value)
            if value>5*p:
                row["big"] += 1
                row["big_cost"] += value
            costs[k] = value
        oracle += min(costs["D"],costs["S"])
        touched += options[1]!=options[-1]
        for name,sub in compare.items():
            if by_name["D"]!=by_name[name]:
                row = sub["read" if danger else "keep"]
                gain = costs[name]-costs["D"]
                row["n"] += 1
                row["wins"] += gain>0
                row["ties"] += gain==0
                row["saved"] += max(gain,0)
                row["extra"] += max(-gain,0)
                row["tail"] += error>5*p
        if j+1 in (n//2,n):
            point = report["checkpoints"][int(j+1==n)]
            buf = (root/f"resumed.{j+1}").read_bytes()
            check(sha(buf)==point["state"] and point["index"]==j+1 and point["size"]==len(buf))
            state = json.loads(buf)
            local = state["local"]
            check(local["errors"]==[errors[u][-16:] for u in range(48)])
            for label,dim in (("type",48),("hour",24),("weekday",168)):
                check(local[label]==[samples[label,u][-16:] for u in range(dim)])
            check(state["index"]==point["settled"]+point["expired"]+len(state["queue"])==j+1)
    check(projected.hexdigest()==baseline["trace"] and altered.hexdigest()==baseline["altered"])
    check(report["reads"]=={k:t["reads"] for k,t in total.items()})
    previous = json.loads((HERE/"delayed_audit.json").read_bytes())[city]["metrics"]
    for k in BASE:
        for key in ["reads","loss","hits"]:
            check(total[k][key]==previous[k][key])
    d = total["D"]
    for name,sub in compare.items():
        check(sum(v["saved"]-v["extra"] for v in sub.values())==total[name]["loss"]-d["loss"])
        check(sub["read"]["n"]-sub["keep"]["n"]==d["reads"]-total[name]["reads"])
    controls = [k for k in ALL if k not in ["D","self"]]
    floor = min(total[k]["loss"] for k in controls)
    best = [k for k in controls if total[k]["loss"]==floor]
    verdict = dict(loss=d["loss"]<floor,hits=d["hits"]>=max(total[k]["hits"] for k in best),
                   reads=d["reads"]<=min(total[k]["reads"] for k in best))
    return dict(n=n,metrics=total,changes=compare,oracle_D_S=oracle,best=best,gap=d["loss"]-floor,
                self_differences=touched,tests=verdict,passed=all(verdict.values()),
                omitted_cases=omitted,calls=len(NEW)*n)


def run(dc,seoul,folder):
    report = json.loads((HERE/"direct_receipts.json").read_bytes())
    previous = (HERE/"delayed_receipts.json").read_bytes()
    check(sha(previous)==report["base"])
    for k in ["delayed","retention","fit"]:
        check(report[k]==json.loads(previous)[k])
    result = {c:review(p,folder/c,c,report[c],json.loads(previous)[c])
              for c,p in [("washington",dc),("seoul",seoul)]}
    result["passed"] = all(q["passed"] for q in result.values())
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
