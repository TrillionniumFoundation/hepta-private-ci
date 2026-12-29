"""Run the real upstream owner with each HCSN size, two ticks and a cross-process restore."""
import argparse
import json
import resource
import sqlite3
import subprocess
from dataclasses import replace
from bridge import (BudgetOwner,BudgetError,Frontier,Cost,ACTIONS,AXES,BLOBS,PROFILE,UPSTREAM,
    HERE,SCALES,SUPPORT,OBJECTIVE,EVENTS,STEM,RATE,Native,Stem,Q,checked,advance,register,bind,
    unpack,read_snapshot,reopen,sha,canonical,asdict,rate,ensure,digest_json,exclusive,
    tempfile,os,time,np,sys,Path)

RUN="private-local-ledger"


def op(owner,run,size):
    row,=[v for v in owner.inspect(run)["processes"] if v["process_id"]==size]
    return Frontier(*(row[k] for k in ("run_id","process_id","epoch","revision","state_digest")))


def worker(folder,stage,size):
    ensure(folder.resolve().parent==HERE and folder.name.startswith("stem-"),"non-fixture")
    owner=BudgetOwner(folder/"owner.sqlite3")
    run="pending" if stage=="pending" else RUN
    f=op(owner,run,size)
    if stage in ("pending","cold"):
        ensure(f.revision==f.epoch==0,"cold")
        advance(owner,folder,f,size,EVENTS[0].reshape(1,1,32),
                "reserved" if stage=="pending" else "committed")
    elif stage=="resume":
        ensure(f.revision==1 and f.epoch==0,"current frontier")
        next_f=reopen(owner,folder,f,size)
        ensure(next_f==replace(f,epoch=1),"epoch")
        rejected(owner,run,"stale_epoch_after_reopen",
                 lambda:advance(owner,folder,f,size,EVENTS[1].reshape(1,1,32)))
        end,payload=advance(owner,folder,next_f,size,EVENTS[1].reshape(1,1,32))
        ensure(len(payload)==112 and end==op(owner,run,size),"response")
        exclusive(folder/(size+".delivered"),payload)
    else:
        raise ValueError("stage")


def child(folder,mode,size,expected):
    start=time.monotonic_ns()
    finished=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"--worker",mode,
                            "--folder",str(folder),"--size",size],
                            cwd=folder,stdin=subprocess.DEVNULL,timeout=480)
    ensure(finished.returncode==expected,"worker exit "+mode+" "+str(finished.returncode))
    return dict(stage=mode,exit_code=finished.returncode,elapsed_ns=time.monotonic_ns()-start)


def balance(owner,run):
    status=owner.inspect(run)
    summary=status["run"]
    actual=status["operations"]
    ensure(summary["used_operations"]==len(actual),"operation count")
    for field in AXES:
        spent=sum(v["ticket"]["cost"][field] for v in actual)
        ensure(summary["initial"][field]-spent==summary["remaining"][field]>=0,"owner conservation")
    return status


def rejected(owner,run,why,command):
    before=balance(owner,run)
    try:
        command()
    except (BudgetError,ValueError) as e:
        ensure(before==balance(owner,run),"write after refusal")
        return [why,str(e)]
    raise AssertionError("expected refusal "+why)


def denials(owner,folder,size):
    out=[]
    for name in AXES:
        run="low-"+size+"-"+name
        requested=rate(size)
        limits=replace(requested,**{name:getattr(requested,name)-1})
        owner.create_run(run,limits,OBJECTIVE)
        f=register(owner,folder,run,size)
        reason=rejected(owner,run,"under_"+name,
                  lambda:advance(owner,folder,f,size,EVENTS[0].reshape(1,1,32)))
        ensure(reason[1]=="budget exhausted","wrong rejection")
        out.append(reason)
    return out


