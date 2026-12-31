"""One frozen experiment: three synthetic asynchronous traces, eight checks."""
from pathlib import Path
from fractions import Fraction as F
import hashlib, json, os, resource, sys, time, traceback
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
from async_cells import Work, Rejected, canonical, encode, digest, instance, run_async, read_query, validate_schedule, norm

REF=(F(1,16),F(-1,16400))
CORE_SHA="46a6128a77051888f0ba1b96f644d61439552168bc8640c0f3944480bd9b389c"
COUNT=dict(async_attempted=0,async_completed=0,expected_rejections=0,
           async_preflight_calls_attempted=0,async_preflight_calls_rejected=0,
           history_checks=0,independent_F_evaluations=0,source_reads=0,source_bytes=0)
RUNS,CALLS,AUDITS,PREFLIGHTS={},{},[],[]

def need(ok,message):
    if not ok: raise AssertionError(message)

def bounded(path,limit=262144):
    if path.is_symlink(): raise Rejected("source symlink")
    with path.open("rb") as f: raw=f.read(limit+1)
    COUNT["source_reads"]+=1;COUNT["source_bytes"]+=len(raw)
    if len(raw)>limit: raise Rejected("source byte cap")
    return raw

def snapshot(manifest):
    found={}
    for name,wanted in sorted(manifest["files"].items()):
        if "/" in name or name in ("",".",".."): raise Rejected("flat source name")
        raw=bounded(BASE/name)
        got=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        need(got==wanted,"source changed: "+name);found[name]=got
    need(found["quadratic_chart.py"]["sha256"]==CORE_SHA,"old core identity")
    return found

def audit_work(label):
    w=Work();AUDITS.append(dict(label=label,object=w));return w

def physical_F(z,w):
    COUNT["independent_F_evaluations"]+=1
    a,b=z;c=w.div(w.add(a,b),8)
    return w.add(a,w.div(w.mul(c,c),4)),w.add(b,w.div(w.mul(a,c),8))

def call(label,sources,**kwargs):
    COUNT["async_attempted"]+=1;t,c=time.monotonic(),time.process_time()
    row=CALLS[label]=dict(completed=False,progress={})
    try:
        result=run_async(source_identities=sources,progress=row["progress"],**kwargs)
        RUNS[label]=result;row["completed"]=True;COUNT["async_completed"]+=1
        return result
    except BaseException as error:
        row.update(error_type=type(error).__name__,error=str(error),
                   partial_progress_available=bool(row["progress"]),
                   observed_work_snapshot_available=row["progress"].get("work_snapshot_complete",False))
        raise
    finally:
        row.update(wall_seconds=time.monotonic()-t,cpu_seconds=time.process_time()-c)

def audit(r,label):
    w=audit_work(label)
    q,eps=r["contract"]["q"],r["contract"]["epsilon"]
    need(q==F(1,64) and r["contract"]["gamma"]==F(1,16) and r["contract"]["beta"]==0,"exact constants")
    bounds=[w.mul(2,r["contract"]["rho"])]
    for k,z in enumerate(r["history"]):
        m=k//(2+r["input"]["tau"])
        while len(bounds)<=m:bounds.append(w.add(w.mul(q,bounds[-1]),eps))
        distance=norm(tuple(w.sub(z[j],REF[j]) for j in range(2)))
        need(distance<=bounds[m],"event theorem")
        need(norm(z)<=r["contract"]["rho"],"product box")
        COUNT["history_checks"]+=1
    y=physical_F(r["final_z"],w);need(y==r["final_H"],"physical F versus rows")
    residual=tuple(w.sub(y[j],instance()[2][j]) for j in range(2))
    need(residual==r["residual"] and norm(residual)==r["residual_inf"],"residual")
    distance=norm(tuple(w.sub(r["final_z"][j],REF[j]) for j in range(2)))
    need(distance<=r["posterior_distance_bound"],"posterior")
    need(r["residual_inf"]<=r["event_bound"]["residual_bound"],"event residual bound")
    n=r["counts"]["events_completed"]
    need(r["counts"]["row_evaluations_completed"]==n+2,"row count")
    need(r["counts"]["query_reads_completed"]==n,"query count")
    need(r["counts"]["messages_serialized"]==2*n,"message count")
    return dict(reference_distance=distance,independent_H=y)

