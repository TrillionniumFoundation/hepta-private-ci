"""Reconcile first attempts, resource profiles and restricted prediction lower bounds."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from sample_calendar import check,slots,wire
from sample_contract import UNIT,panel,synthetic
from sample_peer import REQUIRED
from sample_review import audit
from sample_missing import advantage,assess,run as sensitivity
from sample_score import D,partition,summary
from sample_guard import project

HERE=Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def verify_early(packet,info):
    rec=packet["controller"]
    k=rec["label"]
    ix=rec["ix"]
    check(rec["program"]==info["original"]["exe"] and ix in (3,4))
    if rec["complete"]:
        check(ix==4)
        result=audit(rec,packet["actor"].encode(),packet["scorer"].encode(),synthetic(ix))
        check(len(result["rows"])==2 and len(result["invalid"])==12)
    else:
        batch=["batch",panel(ix,synthetic(ix))]
        check(rec["channel"]==sha256(wire(batch)).hexdigest() and len(rec["marks"])==1)
        check(rec["marks"][0][:2]==["batch",len(batch[1])])
        for role in ("actor","scorer"):
            start=rec["status"][role]["before"]
            check(start[0]==REQUIRED)
            lines=[[kind,frame] for _,kind,frame in map(json.loads,packet[role].splitlines())]
            check(lines[0]==["out",["ready",role,ix,*start]])
            if role=="actor":
                check(lines[1:]==[["in",batch]])
            else:
                check(lines[1:]==[["in",["start",ix]],["out",batch]])
        check(rec["failure"]==("TimeoutError" if ix==4 else "ValueError"))
    return k,rec["complete"]


def costs(rec,profile):
    v=rec["status"]["actor"]
    end=profile["end"]
    check(end["pids.events"]=="max 0")
    check(int(end["pids.peak"])<=v["after"]["pids.peak"]<=256)
    check(v["after"]["memory.swap.peak"]==0 and v["after"]["memory.peak"]<=2147483648)
    use=int(dict(l.split() for l in end["cpu.stat"].splitlines())["usage_usec"])
    check(v["before"][1]["usage_usec"]<=use<=v["after"]["usage_usec"])
    for k in ("B","C"):
        check(profile[k]["pids.events"]=="max 0")
        check(profile[k]["codex_hepta_age"]==rec["marks"][1][1])
    at=[n for _,_,n in rec["marks"]]
    parts=[at[1]-at[0],at[3]-at[2],at[5]-at[4]]
    return dict(n=rec["marks"][1][1],actor_window_us=v["after"]["usage_usec"]-v["before"][1]["usage_usec"],
                phase_ns=parts,remainder_ns=rec["elapsed_ns"]-sum(parts),time_ns=rec["elapsed_ns"],
                total_ns=rec["total_ns"],peak_tasks=v["after"]["pids.peak"],peak_bytes=v["after"]["memory.peak"],
                threads=[profile[k]["sqlx"] for k in ("B","C")])


def floor(items):
    groups=defaultdict(list)
    for record in items:
        a,b,c=record["y"]
        p=F(record["parent"],UNIT)
        groups[a,b,p].append(c)
    stats={}
    totals=Counter()
    for (a,b,p),ys in sorted(groups.items()):
        n=len(ys)
        mean=F(sum(ys),n)
        def loss(t):
            return sum((t-y)**2 for y in ys)
        lo,hi=sorted([p,F(a)])
        best=min(hi,max(lo,mean))
        row=dict(hard=min(loss(p),loss(F(a))),mix=loss(best),free=loss(mean),
                 actual=loss(F(a) if a==b else p),Jeffreys=loss(F(2*(a+b)+1,6)))
        totals.update(row)
        stats[f"{a}{b}@{p}"]=dict(n=n,ones=sum(ys),best_mix=str(best),
                                    loss={k:str(v) for k,v in row.items()})
    return dict(groups=stats,average={k:str(v/len(items)) for k,v in totals.items()})


def recorded(index,packet):
    frames=[json.loads(line)[2] for line in packet["actor"].splitlines()]
    y={key:[a,None,None] for key,a in frames[1][1]}
    check(set(y)=={t for t,s,_ in slots(index)})
    for j in (1,2):
        for key,stamp,value in frames[1+j*2][1]:
            y[key][j]=value
    result=audit(packet["controller"],packet["actor"].encode(),packet["scorer"].encode(),y)
    check(len(result["invalid"])==12)
    return result


def main():
    config=read("sample_resources.json")
    for k,n in (("Sk31TestA","sample_peer"),("Sk32TestB","sample_peer_lines"),("Sk32Measure","sample_peer_profile")):
        check(sha256((HERE/(n+".py")).read_bytes()).hexdigest()==config["packages"][k])
    for k,n in (("original","sample_relay"),("serial","sample_relay_serial")):
        check(sha256((HERE/(n+".py")).read_bytes()).hexdigest()==config["relay"][k])
    check(config["original"]["sha"]!=config["serial"]["sha"])
    check(config["original"]["cli"]==config["serial"]["cli"])
    attempts=read("sample_attempts.json")
    flags=dict(verify_early(r,config) for r in attempts.values())
    check(flags=={"Sk32RustTinyA":False,"Sk32RustTinyB":True,"Sk32RustBatchB":False,
                  "Sk32CountTwo":True,"Sk32CountSixteen":False})
    profiles=config["profiles"]
    failed=profiles["Sk32CountSixteen"]["end"]
    check(failed["pids.events"]=="max 6" and int(failed["pids.peak"])==256)
    timing={"before":costs(attempts["Sk32CountTwo"]["controller"],profiles["Sk32CountTwo"])}
    results=read("sample_rust_results.json")
    for ix,file,i in ((4,"tiny",0),(3,"sixteen",1)):
        d=read("sample_rust_"+file+".json")
        r=d["controller"]
        check(r["ix"]==ix and r["program"]==config["serial"]["exe"])
        check(audit(r,d["actor"].encode(),d["scorer"].encode(),synthetic(ix))==results[i])
        timing[file]=costs(r,profiles[r["label"]])
    groups={}
    score=read("sample_outcomes.json")
    all_runs=[]
    for i in range(3):
        d=read(f"sample_batch{i}.json")
        r=d["controller"]
        check(r["ix"]==i and r["program"]==config["serial"]["exe"])
        timing[str(i)]=costs(r,profiles[r["label"]])
        res=recorded(i,d)
        groups[i]=res.pop("rows")
        check(res==score["execution"][str(i)])
        for j in (2,4):
            all_runs.extend(v[1] for v in json.loads(d["actor"].splitlines()[j])[2][1])
    check(len(all_runs)==len(set(all_runs))==72)
    rows=partition(groups,project)
    check(rows==score["details"] and summary(list(rows.values()))==score["overall"])
    check(sha256(wire(groups)).hexdigest()==score["scored"])
    all_rows={k:v for group in groups.values() for k,v in group.items()}
    check({r["parent"] for r in all_rows.values()}=={3*UNIT//4})
    check(len(all_rows)==36)
    check(wire(sensitivity(score))==(HERE/"sample_bounds.json").read_bytes())
    more=assess({"all":(advantage(score["overall"]["totals"]),True)},12,3*UNIT//4,True)
    tables={"all":floor(all_rows.values())}
    for s in score["without"]:
        left={k for i in range(3) for k,t,_ in slots(i) if t!=s and k in all_rows}
        check(summary([rows[k] for k in left])==score["without"][s])
        tables[s]=floor([all_rows[k] for k in left])
    for k,ref in tables.items():
        avg={name:F(s) for name,s in ref["average"].items()}
        src=score["overall"] if k=="all" else score["without"][k]
        check(avg["actual"]==F(src["totals"]["decision"][0],D*D*src["n"]))
        check(avg["Jeffreys"]==F(src["totals"]["Jeffreys"][0],D*D*src["n"]))
        check(avg["actual"]>=avg["hard"]>=avg["mix"]>=avg["free"])
    return dict(complete=flags,costs=timing,ceilings=tables,
                fixed_parent_full_optimistic=len(more["strict_all"]),runs=len(all_runs))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
