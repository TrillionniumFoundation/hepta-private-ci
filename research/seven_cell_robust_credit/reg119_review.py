"""Audit failed trials from both peers. A duration ending in panic is never a latency sample."""
from copy import deepcopy
from hashlib import sha256
import json,re,sys
from pathlib import Path
from lineage_source import check,digest,wire
from reg72_contract import dispatch,demo

LIMITS={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
from collections import Counter

BINS=[{"program":"codex_hepta_agentd-a68e494b6ad4ba51","unit":"310af3e947a7d52e8c137185d3c689ae0a2b1351fa380c624febe6bf209b8882","cli":"359fe5df11d01163ed685d893a11c19277293a480b89a12b7e6742c84033a20c"},{"program":"codex_hepta_agentd-a68e494b6ad4ba51","unit":"59199feb46ec254857e91654d3913f5df918e5d1470c769e8527598c33ba3fe0","cli":"359fe5df11d01163ed685d893a11c19277293a480b89a12b7e6742c84033a20c"},{"program":"codex_hepta_agentd-a68e494b6ad4ba51","unit":"d1ea298f79293761d9be5e8ac22c6567a6b21e234718e2c024b75f795af4108e","cli":"359fe5df11d01163ed685d893a11c19277293a480b89a12b7e6742c84033a20c"},{"program":"codex_hepta_agentd-a68e494b6ad4ba51","unit":"f68fc7444e6bdd1141d4c1f94dd2b84a1f8f439049afb9b23435198c73792f46","cli":"359fe5df11d01163ed685d893a11c19277293a480b89a12b7e6742c84033a20c"},{"program":"codex_hepta_agentd-a68e494b6ad4ba51","unit":"d340b0fca4d7762c5eef3e9b745448a6b784d1b92fca5788c7d34c9175085923","cli":"fddb4e649e34163b300e91ec2679f6ea73285af6951d01775950664b8f265f62"}]
RUNS=[["reg119_115tracea.json","Sk115TraceA",0,8,"1fe989432fce13d599707ede852b21f51e075ba8529c7367b5d01e0d759922fd"],["reg119_115traceb.json","Sk115TraceB",0,6,"a9927186f1acd73332add94138610ba7462a63a9906d8d88a11db1f6019ab843"],["reg119_116cleana.json","Sk116CleanA",1,8,"401682e3835771f2eb7b6621d7943609762121c01628b79ff275b15ccd727628"],["reg119_116tracea.json","Sk116TraceA",2,8,"268d4034a78550e0f45e4ca87271888155ddb35e1c071223a6e92f502766ad17"],["reg119_117cleana.json","Sk117CleanA",3,8,"21f76b6635a074903c9073b49db4360b6c17b68c3c795ea80bd6ff0bb3945d79"],["reg119_119cleana.json","Sk119CleanA",4,8,"7d60b89179fbda7823feb244505ae4a38f19d460db95b15b80a074d3837713ca"]]
SITE="hepta-agentd/src/objective_published_commit_tests.rs:"


def audit(obj,name,v,b):
    relay=obj["relay"]
    size={6:2,8:16}[b]
    msg=dispatch(b,demo(b))
    check(not relay["complete"] and relay["failure"]=="ValueError" and "elapsed_ns" not in relay)
    check(relay["label"]==name and relay["ix"]==b and relay["variant"]==1)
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
    causes=Counter()
    traces=name in {"Sk115TraceA","Sk115TraceB","Sk116TraceA"}
    opens=[]
    responses=[]
    for k,_ in msg[1]:
        error=logs[k+".err"][1]
        sites=error.split("panicked at ")[1:]
        check(len(sites) in (1,2) and sites[0].startswith(SITE))
        lines=sites[0].splitlines()
        reason=lines[1]
        key={
            "signed checkpoint reached":"early_checkpoint_assert",
            "assertion " + chr(96)+"left == right"+chr(96)+" failed":"early_comparison",
            "admission: agentd protocol error: agentd returned an invalid bounded response frame":"invalid_frame",
            "admission: agentd protocol error: agentd control read timed out":"read_timeout",
        }[reason]
        causes[key]+=1
        if len(sites)>1:
            later=sites[1].splitlines()[1]
            code=("missing_path" if "fresh owner directory" in later and "NotFound" in later
                  else "poison" if "PoisonError" in later else "weak" if later=="active state" else None)
            check(code is not None)
            causes[code]+=1
        check(("TRACE115" in error)==traces)
        if traces:
            def capture(what):
                return re.findall(r"^TRACE115 "+what+r"$",error,re.M)
            [req]=map(int,capture(r"request (\d+)"))
            [rep]=map(int,capture(r"response (\d+) false"))
            check(rep>=req)
            responses.append(rep-req)
            read=capture(r"read \d+ (\w+)")[0]
            check(read in ("timeout","0","316"))
            causes["first_read_"+read]+=1
            owner=capture(r"home (true|false)")
            check(len(owner)<=1)
            causes["home_"+(owner[0] if owner else "unobserved")]+=1
            start=capture(r"open (\d+)")
            check(len(start)<=1)
            if start:
                opens.append(int(start[0])-req)
            causes["server_timeout_reported"]+=int("timeout" in capture(r"serve \d+ (\w+)"))
    check(sum(causes[x] for x in ("early_checkpoint_assert","early_comparison","invalid_frame","read_timeout"))==size)
    if v>=3:
        check(causes["invalid_frame"]+causes["read_timeout"]==size)
    if v>=1:
        check(not causes["missing_path"])
    if v>=3:
        check(not causes["poison"])
    if v>=4:
        check(not causes["weak"])
    final=json.loads(logs["profile.end"][1])
    check(final["pids.events"]=="max 0" and 0<int(final["pids.peak"])<=256)
    check(0<int(final["memory.peak"])<=2**31)
    stats={k:int(v) for k,v in (l.split() for l in final["cpu.stat"].splitlines())}
    delta={k:stats[k]-origin[k] for k in ("usage_usec","nr_periods","nr_throttled","throttled_usec")}
    check(0<delta["nr_throttled"]<=delta["nr_periods"] and delta["usage_usec"]>0)
    def span(x):
        return [len(x),min(x),max(x)] if x else None
    return dict(label=name,version=v,count=size,outcomes=dict(causes),
                request_to_open_us=span(opens),request_to_error_us=span(responses),
                peak_bytes=int(final["memory.peak"]),peak_pids=int(final["pids.peak"]),
                total_ns=relay["total_ns"],startup_ns=relay["startup_ns"],batch_ns=t,**delta)


def mutate(a):
    b=a["relay"]
    f=a["files"]["actor"]
    return [(b,"complete",True),(b,"ix",0),(b,"unit","0"*64),(b,"cli","0"*64),
            (b,"variant",1-b["variant"]),(b,"channel","0"*64),(b,"label","other"),
            (b,"marks",[["batch",15,1]]),(b["status"]["actor"]["before"][0],"cpu.max","max 100000"),
            (b["streams"]["actor"],0,0),(f["profile.end"],1,"{}\n"),(f["rows.jsonl"],1,"")]


def main():
    trials=[]
    checks=0
    for file,name,v,b,h in RUNS:
        content=Path(file).read_bytes()
        check(sha256(content).hexdigest()==h)
        [x]=json.loads(content)
        check(wire([x])==content)
        trials.append(audit(x,name,v,b))
        for j in range(len(mutate(x))):
            y=deepcopy(x)
            obj,key,val=mutate(y)[j]
            obj[key]=val
            try:
                audit(y,name,v,b)
            except ValueError:
                checks+=1
            else:
                raise AssertionError("mutation accepted")
    return dict(trials=trials,input_paths=sum(a["count"] for a in trials),
                delivered_to_B=0,completed=0,mutations_rejected=checks)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