def controls(owner,folder,size,initial,current):
    key,_=bind(size)
    checks=[]
    for field in asdict(key):
        edited=replace(key,**{field:sha(b"altered binding")})
        refusal=rejected(owner,RUN,"wrong_"+field,lambda:owner.restore(current,edited))
        ensure(refusal[1]=="restore binding mismatch","identity")
        checks.append(refusal)
    checks.append(rejected(owner,RUN,"stale_revision",lambda:reopen(owner,folder,initial,size)))
    checks.append(rejected(owner,RUN,"wrong_event",
        lambda:advance(owner,folder,current,size,EVENTS[0].reshape(1,1,32))))
    checks.append(rejected(owner,RUN,"wrong_model",lambda:reopen(owner,folder,current,
                    SCALES[(SCALES.index(size)+1)%3])))
    blob=checked(folder/current.state_digest,current.state_digest)
    wrong=blob[:-1]+bytes([blob[-1]^1])
    checks.append(rejected(owner,RUN,"damaged_checkpoint",lambda:unpack(current,size,key,wrong)))
    # Even a syntactically valid old checkpoint cannot replace an active head at a new revision.
    prior=replace(current,state_digest=initial.state_digest)
    checks.append(rejected(owner,RUN,"substitute_old_body",lambda:owner.restore(prior,key)))
    return checks


def reference(folder,size,markers):
    start=time.monotonic_ns()
    parent=Stem.load(STEM/"results"/size/"weights.npz")
    state=None
    outputs=[]
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        engine=Native(tmp)
        for t,f in enumerate(markers):
            x=EVENTS[t].reshape(1,1,32)
            keys,state=parent.run(x,state=state,native=engine)
            expected=parent.predict(keys).astype("<f4").tobytes()
            restored,payload=read_snapshot(folder,f,size)
            ensure(payload==expected and np.array_equal(state,restored),"unwrapped comparison")
            if t==1:
                ensure(payload==(folder/(size+".delivered")).read_bytes(),"released bytes")
            outputs.append(dict(step=t+1,state=sha(state.astype("<u4").tobytes()),
                                scores=sha(expected),q24_words=state.size,matching_fp32=28))
        ensure(engine.report["pairs"]==2*parent.layers*parent.d,"reference state coverage")
        return dict(unwrapped=True,not_charged_to_experiment_run=True,steps=outputs,
                    native_calls=engine.report["calls"],pairs=engine.report["pairs"],
                    wall_ns=time.monotonic_ns()-start)


def reconcile(owner,folder,markers):
    state=balance(owner,RUN)
    ensure(len(state["operations"])==6 and all(x["status"]=="stopped" for x in state["processes"]),"completion")
    traces=[]
    for row in state["operations"]:
        size=row["process_id"]
        book=markers[size]
        rev=row["ticket"]["frontier"]["revision"]
        ensure(rev in (1,2),"operation")
        ev=json.loads((folder/(row["operation_id"]+".json")).read_bytes())
        ensure(row["result_digest"]==ev["snapshot"]==book[rev].state_digest and
               ev["previous"]==book[rev-1].state_digest and
               row["ticket"]["frontier"]["epoch"]==rev-1,"snapshot chain")
        ensure(row["outcome"]==("succeeded" if rev==1 else "stopped"),"outcome")
        ensure(ev["observed"]["actual"]==ev["reserved"]==row["ticket"]["cost"]==asdict(rate(size)),
               "actual vs reservation")
        ensure(ev["operation"]==row["operation_id"] and ev["input"]==sha(EVENTS[rev-1].tobytes()),"receipt")
        restored,payload=read_snapshot(folder,book[rev],size)
        ensure(sha(restored.astype("<u4").tobytes())==ev["state_sha256"] and sha(payload)==ev["output"],
               "observation digest")
        traces.append(dict(size=size,revision=rev,outcome=row["outcome"],**ev))
    for field in AXES:
        ensure(state["run"]["remaining"][field]==0 and
              sum(x["observed"]["actual"][field] for x in traces)==state["run"]["initial"][field],
              "total observed work")
    return dict(shared=state["run"],observations=traces,
                kinds=[x["kind"] for x in state["events"]],owner_commitment=digest_json(state))


