"""Cloud owner: separate producer and saved processes; no model import."""
import os,selectors,signal,subprocess,sys,time,traceback
from pathlib import Path
import nir_io as I
import cloud_contract as K
import cloud_inputs as A
from cloud_storage import Clock,Archive,create
ACTIVE=None
def kill_owned():
    if ACTIVE is not None:
        try:os.killpg(ACTIVE.pid,signal.SIGKILL)
        except ProcessLookupError:pass
class OwnerFiles:
    def __init__(self,work):self.work=Path(work);self.state=(0,frozenset());self.pins={}
    def put(self,name,raw):
        total,names=self.state
        I.require(name in K.ARTIFACTS and name not in names and type(raw) is bytes and len(raw)<=256<<10
                  and total+len(raw)<=K.OWNER_METADATA_BYTES,"Nonrefunded owner metadata")
        self.state=(total+len(raw),names|{name});p=create(self.work/name,raw,256<<10)
        self.pins[name]={k:p[k] for k in ("bytes","sha256")};return p
    def json(self,name,value):return self.put(name,I.jb(value))

def child(role,source,work,mf,binding_sha,clock,files):
    global ACTIVE
    argv=[sys.executable,"-E","-s","-B","-u",str(source/"CLOUD_ROLE.py"),"--role",role,
          "--source-manifest",mf,"--work",str(work)]
    if binding_sha is not None:argv+=["--binding-sha256",binding_sha]
    env=dict(os.environ);env.update(PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
    started=time.monotonic_ns();buffers={"stdout":bytearray(),"stderr":bytearray()};seen={k:0 for k in buffers}
    complete={k:True for k in buffers};problem=None;proc=None;exit_code=None;reaped=False;sel=selectors.DefaultSelector()
    try:
        ss={signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM,signal.SIGXFSZ};prior=signal.pthread_sigmask(signal.SIG_BLOCK,ss)
        def restore_child_mask():signal.pthread_sigmask(signal.SIG_SETMASK,prior)
        try:
            proc=subprocess.Popen(argv,cwd=work,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                  start_new_session=True,close_fds=True,preexec_fn=restore_child_mask)
            ACTIVE=proc
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,prior)
        for label,stream in (("stdout",proc.stdout),("stderr",proc.stderr)):
            os.set_blocking(stream.fileno(),False);sel.register(stream,selectors.EVENT_READ,label)
        end=min(started+180*10**9,clock.absolute);drain_started=None
        while sel.get_map():
            now=time.monotonic_ns()
            if now>=end and drain_started is None:
                problem="Child external deadline";kill_owned();drain_started=now
            if drain_started is not None and now-drain_started>5*10**9:
                problem=problem or "Missing child pipe EOF"
                for key in tuple(sel.get_map().values()):complete[key.data]=False;sel.unregister(key.fileobj);key.fileobj.close()
                break
            for key,_ in sel.select(.1):
                raw=os.read(key.fd,65536)
                if not raw:sel.unregister(key.fileobj);key.fileobj.close();continue
                label=key.data;seen[label]+=len(raw);room=K.LOG_BYTES-len(buffers[label]);buffers[label].extend(raw[:max(0,room)])
                if seen[label]>K.LOG_BYTES:
                    complete[label]=False;problem="Stream cap exceeded; retained prefix only";kill_owned()
                    if drain_started is None:drain_started=time.monotonic_ns()
            if proc.poll() is not None and drain_started is None:drain_started=time.monotonic_ns()
        exit_code=proc.wait(timeout=5);ACTIVE=None;reaped=True
    except BaseException as exc:
        clock.close();problem=type(exc).__name__+": "+str(exc);kill_owned()
        if proc is not None:
            try:exit_code=proc.wait(timeout=5);reaped=True;ACTIVE=None
            except BaseException:pass
        for k in complete:complete[k]=False
    finally:
        sel.close()
        if proc is not None:
            for stream in (proc.stdout,proc.stderr):
                if stream is not None and not stream.closed:stream.close()
        streams={}
        for label,buf in buffers.items():
            raw=bytes(buf);p=create(work/f"{role}.{label}.log",raw,K.LOG_BYTES)
            streams[label]=dict(bytes=len(raw),sha256=p["sha256"],seen=seen[label],stored=len(raw),complete=complete[label])
        life=dict(schema=K.PROFILE+".owned-child",role=role,argv=argv,cwd=str(work),pid=None if proc is None else proc.pid,
            started_ns=started,ended_ns=time.monotonic_ns(),exit_code=exit_code,owned_process_reaped=reaped,retry_count=0,streams=streams,
            complete_streams=all(complete.values()) and all(seen[k]==len(buffers[k]) for k in buffers),error=problem,
            external_work_seconds=180,postkill_seconds=5,child_limits=K.CHILD_LIMITS[role],scheduler_proof_claimed=False)
        files.json(f"{role}.lifecycle.json",life)
    I.require(problem is None and reaped and type(exit_code) is int and exit_code==0 and life["complete_streams"] is True,
              "Child not qualified; originals preserved; no retry")
    return life