def zero_delay(sources):
    r=call("delay0_grid80",sources,tau=0)
    need(r["target_met"] and r["planned_events"]==20,"zero-delay target")
    return audit(r,"delay0")

def bounded_delay(sources):
    r=call("delay3_grid80",sources,tau=3)
    need(r["target_met"] and r["planned_events"]==50,"delayed target")
    need(any(t["timestamps"][1-t["owner"]]<t["event"] for t in r["trace"]),"stale reads absent")
    return audit(r,"delay3")

def coarse_grid(sources):
    r=call("delay0_grid8_short",sources,tau=0,bits=8,forced_events=2)
    need(not r["target_met"],"coarse grid falsely met target")
    detail=audit(r,"coarse");w=audit_work("grid necessary bound")
    need(F(1,16400)<F(1,512),"nearest grid point")
    lower=w.mul(w.sub(1,r["contract"]["q"]),F(1,16400))
    need(r["residual_inf"]>=lower>F(1,10**18),"coarse necessary residual")
    return dict(audit=detail,necessary_residual_lower_bound=lower,scope="this grid and product box")

def merge_interaction(sources):
    w=audit_work("merge interaction")
    a,b=(F(1,16),F(0)),(F(0),F(1,16))
    total=tuple(w.add(a[j],b[j]) for j in range(2))
    ya,yb,yt=physical_F(a,w),physical_F(b,w),physical_F(total,w)
    cross=tuple(w.sub(w.sub(yt[j],ya[j]),yb[j]) for j in range(2))
    need(cross==(F(1,32768),F(1,16384)),"exact merge interaction")
    bound=w.mul(F(1,16),w.mul(norm(a),norm(b)))
    need(0<norm(cross)<=bound,"interaction bound")
    return dict(individual_targets=(ya,yb),merged_response=yt,interaction=cross,bound=bound)

def reference_and_box(sources):
    w=audit_work("reference and box")
    need(physical_F(REF,w)==instance()[2],"reference root")
    rho=F(1,4);square=w.add(w.mul(rho,rho),w.mul(rho,rho))
    need(square>w.mul(rho,rho) and norm((rho,rho))==rho,"mixed coordinate domain")
    return dict(reference=REF,reference_not_passed_to_solver=True,mixed_euclidean_squared=square)

def reject(fn):
    try:fn()
    except (Rejected,ValueError,TypeError):
        COUNT["expected_rejections"]+=1;return
    raise AssertionError("expected rejection absent")

def packet_boundaries(sources):
    w=audit_work("packet boundaries")
    counters=dict(query_reads_attempted=0,query_reads_completed=0,query_bytes_read=0)
    ctx=digest(dict(synthetic="packet control",sources=sources))
    good=dict(schema="hepta.nonlinear-async-query.v1",context=ctx,event=4,owner=0,
        reads=[dict(coordinate=0,state_index=4,value=F(1,16)),dict(coordinate=1,state_index=1,value=F(0))])
    need(read_query(canonical(good),ctx,0,4,3,w,counters)==(F(1,16),F(0)),"valid query")
    variants=[]
    z=json.loads(canonical(good));z["context"]="0"*64;variants.append(z)
    z=json.loads(canonical(good));z["owner"]=True;variants.append(z)
    z=json.loads(canonical(good));z["reads"][1]["state_index"]=5;variants.append(z)
    z=json.loads(canonical(good));z["reads"][1]["state_index"]=0;variants.append(z)
    z=json.loads(canonical(good));z["reads"][0]["state_index"]=3;variants.append(z)
    z=json.loads(canonical(good));z["reads"][0]["value"]=["2","32"];variants.append(z)
    for z in variants:reject(lambda z=z:read_query(canonical(z),ctx,0,4,3,w,counters))
    duplicate=canonical(good)[:-1]+b',"owner":0}'
    reject(lambda:read_query(duplicate,ctx,0,4,3,w,counters))
    return dict(valid=1,invalid=7,counts=counters)

def schedule_boundaries(sources):
    need(validate_schedule([0,1,0,1])==[0,1,0,1],"valid schedule")
    for value in ([0,0],[True,0],[0],[0,1]*129):
        reject(lambda value=value:validate_schedule(value))
    return dict(invalid=4,starvation_gate=True)