def run(folder):
    owner=BudgetOwner.create(folder/"owner.sqlite3")
    limits=Cost(**{k:sum(2*getattr(rate(size),k) for size in SCALES) for k in AXES})
    owner.create_run(RUN,limits,OBJECTIVE)
    markers={s:[register(owner,folder,RUN,s)] for s in SCALES}
    result=dict(authority="DENY_ALL",upstream=UPSTREAM,files=BLOBS,objective=OBJECTIVE,
                profile=PROFILE,rate=RATE,support=SUPPORT,scales={},
                numpy=np.__version__,sqlite=sqlite3.sqlite_version,python=sys.version.split()[0],
                single_blas_thread=os.environ["OPENBLAS_NUM_THREADS"],gpu=False,training=False)
    low=SCALES[0]
    owner.create_run("pending",rate(low),OBJECTIVE)
    first=register(owner,folder,"pending",low)
    crash=child(folder,"pending",low,23)
    owner=BudgetOwner(folder/"owner.sqlite3")
    pending=balance(owner,"pending")
    ensure(pending["operations"][0]["outcome"]=="pending" and
           not any(pending["run"]["remaining"].values()),"non-refundable")
    no_resume=rejected(owner,"pending","no_pending_reopen",
                       lambda:reopen(owner,folder,op(owner,"pending",low),low))
    no_owner_reopen=rejected(owner,"pending","owner_pending",lambda:owner.restore(op(owner,"pending",low),bind(low)[0]))
    ensure(no_owner_reopen[1]=="process is not active","pending gate")
    no_retry=rejected(owner,"pending","no_automatic_retry",
                lambda:advance(owner,folder,first,low,EVENTS[0].reshape(1,1,32)))
    ensure(not list(folder.glob("step.*.json")),"premature physical record")
    result["interrupted_before_infer"]=dict(process=crash,
        reserved=pending["run"]["initial"],actual_confirmed=asdict(Cost()),outcome="pending",
        errors=[no_resume,no_owner_reopen,no_retry])
    for size in SCALES:
        denied=denials(owner,folder,size)
        before=markers[size][0]
        process1=child(folder,"cold",size,37)
        owner=BudgetOwner(folder/"owner.sqlite3")
        current=op(owner,RUN,size)
        ensure(current.epoch==0 and current.revision==1,"cold commit")
        ensure(not (folder/(size+".delivered")).exists(),"unexpected early delivery")
        markers[size].append(current)
        denied.extend(controls(owner,folder,size,before,current))
        process2=child(folder,"resume",size,0)
        owner=BudgetOwner(folder/"owner.sqlite3")
        end=op(owner,RUN,size)
        ensure(end.epoch==1 and end.revision==2,"resumed revision")
        markers[size].append(end)
        denied.append(rejected(owner,RUN,"stopped",lambda:reopen(owner,folder,end,size)))
        ref=reference(folder,size,markers[size][1:])
        result["scales"][size]=dict(binding=asdict(bind(size)[0]),processes=[process1,process2],
                allowance=asdict(rate(size)),denied=denied,stale_previous_epoch_rejected=True,
                reference=ref)
        print("MATCH",size,"steps=2","cost",asdict(rate(size)),"rejects",len(denied)+1,flush=True)
    result.update(reconcile(owner,folder,markers))
    result["peak_kib"]=dict(parent=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                              max_child=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return result


def freeze():
    names=("PLAN_ZH.md","bridge.py","exercise.py")
    return "".join(sha((HERE/n).read_bytes())+"  "+n+"\n" for n in names).encode()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--worker",choices=["cold","resume","pending"])
    p.add_argument("--folder",type=Path)
    p.add_argument("--size",choices=SCALES)
    p.add_argument("--new",type=Path)
    args=p.parse_args()
    lock=freeze()
    ensure((HERE/"SOURCE.sha256").read_bytes()==lock,"freeze")
    if args.worker:
        worker(args.folder,args.worker,args.size)
    else:
        ensure(args.new and args.new.resolve().parent==HERE and not args.new.exists(),"exclusive result")
        started=time.monotonic_ns()
        with tempfile.TemporaryDirectory(dir=HERE,prefix="stem-") as tmp:
            ans=run(Path(tmp))
        ensure(lock==freeze(),"source changed")
        ans.update(source=sha(lock),wall_ns=time.monotonic_ns()-started)
        body=(canonical(ans)+"\n").encode()
        exclusive(args.new,body)
        print(args.new.name,len(body),sha(body),ans["shared"],flush=True)
