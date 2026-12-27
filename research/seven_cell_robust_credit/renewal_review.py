"""Read closed qualification files. Recompute each call without importing the native runtime."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from renewal_exact import Q,check,physical,proof,replay,slack
from renewal_pair import verify,digest


def wire(x):
    return (json.dumps(x,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n").encode()


def calls(path,info,job):
    stream=sha256()
    last="0"*64
    count=info["native_calls"]
    pending=None
    number=0
    with path.open("rb") as f:
        for i,line in enumerate(f):
            data=json.loads(line)
            check(data["sequence"]==i and data["previous_sha256"]==last and line==wire(data))
            kind,rec=data["kind"],data["data"]
            if i==0:
                check(kind=="header" and rec["runtime_job_id"]==job)
                for key in ("native_sha256","runtime_source_sha256","profile_sha256"):
                    check(rec[key]==info[key])
            elif i==2*count+1:
                check(kind=="terminal" and rec["outcome"]=="scientific_checks_completed")
                state=rec["state"]
                check(state["durable_records"]==i and state["durable_prefix_sha256"]==stream.hexdigest())
                check(state["last_durable_record_sha256"]==last and state["durable_bytes"]==number)
            elif i%2:
                check(i<2*count and kind=="request" and rec["call_sequence"]==(i+1)//2)
                pending=rec
            else:
                check(i<=2*count and kind=="returned" and rec["call_sequence"]==i//2)
                check(rec["raw_type"]=="int" and type(rec["raw_return"]) is int)
                yield pending,rec["raw_return"]
                pending=None
            number+=len(line)
            stream.update(line)
            last=sha256(line).hexdigest()
    check(i==2*count+1 and pending is None)
    r=info["native_return_retention"]
    check(r["closed"] is True and not r["poisoned"] and r["pending_request"] is None)
    check(r["durable_prefix_sha256"]==stream.hexdigest() and r["last_durable_record_sha256"]==last)
    check(r["durable_bytes"]==number==path.stat().st_size and r["durable_records"]==i+1<=26000)
    check(r["exceptions_observed"]==0 and r["path"]==path.name)
    check(all(r[k]==count for k in ("requests","invocations_observed","returns_observed","durable_outcomes")))


def load_run(root,arm,packet):
    folder=root/arm
    stamp=json.loads((root/(arm+".json")).read_bytes())
    check(stamp["exit"]==0 and all(packet[k]==v for k,v in stamp.items()))
    check({p.name:[p.stat().st_size,digest(p)] for p in folder.iterdir()}==stamp["files"])
    check(not (folder/"FAILURE.json").exists())
    for k,ext in enumerate(["out","err"]):
        p=root/(arm+"."+ext)
        check([p.stat().st_size,digest(p)]==stamp["streams"][k])
    rec=json.loads((folder/"QUALIFICATION.json").read_bytes())
    check(rec==json.loads((root/(arm+".out")).read_bytes()) and rec["passed"] is True)
    check(rec["python_optimize"]==0 and rec["trajectory_sha256"]==digest(folder/"TRAJECTORIES.json"))
    check(all(rec[k]==v for k,v in packet["numbers"].items()))
    return rec


def run(where,job):
    art,paths=verify(where/"before",where/"head")
    packet=json.loads((where/"renewal.json").read_bytes())
    root=where/"receipts"
    runs=packet["runs"]
    for k,v in runs.items():
        saved=load_run(root,k,v)
        check(saved["runtime_source_sha256"]==digest(paths[k]))
        if k=="durable":
            info=saved
    check(runs["original"]["numbers"]==runs["durable"]["numbers"])
    workload=json.loads((art/"workload.json").read_bytes())["cases"]
    valid=[u for u in workload if u["expected"]["status"]=="returned"]
    rows=json.loads((root/"durable/TRAJECTORIES.json").read_bytes())
    check(len(valid)==256 and len(workload)==268 and len(rows)==12)
    check(info["native_calls"]==(12852 if packet["mode"]=="torch" else 12544))
    records=calls(root/"durable/NATIVE_RETURNS.jsonl",info,job)
    digest_all=sha256()
    min_a,min_z=(),()
    steps=0
    mismatches=[0]*5
    largest=[0]*5

    def step(state,loc,want=None):
        nonlocal steps,min_a,min_z
        x,b=next(records)
        y,a=next(records)
        check(x["function"]=="renewal_b_q24" and y["function"]=="renewal_a_q24")
        check(x["location"]==loc==y["location"])
        v,w,db,g,rb=x["arguments"]
        u,da,ra=y["arguments"]
        check((v,w)==state and u==w)
        check(all(type(n) is int and 0<=n<=Q for n in [v,w,u,db,g,rb,da,ra,b,a]))
        check(db+g+rb<=Q and da+ra<=Q and max(db+g,da)<=Q*122//125)
        check((2*(db*v+g*w)+Q)//(2*Q)+rb==b and (2*da*u+Q)//(2*Q)+ra==a)
        if want is not None:
            check(want==(b,a))
        i,j=slack(db,g,da)
        for tag,score in enumerate([i,j]):
            prev=(min_a,min_z)[tag]
            if not prev or score<prev[0]:
                if tag==0:
                    min_a=(score,steps)
                else:
                    min_z=(score,steps)
        digest_all.update(wire([x,b,y,a]))
        steps+=1
        return (b,a),(db,g,rb,da,ra)

    profiles=["constant","sweep","switching","oscillating"]
    for i,trace in enumerate(rows):
        name,init=trace["profile"],trace["initial"]
        check(name==profiles[i//3] and init==[(i%3)/2]*2 and len(trace["steps"])==512)
        state=tuple(int(x*Q) for x in init)
        for t,(drive,clock,b,a,*_) in enumerate(trace["steps"]):
            state,nums=step(state,["trajectory",name,init,t],(b,a))
            for j,(expected,got) in enumerate(zip(physical(drive,clock),nums,strict=True)):
                delta=abs(int(expected*Q)-got)
                mismatches[j]+=int(delta>0)
                largest[j]=max(largest[j],delta)
    for i in range(128):
        left,right=valid[2*i:2*i+2]
        if i%32==0:
            state=tuple(left["arguments"][:2])
        want=tuple(v["expected"]["values"][0] for v in (left,right))
        state,coef=step(state,["frozen_service",i],want)
        check(tuple(left["arguments"][2:]+right["arguments"][1:])==coef)
    if packet["mode"]=="torch":
        for dtype in ("torch.float64","torch.float32"):
            state=(3*Q//8,5*Q//8)
            for i in range(77):
                state,_=step(state,["torch_comparison",dtype,i])
    check(next(records,None) is None and steps*2==info["native_calls"])
    return dict(steps=steps,calls=2*steps,call_content=digest_all.hexdigest(),
                coefficient_mismatches=mismatches,max_delta=largest,
                min_margin=[[str(v),t] for v,t in [min_a,min_z]],
                inside=min(min_a[0],min_z[0])>=0,certificate=proof(),
                decimal=replay(rows),trace=info["trajectory_sha256"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]),sys.argv[2])))