def role_gate(work,role,mf,plan_pin,life):
    a=Archive(work,role,current_originals=True)
    try:
        I.require(a.m["source_manifest_sha256"]==mf and I.exact(a.m["root_plan"],plan_pin),"Role source/plan")
        req=I.parse(a.bodies["REQUEST.json"]);pr=I.parse(a.bodies["PROCESS.json"])
        I.require(req["role"]==role and type(req["pid"]) is int and req["pid"]==life["pid"]
                  and I.exact(life["argv"][1:],["-E","-s","-B","-u"]+req["argv"]) and life["argv"][0]==req["executable"],"Owned invocation")
        I.require(pr["passed"] is True and type(pr["exit_code"]) is int and pr["exit_code"]==0
                  and I.exact(pr["clock"]["limits"],K.CHILD_LIMITS[role]),"Actual role terminal/resource")
        result=I.parse(a.bodies["RESULT.json"])
        ok=result.get("observations_complete") is True if role=="producer" else result.get("passed") is True
        I.require(ok,"Actual successful result")
        return dict(manifest={k:a.manifest_meta[k] for k in ("bytes","sha256")},logical=a.m["logical"],result=a.m["result"],member_count=len(a.bodies))
    finally:a.close()

def run(started,entry_path,entry_raw,entry_meta):
    clock=Clock(K.OWNER_LIMITS,kill_owned);clock.started=started;clock.absolute=started+560*10**9;clock.state=(False,clock.absolute)
    files=None;work=Path.cwd();before=None;inputs_before=None;plan=None;roles={};passed=False;error=None
    try:
        clock.setup();source=work/"source_package";files=OwnerFiles(work)
        root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]);inputs_before=A.snapshot_inputs(root)
        source_zip=I.read(root/"CARRIER_SOURCE.zip",K.SOURCE_CAP)[0];plan_raw=I.read(root/"ROOT_PLAN.json",64<<10)[0]
        plan=A.checked_plan(plan_raw,source_zip,entry_raw);mf=plan["source_manifest_sha256"]
        before=I.source_snapshot(source,mf);I.require(I.read(source/"COLAB_ENTRY.py",K.SOURCE_CAP)[0]==entry_raw,"Actual entry/source")
        platform,_,_=A.platform_binding(work,inputs_before,entry_raw)
        files.put("ROOT_PLAN.original.json",plan_raw)
        files.json("OWNER_STARTED.json",dict(schema=K.PROFILE+".owner-start",task=K.TASK,source_manifest_sha256=mf,
            source=before,inputs=inputs_before,entry=entry_meta,platform=platform,root_plan=I.pin(plan_raw),
            start_ns=started,owner_limits=K.OWNER_LIMITS,planned_roles=list(K.ROLE_NAMES),future_actual=None))
        lp=child("producer",source,work,mf,None,clock,files);gp=role_gate(work,"producer",mf,I.pin(plan_raw),lp);roles["producer"]=gp
        binding=dict(schema=K.PROFILE+".mechanical-binding",source_manifest_sha256=mf,root_plan=I.pin(plan_raw),
            producer_manifest=gp["manifest"],producer_lifecycle=files.pins["producer.lifecycle.json"],platform=platform,
            rule_preapproved=True,future_root_observation_claimed=False,
            rule="Only reaped exit0/full-stream producer and complete same-source archive may start the separate saved process.")
        bp=files.json("MECHANICAL_BINDING.json",binding)
        lr=child("reader",source,work,mf,bp["sha256"],clock,files);gr=role_gate(work,"reader",mf,I.pin(plan_raw),lr);roles["reader"]=gr
        I.require(lp["pid"]!=lr["pid"],"Distinct fresh process identities");passed=True
    except BaseException as exc:
        clock.close();kill_owned();error=dict(type=type(exc).__name__,message=str(exc)[:4096],traceback=traceback.format_exc()[-32768:])
        sys.stderr.write(traceback.format_exc());sys.stderr.flush()
    finally:
        clock.close();kill_owned()
        if files is not None:
            try:
                after=I.source_snapshot(work/"source_package",plan["source_manifest_sha256"]) if plan is not None else None
                inp_after=A.snapshot_inputs(Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]));own_after,om=I.read(entry_path,K.SOURCE_CAP)
                stable=I.exact(before,after) and I.exact(inputs_before,inp_after) and own_after==entry_raw and I.exact(om,entry_meta)
                files.json("OWNER_SOURCE_BEFORE_AFTER.json",dict(before=before,after=after,inputs_before=inputs_before,inputs_after=inp_after,
                    entry_before=entry_meta,entry_after=om,all_equal=stable));I.require(stable,"Complete owner source/input stability")
            except BaseException as exc:
                passed=False
                if error is None:error=dict(type=type(exc).__name__,message=str(exc)[:4096],traceback=traceback.format_exc()[-32768:])
            try:
                files.json("OWNER_FAILURE.json",dict(failure=error,passed=passed))
                for n in K.ARTIFACTS:
                    if n=="OWNER_FINAL.json" or (work/n).exists():continue
                    if n.endswith(".manifest.json"):files.json(n,dict(schema=K.PROFILE+".incomplete-role",passed=False,reason="not_completed_or_not_started"))
                    elif n.endswith(".lifecycle.json"):files.json(n,dict(schema=K.PROFILE+".not-started",executed=False))
                    elif n=="MECHANICAL_BINDING.json":files.json(n,dict(schema=K.PROFILE+".not-bound",reader_admitted=False))
                    else:create(work/n,b"",K.PART_BYTES if ".part" in n else K.LOG_BYTES)
                pins={}
                for n in K.ARTIFACTS:
                    if n=="OWNER_FINAL.json":continue
                    _,p=I.read(work/n,K.PART_BYTES);pins[n]={k:p[k] for k in ("bytes","sha256")}
                I.require(sum(p["bytes"] for p in pins.values())<=40<<20,"Complete artifact total")
                final=dict(schema=K.PROFILE+".owner-final",task=K.TASK,passed=passed,roles=roles,error=error,
                    source_manifest_sha256=None if plan is None else plan["source_manifest_sha256"],clock=clock.record(),artifacts=pins,
                    root_actual_admission=None,owned_runtime_release_admission=None,scheduler_admission=None,
                    model_reexecution_in_owner=False,cloud_versions_not_rog_versions=True,
                    two_roles_rule="preauthorized mechanical binding; no future root observation")
                files.json("OWNER_FINAL.json",final)
                sys.stdout.write(I.jb(dict(schema=K.PROFILE+".terminal",passed=passed,final=files.pins["OWNER_FINAL.json"])).decode());sys.stdout.flush()
            except BaseException:
                passed=False;sys.stderr.write(traceback.format_exc());sys.stderr.flush()
    return 0 if passed else 1

