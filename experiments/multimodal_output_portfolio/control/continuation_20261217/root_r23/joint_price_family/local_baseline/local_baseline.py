"""Baseline-only local J1 carrier; science modules are immutable and no network/install occurs."""
import hashlib,json,os,re,stat,sys,time
from pathlib import Path
import resource,signal,subprocess,traceback,gzip,zlib,io,copy
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-baseline-v1")
MAX_INPUT=524288
MAX_FILE=4*1024*1024
LOG_LIMIT=1024*1024
SPOOL_LIMIT=4*1024*1024
WORK_SECONDS,PUBLICATION_SECONDS=90,110
commands=[]
def need(condition, message):
    if not condition:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def expected(row):
    return {key: row[key] for key in ("bytes", "sha256", "git_blob")}

def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()

def remaining():
    left = WORK_SECONDS - (time.monotonic() - START)
    need(left > 0, "fixed total work deadline")
    return left

def file_pin(path, limit=64 * 1024 * 1024):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size <= limit,
         "ordinary bounded file " + str(path))
    digest = hashlib.sha256()
    git_digest = hashlib.sha1(b"blob " + str(before.st_size).encode() + b"\0")
    count = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            count += len(block)
            need(count <= limit, "streamed file bound")
            digest.update(block)
            git_digest.update(block)
    after = path.lstat()
    need(count == before.st_size and
         (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable whole file")
    return {"bytes": count, "sha256": digest.hexdigest(), "git_blob": git_digest.hexdigest()}

def read_regular(path, limit=MAX_FILE):
    before = file_pin(path, limit)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    need(len(raw) <= limit and pin(raw) == before, "complete bounded read")
    return raw

def verify(path, row):
    actual = file_pin(path)
    need(actual == expected(row), "fixed file identity " + str(path))
    return actual

def write_new(path, raw):
    need(ROOT in path.parents and len(raw) <= MAX_FILE, "private bounded output")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read_regular(path) == raw, "whole output readback")
    return {"path": str(path.relative_to(ROOT)), **pin(raw)}

FIXED=json.loads("{\"neural_media_codecs.py\":[11489,\"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36\"],\"neural_media_model.py\":[42699,\"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8\"],\"actual_ndu_assessment.py\":[21617,\"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d\"],\"joint_core.py\":[34123,\"99fc1ebffbebde727a616d3a2a9f48b2209af6cbe0714bf73662d988295f6a4b\"],\"BANK_ORIGINALS.tar.gz\":[1197506,\"dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52\"],\"ENCODER_ACTUAL.json\":[51958,\"66d6c7023862f056758b1f1eabff7d594eabad79cf20dc8cb7515cc80e5e5346\"],\"THETA0.f32\":[3308492,\"677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8\"],\"CURRENT.f32\":[3308492,\"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2\"]}")
CALLER=(29784,"0c9d83017c12894289754ffbadb31c95f39b51f3428e4a6fec7d2ab7ad506548")
SCIENCE_PROJECTION="bb85318813bb2e34bea9c33644b05773fbdc18b9ca11764e84df48f0fb7fc75a"
PROFILE={"wall_seconds":60,"CPU":[45,46],"AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],"NOFILE":[64,64],"CORE":[0,0],"affinity_count":1,"nice_minimum":15}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def compact(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
def parse(raw):
    def unique(rows):
        out={}
        for k,v in rows:
            need(k not in out,"duplicate JSON key");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def outer_check():
    need(time.monotonic()-START<=PUBLICATION_SECONDS,"bounded complete local outer")
def stamp(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_uid,st.st_mode,st.st_nlink)
def strict_read(path,size,digest,private=False):
    outer_check();p=Path(path)
    need(p.is_absolute() and p.resolve()==p and type(size) is int and 0<=size<=64*1024*1024,"ordinary bounded whole source")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==size,"regular singlelink expected bytes")
        if private:need(before.st_uid==os.geteuid() and stat.S_IMODE(before.st_mode)==0o600,"private owner0600")
        chunks=[];total=0
        while True:
            outer_check();part=os.read(fd,min(262144,size+1-total))
            if not part:break
            chunks.append(part);total+=len(part);need(total<=size,"whole source bound")
        body=b"".join(chunks)
        need(total==size and sha(body)==digest and stamp(before)==stamp(os.fstat(fd))==stamp(p.lstat()),"whole stable source SHA")
        return body
    finally:os.close(fd)
def inline(row):
    need(type(row["content"]) is str,"inline UTF8 source")
    body=row["content"].encode("utf-8")
    need(len(body)==row["bytes"] and sha(body)==row["sha256"],"whole inline pin")
    return body
def private_file(path,raw):
    row=write_new(path,raw)
    need(strict_read(path,len(raw),sha(raw),True)==raw,"owned whole private publication")
    return row
def tool_state(path):
    requested = Path(path)
    resolved = requested.resolve(strict=True)
    info = resolved.stat()
    need(stat.S_ISREG(info.st_mode) and os.access(resolved, os.X_OK), "ordinary executable")
    return {"requested": str(requested), "resolved": str(resolved), "mode": stat.S_IMODE(info.st_mode),
            "uid": info.st_uid, "gid": info.st_gid, **file_pin(resolved)}


def child_limits():
    for name,soft,hard in (("RLIMIT_AS",1073741824,1073741824),("RLIMIT_CPU",45,46),("RLIMIT_FSIZE",SPOOL_LIMIT,SPOOL_LIMIT),("RLIMIT_NOFILE",64,64),("RLIMIT_CORE",0,0)):
        index=getattr(resource,name);old_soft,old_hard=resource.getrlimit(index)
        hard=hard if old_hard==resource.RLIM_INFINITY else min(hard,old_hard)
        soft=min(soft,hard)
        if old_soft!=resource.RLIM_INFINITY:soft=min(soft,old_soft)
        resource.setrlimit(index,(soft,hard))
    os.sched_setaffinity(0,{cfg["affinity_cpu"]})
    if os.nice(0)<15:os.nice(15-os.nice(0))

def capture(label, argv, cwd, timeout=30, environment=None):
    remaining()
    started, process, owned = time.monotonic(), None, True
    outpath, errpath = ROOT / (label + ".stdout"), ROOT / (label + ".stderr")
    row = {"label": label, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
           "timed_out": False, "output_limit_exceeded": False, "issue": None, "returncode": None,
           "pid": None, "reaped": False, "group_sigkill_sent": False}
    commands.append(row)
    with outpath.open("xb") as out, errpath.open("xb") as err:
        try:
            process = subprocess.Popen(argv, cwd=cwd, env=os.environ if environment is None else environment,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True, preexec_fn=child_limits)
            row["pid"] = process.pid
            deadline = min(START + WORK_SECONDS, started + timeout)
            while True:
                ended = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if any(os.fstat(stream.fileno()).st_size > LOG_LIMIT for stream in (out, err)):
                    row["output_limit_exceeded"] = True
                    break
                if ended is not None:
                    break
                if time.monotonic() >= deadline:
                    row["timed_out"] = True
                    break
                time.sleep(0.01)
        except ChildProcessError as error:
            owned = False
            row["issue"] = {"type": type(error).__name__, "message": str(error)}
        except Exception as error:
            row["issue"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            if process is not None and owned:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    row["group_sigkill_sent"] = True
                except ProcessLookupError:
                    pass
                row["returncode"] = process.wait(timeout=3)
                row["reaped"] = True
    row["wall_seconds"] = time.monotonic() - started
    row["stdout"] = {"path": outpath.name, **file_pin(outpath, SPOOL_LIMIT)}
    row["stderr"] = {"path": errpath.name, **file_pin(errpath, SPOOL_LIMIT)}
    need(not row["issue"] and not row["timed_out"] and not row["output_limit_exceeded"],
         "complete bounded command " + label)
    remaining()
    return row["returncode"], read_regular(outpath, LOG_LIMIT), read_regular(errpath, LOG_LIMIT)

def own_host_limits():
    lines=Path("/proc/self/cgroup").read_text("ascii").splitlines()
    rows=[x[3:] for x in lines if x.startswith("0::")]
    need(len(rows)==1 and rows[0].startswith("/") and ".." not in Path(rows[0]).parts,"one own cgroup-v2 path")
    group=Path("/sys/fs/cgroup")/rows[0].lstrip("/")
    need(re.fullmatch(r"hepta-runtime-job-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+[.]service",group.name) is not None,"own bounded H job service")
    values={n:(group/n).read_text("ascii").strip() for n in ("cpu.max","memory.max","memory.swap.max","memory.events")}
    quota=values["cpu.max"].split()
    need(len(quota)==2 and all(x.isdecimal() for x in quota) and 0<int(quota[0])<=int(quota[1]),"actual H at most one CPU quota")
    need(values["memory.max"].isdecimal() and 0<int(values["memory.max"])<=536870912,"actual H memory ceiling no more than512MiB")
    need(os.getpriority(os.PRIO_PROCESS,0)>=15,"actual parent nice>=15")
    return {"directory":str(group),"values":values,"read_only":True,"requested_memory_bytes":536870912,"requested_cpu_quota_percent":100}
def receipt_pin(value):
    need(type(value) is dict and type(value.get("bytes")) is int and value["bytes"]>0 and re.fullmatch(r"[0-9a-f]{64}",value.get("sha256","")) is not None,"whole original receipt metadata")
def realpath(value):
    need(type(value) is str and "\n" not in value and "\r" not in value,"path string")
    p=Path(value)
    need(p.is_absolute() and str(p)==value and str(p.resolve(strict=True))==value,"canonical existing absolute path")
    return p
def output_row(path,limit=MAX_FILE):
    body=read_regular(path,limit)
    need(strict_read(path,len(body),sha(body),True)==body,"whole owned output")
    return {"name":path.name,"path":str(path.relative_to(ROOT)),**pin(body),"whole_readback":True},body
def match_runtime(row,runtime):
    return type(row) is dict and all(row.get(k)==runtime[k] for k in ("python","torch","device"))

BOOTSTRAP=(4764,"8be98e54ddc973fe8203d4c6f7e5a0f1a77153621b2e73dd7b7e0581718ed751")
THREADS=("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
def admit_config(raw):
    need(len(sys.argv)==2 and re.fullmatch(r"[0-9a-f]{64}",sys.argv[1]) is not None and sha(raw)==sys.argv[1],"whole externally pinned envelope")
    c=parse(raw)
    need(c["schema"]=="hepta.J1.rog-baseline-envelope.v1" and c["root"]==str(ROOT),"baseline-only local envelope")
    need(set(c)=={"schema","root","owning_task","run_nonce","outer_source","outer_requested","affinity_cpu","python","runtime","backend_receipt","files","caller","bootstrap","registration","declaration"},"exact envelope fields")
    need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{7,127}",c["owning_task"]) is not None and c["owning_task"]!="58791d8a-55ca-4bbc-b6ae-93944afde691","new explicit task identity")
    need(re.fullmatch(r"[0-9a-f]{32,64}",c["run_nonce"]) is not None,"new fixed run nonce")
    need(c["outer_requested"]=={"host":"rog","cpu_quota_percent":100,"memory_max_bytes":536870912,"nice":15,"timeout_seconds":120},"unchanged stricter outer limits")
    need(type(c["affinity_cpu"]) is int and c["affinity_cpu"] in os.sched_getaffinity(0),"one observed permitted CPU")
    need(c["runtime"]==json.loads("{\"python\":\"3.12.3\",\"torch\":\"2.14.1+cpu\",\"device\":\"cpu\"}") and c["python"]==json.loads("{\"requested\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"resolved\":\"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python\",\"bytes\":8020928,\"sha256\":\"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f\"}") and c["affinity_cpu"]==0,"exact actually qualified backend and copied interpreter")
    runtime=c["runtime"]
    need(type(runtime) is dict and set(runtime)=={"python","torch","device"} and runtime["device"]=="cpu" and all(type(runtime[k]) is str and re.fullmatch(r"[A-Za-z0-9.+_-]{1,80}",runtime[k]) for k in ("python","torch")),"observed frozen CPU runtime")
    need(set(c["python"])=={"requested","resolved","bytes","sha256"},"whole interpreter binding")
    receipt_pin(c["python"]);realpath(c["python"]["resolved"])
    need(Path(c["python"]["requested"]).is_absolute(),"absolute requested interpreter")
    args=sys.orig_argv
    need(args.count("-c")==1 and args.index("-c")+1<len(args),"ordinary isolated source carrier")
    source=args[args.index("-c")+1].encode()
    need(len(source)==c["outer_source"]["bytes"] and sha(source)==c["outer_source"]["sha256"],"executed outer whole source")
    need("-I" in args[:args.index("-c")] and "-B" in args[:args.index("-c")],"isolated no-bytecode outer")
    need((len(inline(c["caller"])),c["caller"]["sha256"])==CALLER and (len(inline(c["bootstrap"])),c["bootstrap"]["sha256"])==BOOTSTRAP,"immutable caller and local bootstrap")
    return c,source
def admit_registration(c):
    raw=inline(c["registration"]);r=parse(raw)
    need(len(raw)<=65536 and r["status"]=="SCIENTIFIC_SPEC_FIXED_RUNTIME_FROZEN","explicit frozen registration")
    scientific=copy.deepcopy(r)
    for key in ("provider_binding","execution_transport","fallback_evidence"):scientific.pop(key)
    scientific["status"]="SCIENTIFIC_SPEC_FIXED_RUNTIME_BINDING_PENDING_NOT_DISPATCHABLE"
    need(sha(compact(scientific))==SCIENCE_PROJECTION,"unchanged full scientific registration projection")
    need(sha(compact(r["fallback_evidence"]))=="4a79db12f796903c39ac493acba013b552cf63b621afe2b79714e71c36e1117c","original cloud failure evidence preserved")
    p=r["provider_binding"]
    need(p["provider"]=="local_heptaruntime" and p["host"]=="rog" and p["account"] is None and p["accelerator"]=="cpu" and p["automatic_account_rotation"] is False,"explicit local provider")
    need(p["actual_backend"]==c["runtime"] and p["actual_local_interpreter_identity"]==c["python"],"same frozen actual backend")
    backend=inline(c["backend_receipt"]);need(pin(backend)==json.loads("{\"bytes\":3898,\"sha256\":\"22dea0696185c2df69a9ae893abbabbe2ae0e5f077bad670c5ffce90d76a77a1\",\"git_blob\":\"6bafb11743d2216576a93b53a6736a0044066cc8\"}"),"whole original qualified backend receipt")
    observed=parse(backend)
    need(observed["observation"]["backend_ready"] is True and observed["terminal"]["exit_code"]==0 and observed["terminal"]["output_complete"] is True and match_runtime(observed["observation"],c["runtime"]),"actual successful complete same-limit backend probe")
    need(p["actual_backend_receipt"]==pin(backend),"complete original backend receipt pin")
    t=r["execution_transport"]
    need(t["status"]=="SOURCE_AND_ACTUAL_RUNTIME_FROZEN" and t["outer_source"]==c["outer_source"] and t["child_bootstrap_source"]==pin(inline(c["bootstrap"])) and t["local_verifier_source"]==c["outer_source"],"frozen local source closure")
    return raw,r,backend

def admit_inputs(c,registration_raw):
    files=c["files"]
    need(type(files) is list and len(files)==9 and len({x["name"] for x in files})==9 and {x["name"] for x in files}==set(FIXED)|{"J1_REQUEST.json"},"exact nine baseline inputs")
    bodies={};origins=[]
    restored=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1")
    binaries={"THETA0.f32","CURRENT.f32","BANK_ORIGINALS.tar.gz"}
    for row in files:
        need(type(row["bytes"]) is int and 0<row["bytes"]<=MAX_FILE and re.fullmatch(r"[A-Za-z0-9_.-]+",row["name"]) is not None,"flat bounded private input")
        if row["name"] in FIXED:need((row["bytes"],row["sha256"])==tuple(FIXED[row["name"]]),"fixed full original input")
        if row["name"] in binaries:
            need(set(row)=={"name","bytes","sha256","source_path"} and row["source_path"]==str(restored/row["name"]),"actual new restored original path")
            raw=strict_read(realpath(row["source_path"]),row["bytes"],row["sha256"],True)
            origins.append({"path":row["source_path"],**pin(raw)})
        else:
            need(set(row)=={"name","bytes","sha256","content"},"exact inline row")
            raw=inline(row)
        bodies[row["name"]]=raw
    request=parse(bodies["J1_REQUEST.json"])
    baseline={"schema":"hepta.j1.request.v1","phase":"baseline_train","scale":["1","1"],"price_grid":[["1","1"],["1","2"],["1","4"]],"arm":None,"step":None,"current_sha256":FIXED["CURRENT.f32"][1],"baseline":None,"runtime":c["runtime"],"registration_sha256":sha(registration_raw),"family_id":"J1_joint_positive_coverage_price_family_v1","evaluation_lock":None,"context_index":None,"split":"train","prior_steps":[]}
    need(len(bodies["J1_REQUEST.json"])<=8192 and request==baseline,"one original baseline only, no optimizer or evaluation phase")
    need(sum(map(len,bodies.values()))<=8*1024*1024,"unchanged private aggregate bound")
    declaration_raw=inline(c["declaration"]);manifest=parse(declaration_raw)
    required={"schema":"hepta-private-input-manifest-v1","owning_task":c["owning_task"],"is_private":True,"license_name":"Proprietary","total_bytes":sum(map(len,bodies.values())),"files":[{"name":row["name"],"path":str(ROOT/"inputs"/row["name"]),"bytes":row["bytes"],"sha256":row["sha256"]} for row in files]}
    need(manifest==required,"exact private input declaration")
    return bodies,origins,declaration_raw,manifest

def prepare(c,raw,source,report):
    registration_raw,registration,backend=admit_registration(c)
    bodies,origins,manifest_raw,manifest=admit_inputs(c,registration_raw)
    interpreter=tool_state(c["python"]["requested"])
    need(all(interpreter[k]==v for k,v in c["python"].items()),"actual whole executable matches frozen identity")
    host=own_host_limits()
    need(str(ROOT.parent.resolve(strict=True))==str(ROOT.parent) and not ROOT.exists(),"fresh ordinary root, no prior work reused")
    ROOT.mkdir(mode=0o700)
    report["root_created"]=True
    for name in ("inputs","source","work","tmp"):(ROOT/name).mkdir(mode=0o700)
    saved=[]
    for row in c["files"]:saved.append(private_file(ROOT/"inputs"/row["name"],bodies[row["name"]]))
    source_map={"J1_CALLER.py":inline(c["caller"]),"ROG_CHILD.py":inline(c["bootstrap"]),"ROG_OUTER.py":source,"FAMILY_REGISTRATION.json":registration_raw,"PRIVATE_INPUTS.json":manifest_raw,"BACKEND_RECEIPT.json":backend,"ENVELOPE.json":raw}
    for name,body in source_map.items():saved.append(private_file(ROOT/"source"/name,body))
    compiled=[]
    for name in ("neural_media_codecs.py","neural_media_model.py","actual_ndu_assessment.py","joint_core.py"):
        compile(bodies[name],str(ROOT/"inputs"/name),"exec");compiled.append(name)
    for name in ("J1_CALLER.py","ROG_CHILD.py"):
        compile(source_map[name],str(ROOT/"source"/name),"exec");compiled.append(name)
    identity={"provider":"local_heptaruntime","host":"rog","owning_task":c["owning_task"],"run_nonce":c["run_nonce"],"code_sha256":CALLER[1],"manifest_sha256":sha(manifest_raw),"registration_sha256":sha(registration_raw),"python_executable_sha256":c["python"]["sha256"],"outer_source_sha256":c["outer_source"]["sha256"]}
    attestation={"schema":"hepta-rog-private-input-attestation-v1","identity":identity,"manifest":pin(manifest_raw),"input_root":str(ROOT/"inputs"),"files":manifest["files"],"is_private":True,"license_name":"Proprietary","whole_files_verified":len(bodies),"whole_bytes_verified":manifest["total_bytes"],"mode":"0600","owner_uid":os.geteuid(),"before_science":True,"provider":"local_heptaruntime","host":"rog","cloud_session_claimed":False}
    att_raw=canonical(attestation)
    saved.append(private_file(ROOT/"work"/"hepta-input-attestation.json",att_raw))
    launch={"schema":"hepta-j1-rog-child-launch-v1","identity":identity,"profile":PROFILE,
        "runtime":c["runtime"],"work":str(ROOT/"work"),"input_root":str(ROOT/"inputs"),
        "caller":{"path":str(ROOT/"source"/"J1_CALLER.py"),**pin(source_map["J1_CALLER.py"])},
        "attestation":pin(att_raw),"interpreter":c["python"],"outer_cgroup":host,
        "outer_pid":os.getpid(),"affinity_cpus":[c["affinity_cpu"]],"thread_env":list(THREADS)}
    launch_raw=canonical(launch)
    saved.append(private_file(ROOT/"source"/"CHILD_LAUNCH.json",launch_raw))
    report.update(identity=identity,interpreter_before=interpreter,outer_limits_before=host,
        original_source_inputs=origins,staged_whole_preimages=saved,compiled_without_execution=compiled,
        input_count=9,input_bytes=manifest["total_bytes"],baseline_science_entry_attempts=0,
        backend_evidence=pin(backend),backend_authentication_scope="ROOT-frozen whole actual H receipt plus local observed runtime; no remote provider API call")
    return {"saved":saved,"origins":origins,"interpreter":interpreter,"host":host,"identity":identity,"manifest":manifest,"launch":launch,"launch_pin":pin(launch_raw),"attestation_pin":pin(att_raw)}

def postimages(ctx,report):
    checked=[]
    for row in ctx["saved"]:
        path=ROOT/row["path"];body=strict_read(path,row["bytes"],row["sha256"],True)
        need(pin(body)=={k:row[k] for k in ("bytes","sha256","git_blob")},"unchanged staged whole file")
        checked.append(row)
    for row in ctx["origins"]:strict_read(Path(row["path"]),row["bytes"],row["sha256"],True)
    interpreter=tool_state(cfg["python"]["requested"])
    need(interpreter==ctx["interpreter"],"whole interpreter unchanged")
    host=own_host_limits()
    need(host["directory"]==ctx["host"]["directory"] and all(host["values"][n]==ctx["host"]["values"][n] for n in ("cpu.max","memory.max","memory.swap.max")),"unchanged additional host limits")
    report.update(staged_postimages_whole_equal=True,staged_postimage_count=len(checked),original_source_postimages_whole_equal=True,interpreter_after=interpreter,outer_limits_after=host)
def resource_receipt(ctx,row):
    output,raw=output_row(ROOT/"work"/"hepta-process-resources.json",65536);r=parse(raw)
    need(r["schema"]=="hepta-rog-private-process-resource-v1" and r["identity"]==ctx["identity"],"actual local child resource identity")
    need(r["launch_contract_sha256"]==ctx["launch_pin"]["sha256"] and r["profile_requested"]==PROFILE,"exact launched limits contract")
    need(r["limits_observed"]=={k:PROFILE[k] for k in ("CPU","AS","FSIZE","NOFILE","CORE")},"actual scientific child limits")
    need(r["pid"]==row["pid"]==r["pgid"] and r["ppid"]==os.getpid() and row["reaped"] is True,"captured and reaped same single leader")
    need(r["affinity_cpus"]==[cfg["affinity_cpu"]] and r["nice"]>=15,"actual fixed affinity and nice")
    need(r["python"]==cfg["runtime"]["python"] and r["python_executable_requested"]==cfg["python"]["requested"] and r["python_executable_resolved"]==cfg["python"]["resolved"] and r["python_executable_sha256"]==cfg["python"]["sha256"],"actual same interpreter")
    need(r["thread_environment"]=={k:"1" for k in THREADS},"actual thread environment")
    need(r["outer_cgroup_additional"]==ctx["host"] and r["provider"]=="local_heptaruntime" and r["host"]=="rog" and r["cloud_session_claimed"] is False,"truthful inherited local resource scope")
    return output,r
def gunzip(raw,cap):
    d=zlib.decompressobj(16+zlib.MAX_WBITS);body=d.decompress(raw,cap+1)
    need(len(body)<=cap and d.eof and not d.unused_data and not d.unconsumed_tail,"one whole bounded gzip stream")
    outer_check();return body
def science_canonical(x):return(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
TRAIN_IDS=["P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105"]
ACTUAL_PER_TREE={"initial":1,"policy":9,"pre_flow":36,"post_flow":72,"head":288,"emit":288,"decode":292,"feedback":292}

def verify_science(stdout,stderr,ctx,report):
    need(commands and len(commands)==1 and commands[0]["returncode"]==0 and commands[0]["reaped"],"single successful reaped science child")
    lines=stdout.decode("utf-8","strict").splitlines()
    need(len(lines)==1,"one complete final caller JSON, no truncated or ambiguous output")
    final=parse(lines[0])
    need(final["schema"]=="hepta.j1.private-run.v1" and final["exit_code"]==0 and final["science_completed"] is True and final["status"]=="COHORT_COMPLETE" and final["all_whole_readback"] is True,"full baseline completion marker")
    need({p.name for p in (ROOT/"work").iterdir()}=={"hepta-input-attestation.json","hepta-process-resources.json","J1_BASELINE.json.gz","J1_AUDIT.json.gz","J1_RESULT.json"},"exact baseline output inventory")
    rows={};bodies={}
    for name,cap in (("J1_RESULT.json",1048576),("J1_BASELINE.json.gz",262144),("J1_AUDIT.json.gz",2097152)):
        rows[name],bodies[name]=output_row(ROOT/"work"/name,cap)
    need(len(final["artifacts"])==3 and {x["name"] for x in final["artifacts"]}==set(rows),"whole announced output inventory")
    for claimed in final["artifacts"]:
        got=rows[claimed["name"]]
        need(claimed["whole_readback"] is True and all(claimed[k]==got[k] for k in ("bytes","sha256")),"actual complete output matches caller")
    need(final["result"]==next(x for x in final["artifacts"] if x["name"]=="J1_RESULT.json"),"same final whole result")
    result=parse(bodies["J1_RESULT.json"])
    need(result["schema"]==final["schema"] and result["exit_code"]==0 and result["science_completed"] is True and result["status"]=="COHORT_COMPLETE" and result["phase"]=="baseline_train","nested actual baseline completion")
    need(result["registration_sha256"]==ctx["identity"]["registration_sha256"] and result["family_id"]=="J1_joint_positive_coverage_price_family_v1" and result["current_checkpoint_sha256"]==FIXED["CURRENT.f32"][1] and result["context_ids"]==TRAIN_IDS,"exact initial checkpoint registration and TRAIN cohort")
    need(result["scale"]==["1","1"] and result["price_grid"]==[["1","1"],["1","2"],["1","4"]] and result["new_gradient_calls"]==0 and result["encoder_trained"] is False and result["free_STOP_global_optimum_claimed"] is False,"unchanged scientific scope")
    need(result["method_attempt_counters"]=={"actual":{k:8*v for k,v in ACTUAL_PER_TREE.items()},"proxy":{}},"complete fixed actual call counts with zero proxy")
    need(result["ball_before"]["inside"] is True and result["input_postimages_whole_equal"] is True and result["protocol_attestation_and_resources_untouched"] is True and result["all_listed_artifacts_whole_readback"] is True,"original ball and complete caller readbacks")
    need(match_runtime(result["runtime"],cfg["runtime"]) and result["runtime"]["single_thread"] is True and result["runtime"]["actual_affinity_cpus"]==[cfg["affinity_cpu"]] and result["runtime"]["torch_config_sha256"]=="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc","actual unchanged qualified backend configuration")
    need(type(result["actual_cpu_seconds"]) in (int,float) and 0<=result["actual_cpu_seconds"]<=38 and type(result["actual_wall_seconds"]) in (int,float) and 0<=result["actual_wall_seconds"]<=48,"caller reported science/publication envelope")
    expected_inputs=[{k:x[k] for k in ("name","bytes","sha256")} for x in cfg["files"]]
    need(sorted(result["request_and_source_inputs"],key=lambda x:x["name"])==sorted(expected_inputs,key=lambda x:x["name"]),"all nine original inputs in caller")
    need(result["artifacts"]==[x for x in final["artifacts"] if x["name"]!="J1_RESULT.json"],"nested whole artifacts agree")
    bundle=parse(gunzip(bodies["J1_BASELINE.json.gz"],4194304))
    audit=parse(gunzip(bodies["J1_AUDIT.json.gz"],16777216))
    need(bundle["schema"]=="hepta.j1.baseline.v1" and bundle["checkpoint_sha256"]==FIXED["CURRENT.f32"][1] and bundle["context_ids"]==TRAIN_IDS and bundle["price_scale"]==["1","1"] and bundle["fee_profile"]==[["5","32"],["25","64"],["39","64"]],"whole original baseline transport")
    need(len(bundle["items"])==len(audit["contexts"])==8,"all eight actual contexts retained")
    for video_id,item,tree in zip(TRAIN_IDS,bundle["items"],audit["contexts"]):
        need(item["video_id"]==tree["video_id"]==video_id and item["actual_counters"]==tree["actual_counters"]==ACTUAL_PER_TREE,"same actual ordered context counters")
        need(len(item["nodes"])==len(tree["nodes"])==9 and len(item["leaf_quality"])==len(tree["leaves"])==73 and len(tree["payloads"])==292 and tree["new_encoder_calls"]==0,"full fixed tree and real payload inventory")
    need(bundle["assessment_sha256"]==sha(science_canonical(audit["assessment"]))==result["assessment"]["whole_assessment_sha256"],"whole same baseline assessment")
    family=audit["price_family"]
    need(len(family)==3 and [x["scale"] for x in family]==[["1","1"],["1","2"],["1","4"]],"complete all-price cross-score")
    need(audit["assessment"]["eligible"]==result["logical_eligible"]==result["assessment"]["eligible"],"separate truthful baseline eligibility")
    report.update(science_completed=True,baseline_backend_qualified=True,
        baseline_logical_eligible=result["logical_eligible"],baseline_assessment=result["assessment"],
        price_family_eligibility=[{"scale":x["scale"],"eligible":x["assessment"]["eligible"],"domain_failure_count":len(x["assessment"]["domain_failures"])} for x in family],
        actual_method_attempt_counters=result["method_attempt_counters"],
        completed_contexts=8,completed_logical_model_methods=3248,
        new_encoder_calls=0,new_encoder_VJP_calls=0,new_gradient_calls=0,
        actual_runtime=result["runtime"],caller_reported_cpu_seconds=result["actual_cpu_seconds"],
        caller_reported_wall_seconds=result["actual_wall_seconds"],
        native_full_media_cold_verification_pending=True,
        child_artifacts=[rows[x] for x in ("J1_RESULT.json","J1_BASELINE.json.gz","J1_AUDIT.json.gz")],
        actual_output_scope="Full ordinary bytes read after child leader reap. Source interpreter and private inputs separately re-read; no cold or improvement claim.")
    return final

def run_once(c,ctx,report):
    need(remaining()>=63,"full child wall and reap reserve remains")
    environment={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1","CUDA_VISIBLE_DEVICES":"","TMPDIR":str(ROOT/"tmp"),**{key:"1" for key in THREADS},
        "HEPTA_PRIVATE_INPUT_ROOT":str(ROOT/"inputs"),
        "HEPTA_PRIVATE_INPUT_ATTESTATION":str(ROOT/"work"/"hepta-input-attestation.json"),
        "HEPTA_ROG_LAUNCH_CONTRACT":str(ROOT/"source"/"CHILD_LAUNCH.json")}
    argv=[c["python"]["requested"],"-I","-B",str(ROOT/"source"/"ROG_CHILD.py"),str(ROOT/"source"/"J1_CALLER.py")]
    report["baseline_science_entry_attempts"]=1
    code,stdout,stderr=capture("J1_BASELINE_CHILD",argv,ROOT/"work",60,environment)
    need(code==0,"actual science child exit0 required for completion")
    postimages(ctx,report)
    receipt,resources=resource_receipt(ctx,commands[0])
    report["observed_resource_receipt"]=receipt
    report["observed_resources"]=resources
    report["final_caller_message"]=verify_science(stdout,stderr,ctx,report)
    outer_check()
    report["status"]="BASELINE_COMPLETE_SEPARATE_SCIENTIFIC_ELIGIBILITY"
def retained_outputs(report):
    rows=[];errors=[];total=0
    if commands and commands[0].get("pid") is not None and commands[0].get("reaped") is not True:
        return [],[{"reason":"child leader reap not established; no mutable spool/output is represented as a stable full read"}]
    for relative in ("J1_BASELINE_CHILD.stdout","J1_BASELINE_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/J1_BASELINE.json.gz","work/J1_AUDIT.json.gz","work/J1_RESULT.json"):
        path=ROOT/relative
        if not path.exists():continue
        try:
            row,_=output_row(path,MAX_FILE);total+=row["bytes"]
            need(total<=16*1024*1024,"bounded complete retained output aggregate")
            rows.append(row)
        except Exception as error:errors.append({"path":relative,"type":type(error).__name__,"message":str(error)[:1024]})
    return rows,errors

def publish(report):
    outer_check()
    rows,errors=retained_outputs(report)
    report.update(commands=commands,retained_output_files=rows,retained_output_errors=errors,
        whole_outer_wall_seconds=time.monotonic()-START,whole_outer_cpu_seconds=time.process_time(),
        outer_peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        retry_performed=False,local_only=True,provider="local_heptaruntime",host="rog",
        resource_scope="Inner RLIMIT and60wall preserved; actual additional H512MiB/CPU quota are separate, aggregate outer-plus-child constraints.",
        count_scope="Attempted logical methods; successful complete trees additionally match exact fixed counters. No encoder, gradient or optimizer phase is dispatched by this baseline carrier.",
        unresolved_execution_rule="No replay; ROOT reconciles the original H job and complete source/terminal bytes.")
    if errors:
        report["status"]="OUTPUT_READBACK_INCOMPLETE"
        report["baseline_backend_qualified"]=False
    result=private_file(ROOT/"ROG_RESULT.json",canonical(report))
    manifest={"schema":"hepta-j1-rog-output-manifest-v1","result":result,
        "owning_task":cfg["owning_task"],"run_nonce":cfg["run_nonce"],
        "files":rows,"all_retained_whole_readback":not errors,
        "science_completed":report["science_completed"],
        "baseline_backend_qualified":report["baseline_backend_qualified"],
        "h_terminal_and_ROOT_full_reception_still_required":True}
    manifest_row=private_file(ROOT/"ROG_MANIFEST.json",canonical(manifest))
    outer_check()
    return result,manifest_row
def main():
    global cfg
    os.umask(0o077)
    need(sys.platform=="linux" and os.getuid()==os.geteuid() and os.geteuid()!=0,"ordinary Linux user")
    need(hasattr(os,"WNOWAIT") and signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"exclusive child waiter with default SIGCHLD")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report={"schema":"hepta-j1-rog-local-run-v1","status":"NOT_STARTED","science_completed":False,"baseline_backend_qualified":False,"root_created":False}
    ctx=None;exit_code=1
    try:
        raw=sys.stdin.buffer.read(MAX_INPUT+1)
        need(0<len(raw)<=MAX_INPUT,"complete bounded envelope stdin")
        cfg,source=admit_config(raw)
        report["envelope"]=pin(raw)
        ctx=prepare(cfg,raw,source,report)
        report["status"]="STAGED_AND_COMPILED_NO_SCIENCE_YET"
        run_once(cfg,ctx,report);exit_code=0
    except Exception as error:
        report.update(status="BASELINE_INCOMPLETE",science_completed=False,baseline_backend_qualified=False,
            error_type=type(error).__name__,error=str(error)[:2048],traceback=traceback.format_exc()[-8192:])
        if ctx is not None and (not commands or commands[0].get("reaped") is True):
            try:postimages(ctx,report)
            except Exception as post_error:report["postimage_error"]={"type":type(post_error).__name__,"message":str(post_error)[:1024]}
    if not report["root_created"]:
        print(json.dumps({"schema":report["schema"],"status":"NO_FRESH_LOCAL_ROOT","exit_code":1,"error_type":report.get("error_type"),"error":report.get("error"),"science_completed":False,"retry_performed":False},sort_keys=True),flush=True)
        return 1
    try:
        result,manifest=publish(report)
        if not report["baseline_backend_qualified"]:exit_code=1
        print(json.dumps({"schema":report["schema"],"status":report["status"],"exit_code":exit_code,"science_completed":report["science_completed"],"baseline_backend_qualified":report["baseline_backend_qualified"],"result":result,"manifest":manifest,"whole_output_readback":not report["retained_output_errors"],"h_terminal_and_ROOT_full_reception_still_required":True},sort_keys=True),flush=True)
        outer_check()
    except Exception as error:
        print(json.dumps({"schema":report["schema"],"status":"OUTER_PUBLICATION_INCOMPLETE","exit_code":2,"error_type":type(error).__name__,"error":str(error)[:1024],"retry_performed":False},sort_keys=True),flush=True)
        return 2
    return exit_code
if __name__=="__main__":raise SystemExit(main())
