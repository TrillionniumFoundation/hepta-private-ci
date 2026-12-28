"""Audit failed trials from both peers. A duration ending in panic is never a latency sample."""
from copy import deepcopy
from hashlib import sha256
import json,re,sys
from pathlib import Path
from lineage_source import check,digest,wire
from reg72_contract import dispatch,demo

LIMITS={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
BINS=[{"program":"codex_hepta_agentd-a68e494b6ad4ba51","unit":"d84d8b7c39c20e9f330e58b63d95941de6e023e87e9a79816187676f03dbd539","cli":"c56765faff1c0ec4d171839766fe38c6a471ee8a9485dd44718f489411dba421"},{"program":"codex_hepta_agentd-a68e494b6ad4ba51","cli":"359fe5df11d01163ed685d893a11c19277293a480b89a12b7e6742c84033a20c","unit":"e433994535f5755cef517a82d66979504aac7009ca0aeb6bdb62d8ede701486e"},{"program":"codex_hepta_agentd-a68e494b6ad4ba51","unit":"a23fb1496d5fb0988022404be18470e5be91bd536b263236bd8fe8ba44b4cd9b","cli":"359fe5df11d01163ed685d893a11c19277293a480b89a12b7e6742c84033a20c"}]
STEPS=[0,1,1,0,1,0,0,1]
SITE="hepta-agentd/src/objective_published_commit_tests.rs:"


def audit(obj,name,v,b):
    relay=obj["relay"]
    size={6:2,8:16}[b]
    msg=dispatch(b,demo(b))
    check(not relay["complete"] and relay["failure"]=="ValueError" and "elapsed_ns" not in relay)
    check(relay["label"]==name and relay["ix"]==b and relay["variant"]==min(1,v))
    check(relay["package"]=="Sk109PackADir" and relay["images"] is True)
    check(all(relay[k]==val for k,val in BINS[v].items()))
    [[stage,n,t]]=relay["marks"]
    check(stage=="batch" and n==size and 0<t<relay["total_ns"]-relay["startup_ns"])
    check(relay["channel"]==digest(msg))
    check(set(obj["files"])==set(relay["streams"])==set(relay["status"])=={"actor","scorer"})
    for role,logs in obj["files"].items():
        check(relay["streams"][role][0]!=0)
        for h,s in logs.values():
            check(sha256(s.encode()).hexdigest()==h)
        secret=relay["status"][role]
        [limits,at_ready]=secret["before"]
        check(limits==LIMITS and "after" not in secret)
        rows=[json.loads(x) for x in logs["rows.jsonl"][1].splitlines()]
        check(all(0<a[0]<c[0] for a,c in zip(rows,rows[1:])))
        frames=[["out",["ready",role,b,limits,at_ready]]]
        if role=="actor":
            frames.append(["in",msg])
        else:
            frames.extend([["in",["start",b]],["out",msg]])
            check(set(logs)=={"rows.jsonl","local_usage.json"})
        check([x[1:] for x in rows]==frames)
        cpu=json.loads(logs["local_usage.json"][1])
        check([p[0] for p in cpu]==[m[0] for direction,m in frames if direction=="out"])
        check(cpu[0][1]["usage_usec"]>=at_ready["usage_usec"])
        if role=="actor":
            origin=cpu[0][1]
    logs=obj["files"]["actor"]
    check(set(logs)=={"rows.jsonl","local_usage.json","profile.end"}|
          {k+suf for k,_ in msg[1] for suf in (".log",".err")})
    later=[]
    location,reason=("182:37","signed checkpoint reached") if size==16 else (
        ("220:70",'admission: Protocol("agentd returned an invalid bounded response frame")') if v==2
        else ("188:9","assertion `left == right` failed\n  left: 0\n right: 1"))
    for k,_ in msg[1]:
        error=logs[k+".err"][1]
        check(error.split("panicked at ",1)[1].startswith(SITE+location+":\n"+reason+"\n"))
        for site in error.split("panicked at ")[2:]:
            check('code: 2, kind: NotFound' in site and "No such file or directory" in site)
            loc=site.split(":\n",1)[0]
            check(loc in ("hepta-agentd/src/intelligence_published_committed_fixture.rs:153:32",
                          "hepta-agentd/src/intelligence_cell_test_support.rs:240:14"))
            later.append(loc)
    final=json.loads(logs["profile.end"][1])
    check(final["pids.events"]=="max 0" and 0<int(final["pids.peak"])<=256)
    check(0<int(final["memory.peak"])<=2**31)
    stats={k:int(v) for k,v in (l.split() for l in final["cpu.stat"].splitlines())}
    delta={k:stats[k]-origin[k] for k in ("usage_usec","nr_periods","nr_throttled","throttled_usec")}
    check(0<delta["nr_throttled"]<=delta["nr_periods"] and delta["usage_usec"]>0)
    return dict(label=name,version=v,count=size,location=location,worker_errors=len(later),
                missing_dir=sum("fixture" in s for s in later),missing_file=sum("support" in s for s in later),
                peak_bytes=int(final["memory.peak"]),peak_pids=int(final["pids.peak"]),
                total_ns=relay["total_ns"],startup_ns=relay["startup_ns"],batch_ns=t,**delta)


def mutate(a):
    b=a["relay"]
    f=a["files"]["actor"]
    return [(b,"complete",True),(b,"ix",6),(b,"unit","0"*64),(b,"cli","0"*64),
            (b,"variant",1-b["variant"]),(b,"channel","0"*64),(b,"label","other"),
            (b,"marks",[["batch",15,1]]),(b["status"]["actor"]["before"][0],"cpu.max","max 100000"),
            (b["streams"]["actor"],0,0),(f["profile.end"],1,"{}\n"),(f["rows.jsonl"],1,"")]


def main():
    def read(key):
        src=Path("reg109_"+key+".json").read_bytes()
        val=json.loads(src)
        check(wire(val)==src)
        return val
    pilots=[audit(x,n,v,6) for x,n,v in zip(read("pilots"),
            ["Sk109CPilotA","Sk109RPilotA","Sk110SignalA"],[1,0,2],strict=True)]
    trials=[]
    rejected=0
    for k,x in enumerate([r for i in range(4) for r in read("pair"+str(i))]):
        args=("Sk109Trial"+str(k),STEPS[k],8)
        trials.append(audit(x,*args))
        for j in range(12):
            y=deepcopy(x)
            obj,name,value=mutate(y)[j]
            obj[name]=value
            try:
                audit(y,*args)
            except ValueError:
                rejected+=1
            else:
                raise AssertionError("accepted")
    check(len(trials)==8 and rejected==96)
    check(sum(x["missing_dir"] for x in trials)==118 and sum(x["missing_file"] for x in trials)==3)
    delta=[]
    for i in range(0,8,2):
        old,new=sorted(trials[i:i+2],key=lambda t:t["version"])
        delta.append({k:new[k]-old[k] for k in ("total_ns","usage_usec")})
    return dict(pilots=pilots,trials=trials,complete=0,input_paths=128,delivered_to_B=0,
                mutations_rejected=rejected,failed_window_deltas=delta)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