def configuration_boundaries(sources):
    def preflight(kwargs,identities):
        progress={};PREFLIGHTS.append(progress)
        COUNT["async_preflight_calls_attempted"]+=1
        reject(lambda:run_async(source_identities=identities,progress=progress,**kwargs))
        COUNT["async_preflight_calls_rejected"]+=1
        need(progress.get("status")=="failed" and progress.get("stage")=="preflight" and
             progress.get("work_created") is False and progress.get("scientific_completed") is False and
             progress.get("work_snapshot_complete") is False and
             "_work" not in progress and "work" not in progress and "error_type" in progress,
             "preflight progress retained without arithmetic or completion")
    for kwargs in (dict(tau=-1),dict(tau=0,bits=0),dict(tau=0,forced_events=True),dict(tau=0,forced_events=257)):
        preflight(kwargs,sources)
    preflight(dict(tau=0),{})
    return dict(preflight_rejections=5,update_events=0)

CASES=(zero_delay,bounded_delay,coarse_grid,merge_interaction,reference_and_box,
       packet_boundaries,schedule_boundaries,configuration_boundaries)

def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    t,c=time.monotonic(),time.process_time()
    freeze=bounded(BASE/"SOURCE_FREEZE.json");manifest=json.loads(freeze)
    need(manifest["schema"]=="hepta.async-cells.source-freeze.v1","freeze schema")
    before=snapshot(manifest);sources={n:r["sha256"] for n,r in before.items()}
    sources["SOURCE_FREEZE.json"]=hashlib.sha256(freeze).hexdigest()
    rows=[]
    with (output/"ASYNC_CASE_TRACE.jsonl").open("x") as stream:
        for fn in CASES:
            t0,c0=time.monotonic(),time.process_time();row=dict(name=fn.__name__,passed=False)
            try:row.update(detail=fn(sources),passed=True)
            except BaseException as error:
                row.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
            row.update(wall_seconds=time.monotonic()-t0,cpu_seconds=time.process_time()-c0);rows.append(row)
            stream.write(canonical(row).decode()+"\n");stream.flush();os.fsync(stream.fileno())
    errors=[]
    try:
        after=snapshot(manifest);need(bounded(BASE/"SOURCE_FREEZE.json")==freeze,"freeze changed")
        need(after==before,"sources changed")
    except BaseException as error:
        after=None;errors.append(dict(type=type(error).__name__,error=str(error)))
    result=dict(schema="hepta.async-cells.experiment.v1",status="passed" if all(r["passed"] for r in rows) and not errors else "failed",
        attempted=len(rows),passed=sum(r["passed"] for r in rows),cases=rows,errors=errors,async_runs=RUNS,async_call_lifecycle=CALLS,
        counts=COUNT,async_preflight_lifecycle=PREFLIGHTS,independent_check_work=[dict(label=r["label"],work=r["object"].snapshot()) for r in AUDITS],
        source_before=before,source_after=after,source_unchanged=after==before,freeze_sha256=hashlib.sha256(freeze).hexdigest(),
        all_inputs_explicit_synthetic=True,model_checkpoint_reads=0,old_solver_calls=0,old_qualification_suites_rerun=0,
        physical_network_measured=False,physical_worker_processes=1,logical_cells=2)
    with (output/"ASYNC_RESULTS.json").open("x") as f:
        json.dump(encode(result),f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    usage=resource.getrusage(resource.RUSAGE_SELF)
    system=os.uname()
    cost=dict(schema="hepta.async-cells.cost.v1",python_version=sys.version,
        platform=dict(sys_platform=sys.platform,sysname=system.sysname,release=system.release,machine=system.machine),
        cpu_affinity=sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
        body_wall_seconds=time.monotonic()-t,body_cpu_seconds=time.process_time()-c,
        process_peak_rss_kib=usage.ru_maxrss,
        scope="body includes source checks, controls, traces and result serialization; excludes interpreter/bundle startup and this cost serialization",
        external_runner_total_cost_separate=True,real_model_forwards=0)
    with (output/"ASYNC_COST.json").open("x") as f:
        json.dump(cost,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps(dict(status=result["status"],passed=result["passed"],attempted=len(rows),
                         synthetic_async_runs=COUNT["async_completed"]),sort_keys=True))
    return 0 if result["status"]=="passed" else 1

if __name__=="__main__":raise SystemExit(run(sys.argv[1]))
