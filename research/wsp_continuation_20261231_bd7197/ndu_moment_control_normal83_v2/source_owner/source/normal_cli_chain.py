"""Root-only public normal CLI transport. No local 83-case execution."""
import time
T0 = time.monotonic()
SUCCESS_DEADLINE = T0 + 600
HARD_DEADLINE = T0 + 605
import os, resource, signal, sys
def stop(signum, frame):
    raise TimeoutError("Normal CLI chain deadline or termination")
def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    hard = hard if b == resource.RLIM_INFINITY else min(b, hard)
    soft = soft if a == resource.RLIM_INFINITY else min(a, soft)
    resource.setrlimit(kind, (min(soft, hard), hard))
for sig in (signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM):
    signal.signal(sig, stop)
lower(resource.RLIMIT_CPU, 60, 61)
lower(resource.RLIMIT_AS, 512 << 20, 512 << 20)
lower(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20)
lower(resource.RLIMIT_CORE, 0, 0)
signal.setitimer(signal.ITIMER_REAL, max(.001, SUCCESS_DEADLINE-time.monotonic()))
sys.dont_write_bytecode = True
import hashlib, io, json, re, stat, subprocess, zipfile
from pathlib import Path
RUN = "wsp-bd719729-ndu83-public90-tomas-v2"
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ndu83-public90-bd719729-v2")
OUT = ROOT/"normal_cli_once"
CLI = "/home/qian-qi/.local/bin/hepta-compute"
CACHE = Path("/home/qian-qi/.local/state/hepta-compute/jobs")
LOG_LIMIT = 1 << 20
ARTIFACTS = ["NDU83_RAW_CUSTODY.zip","NDU83_TRANSPORT_SUMMARY.json"]
PROFILE = {"schema":"hepta-colab-resource-v2","name":"public-ml-600s-work1g-art32m-v1","limits":{"max_wall_seconds":600,"max_artifact_bytes":33554432,"max_output_bytes":8388608,"max_work_file_bytes":1073741824},"sha256":"ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc"}
ROUTE = {"wrapper":{"path":"/home/qian-qi/.local/bin/hepta-compute","bytes":470,"sha256":"26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8"},"bootstrap":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py","bytes":4618,"sha256":"da2aa3d65a4c3c34670bb8e4eb13b42923549e913d301e08a008f91e5eba27f0"},"hepta_compute_base.py":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/hepta_compute_base.py","bytes":144607,"sha256":"63ec061e19a68196d5fa691f6f81b85565a27551aaf1a5bf987bacc4e8da902f"},"hepta_compute_adoption.py":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/hepta_compute_adoption.py","bytes":27808,"sha256":"577806530f4428a47b3fd2e6349cbfc2584a4951ec94e4228d194c260e15de2d"},"runtime-files.json":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/runtime-files.json","bytes":2488,"sha256":"21d2c184032ea4965f89985304641ca4000d762bbed182b12fcd11e6ffdda2b5"},"resource_profiles.py":{"path":"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/resource_profiles.py","bytes":14926,"sha256":"c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa"},"colab_account_front":{"path":"/home/qian-qi/.local/bin/hepta-colab-account","bytes":1033,"sha256":"a8992a1de86a90fd5d19f1eb78f6113a23044b92d30fbaf61851ba132cba75eb"},"artifact_scoped_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-artifact-bytes-h8-282018-v2/scoped_artifact_dispatcher.py","bytes":12776,"sha256":"f8f013fa98293961d15dc20fbd9793f8b1dce0922a4bf621b1ebfc7746466a85"},"cpu600_r14_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-family-pon1098-r14-v1/scoped_cpu600_dispatcher.py","bytes":13271,"sha256":"a1c2bbda8bfd1cb78d8d4edb56aef3da4da006bd3b6a5850dc3cd49a56249a4d"},"retained_science_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-science-dispatch-daaea271-v1/release_dispatcher.py","bytes":37996,"sha256":"daaea271e589e639b8cd914773429e1733fac7aa3b5d243b93fab7ca21b7606e"},"cpu600_unit_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-family-pon1098-unit01-v1/scoped_cpu600_dispatcher.py","bytes":13271,"sha256":"31a292fb1001741fcec9a6cc539470958ed1d78ce4a1881ef004c4280fa76b91"},"cpu600_family_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-family-r381-v5/scoped_cpu600_dispatcher.py","bytes":13258,"sha256":"f90a3ffc453eceda1a9d6b40d7b7e38e0a99a1263d48a9a31e3da68565a2a822"},"strict_science_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-strict-dispatch-v3/science_dispatcher.py","bytes":9009,"sha256":"44265d1b1e9b71fde299a8da6a5f89fcf0c3b6241b7ae7c6568354f7d74bce04"},"prechild_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-metadata-prechild-a5fbb143-v1/prechild_dispatcher.py","bytes":8439,"sha256":"b83f593f534dec2873871cdc57b60e344c1536bc8ab004eef46d2b83029c379d"},"wire_science_dispatcher":{"path":"/home/qian-qi/.hepta-colab-releases/scoped-cpu600-wire-dispatch-v2/science_dispatcher.py","bytes":8755,"sha256":"5f70b04f3a5f496878cff28299e7c777e5c10323fad2341075526ebfc3f648fe"},"connection_dispatcher_r2":{"path":"/home/qian-qi/.hepta-colab-releases/fixed-connection-observation-wire-r2/connection_dispatcher.py","bytes":3565,"sha256":"75e2cc98905811e23f57eba258225ca90126a3449c85160fd4d85b47017c55aa"},"connection_dispatcher_r1":{"path":"/home/qian-qi/.hepta-colab-releases/fixed-connection-observation-wire-r1/connection_dispatcher.py","bytes":3452,"sha256":"b12132742000592ea6c440621db9e98208dcb1dcbdfaff986e727046c9cce407"},"normal_remote_runner":{"path":"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/remote_runner.py","bytes":42920,"sha256":"2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3"},"normal_colab_adapter":{"path":"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/hepta_colab.py","bytes":66082,"sha256":"491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756"},"normal_colab_account_launcher":{"path":"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/account_launcher.py","bytes":10561,"sha256":"6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b"},"colab_release_map":{"path":"/home/qian-qi/.config/hepta-colab/release-map.json","bytes":33181,"sha256":"16a018d9d102060a60e89f18d3b68315778d1d86cca9d40d9bee7176b0cab9d9"},"colab_scoped_new_science_map":{"path":"/home/qian-qi/.config/hepta-colab/scoped-new-science.json","bytes":37242,"sha256":"6a12af020a6abbcc2380cfc33fd1c0c4137db5fccdae0ba1c7194ddc9236c967"}}
COUNTS = {"cli_popen_attempts":0,"cli_popen_created":0,"cli_reaped":0,"cli_terminal_observed":0,
 "group_cleanup_attempts":0,"group_cleanup_completed":0,"plan_attempts":0,"execute_attempts":0,
 "inspect_attempts":0,"collect_attempts":0,"local_83_imports":0,"local_math_cases":0,
 "local_RNG_calls":0,"automatic_retries":0}
RECEIPTS=[]
def need(ok, message):
    if not ok:
        raise ValueError(message)
def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
def desc(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
def unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "Duplicate JSON key")
            result[key] = value
        return result
    def bad(value):
        raise ValueError("Nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)
def check_time():
    need(time.monotonic() < SUCCESS_DEADLINE, "Normal chain success deadline")
def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
def create(path, raw):
    need(len(raw) <= 8 << 20, "Bounded output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            need(stream.write(raw) == len(raw), "Complete write")
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    fsync_dir(Path(path).parent)
def read(path, maximum=4 << 20, expected=None, private=False):
    p = Path(path)
    need(p.is_absolute() and ".." not in p.parts, "Absolute path")
    for ancestor in (p, *p.parents):
        need(not ancestor.is_symlink(), "No path symlink")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= maximum,
             "Bounded regular single-link file")
        if private:
            need(a.st_uid == os.geteuid() and not a.st_mode & 0o077, "Owner-private file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum+1)
        z = os.fstat(fd)
        n = p.lstat()
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
        need(all(getattr(a,k) == getattr(z,k) == getattr(n,k) for k in keys) and len(raw) == a.st_size,
             "Stable complete byte read")
        if expected is not None:
            need(desc(raw) == {k:expected[k] for k in ("bytes", "sha256")}, "Exact byte identity")
        return raw
    finally:
        os.close(fd)
def route_identity():
    return {name:{"path":v["path"], **desc(read(v["path"], 256 << 10, v))}
            for name,v in ROUTE.items()}
def preflight(config):
    need(type(config) is dict and set(config)=={"schema","execution_id","account",
        "control_source_freeze_sha256","source_review_sha256","root_admission_sha256",
        "metadata_result","cloud_entry","normal_chain_source_sha256"},"Exact Root config fields")
    need(config["schema"]=="hepta.ndu83-public90.normal-chain-config.v1" and
         config["execution_id"]==RUN and config["account"]=="tomas","Fixed tomas normal scope")
    for name in ("control_source_freeze_sha256","source_review_sha256","root_admission_sha256",
                 "normal_chain_source_sha256"):
        need(type(config[name]) is str and re.fullmatch("[0-9a-f]{64}",config[name]),"Actual digest "+name)
    need(desc(sys.orig_argv[-1].encode())["sha256"]==config["normal_chain_source_sha256"],
         "Exact -c supervisor text")
    own=read(ROOT/"source/normal_cli_chain.py",128<<10,private=True)
    need(desc(own)["sha256"]==config["normal_chain_source_sha256"],"Frozen chain source")
    fr=read(ROOT/"CONTROL_SOURCE_FREEZE.json",128<<10,private=True)
    need(desc(fr)["sha256"]==config["control_source_freeze_sha256"],"Control freeze")
    freeze=unique(fr);need(freeze["schema"]=="hepta.ndu83-public90.control-freeze.v1","Control schema")
    seen=set()
    for row in freeze["files"]:
        rel=Path(row["path"])
        need(not rel.is_absolute() and ".." not in rel.parts and row["path"] not in seen,
             "Frozen relative unique files")
        seen.add(row["path"]);read(ROOT/rel,2<<20,row,True)
    review_raw=read(ROOT/"CONTROL_SOURCE_REVIEW.json",65536,private=True)
    admission_raw=read(ROOT/"ROOT_TRANSPORT_ADMISSION.json",65536,private=True)
    need(desc(review_raw)["sha256"]==config["source_review_sha256"] and
         desc(admission_raw)["sha256"]==config["root_admission_sha256"],"Exact final authority files")
    review,admission=unique(review_raw),unique(admission_raw)
    need(review.get("schema")=="hepta.ndu83-public90.source-review.v1" and review.get("review_pass") is True
         and review.get("control_source_freeze_sha256")==config["control_source_freeze_sha256"]
         and review.get("normal_cli_chain_sha256")==config["normal_chain_source_sha256"],
         "New normal-chain source review")
    need(admission.get("schema")=="hepta.ndu83-public90.root-admission.v1" and
         admission.get("execution_id")==RUN and admission.get("account")=="tomas" and
         admission.get("normal_execution_admitted") is True and
         admission.get("production_adoption_admitted") is False and admission.get("automatic_retry") is False
         and admission.get("provider_wall_seconds")==90 and admission.get("resource_profile")==PROFILE["name"]
         and admission.get("control_source_freeze_sha256")==config["control_source_freeze_sha256"]
         and admission.get("source_review_sha256")==config["source_review_sha256"],"Root-only actual route admission")
    for field in ("metadata_result","cloud_entry"):
        row=config[field]
        need(type(row) is dict and set(row)=={"path","bytes","sha256"},"Bound actual descriptor "+field)
    need(config["metadata_result"]["path"]==str(ROOT/"METADATA_RESULT.json")
         and config["cloud_entry"]["path"]==str(ROOT/"cloud_entry.py"),"Actual metadata paths")
    meta=unique(read(ROOT/"METADATA_RESULT.json",256<<10,config["metadata_result"],True))
    source_raw=read(ROOT/"cloud_entry.py",262144,config["cloud_entry"],True)
    need(meta.get("schema")=="hepta.ndu83-public90.metadata-result.v1"
         and meta.get("status")=="metadata_completed" and meta.get("execution_id")==RUN
         and meta.get("all_staged_readback_exact") is True and meta.get("math_cases_executed")==0
         and meta.get("CLI_calls")==0 and meta.get("cloud_entry")==config["cloud_entry"]
         and meta.get("control_freeze_sha256")==config["control_source_freeze_sha256"]
         and meta.get("control_review_sha256")==config["source_review_sha256"]
         and meta.get("root_transport_admission_sha256")==config["root_admission_sha256"],
         "Actual successful metadata prerequisite")
    routes=route_identity()
    need(routes==meta["installed_route_before"],"Same installed normal route")
    intent={"source_sha256":desc(source_raw)["sha256"],"timeout":90,"accelerator":"cpu",
       "requested_provider":"colab","requested_account":"tomas","artifacts":ARTIFACTS,
       "kaggle_internet":False,"kaggle_private":True,"colab_resource_profile":PROFILE["name"],
       "colab_resource_contract":PROFILE}
    return meta,intent,routes
def verify_unchanged(config,routes):
    read(ROOT/"cloud_entry.py",262144,config["cloud_entry"],True)
    read(ROOT/"METADATA_RESULT.json",256<<10,config["metadata_result"],True)
    need(route_identity()==routes,"Normal route bytes changed")
    for name,key in (("CONTROL_SOURCE_FREEZE.json","control_source_freeze_sha256"),
                     ("CONTROL_SOURCE_REVIEW.json","source_review_sha256"),
                     ("ROOT_TRANSPORT_ADMISSION.json","root_admission_sha256")):
        need(desc(read(ROOT/name,256<<10,private=True))["sha256"]==config[key],"Preflight bytes changed")
def bound_job(value,intent,planned=None):
    need(type(value) is dict and value.get("ok") is True and type(value.get("result")) is dict,
         "Normal CLI result envelope")
    r=value["result"]
    need(r.get("schema")=="hepta-compute-job-v1" and r.get("request_id")==RUN and
         r.get("provider")=="colab" and r.get("account")=="tomas" and r.get("intent")==intent and
         type(r.get("digest")) is str and re.fullmatch("[0-9a-f]{64}",r["digest"]),
         "Exact public normal intent and account")
    need(r["digest"]==hashlib.sha256(json.dumps(intent,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"Exact canonical intent digest")
    need(r.get("execution_configuration")=={"network":"provider_default","visibility":"authenticated_account_runtime"},
         "Normal account runtime")
    if planned is not None:
        for k in ("digest","account_identity_sha256","source","provider_request_id","provision_key"):
            need(r.get(k)==planned[k],"Unchanged normal identity "+k)
    return r
def planned_job(value,config,intent):
    r=bound_job(value,intent)
    need(r["state"]=="PLANNED" and r.get("effects")=={} and r.get("receipts")=={},"Fresh normal PLANNED")
    ev=r["evaluation"]
    need(ev.get("automatic_account_rotation") is False and type(ev["candidates"]) is list and
         len(ev["candidates"])==1,"Only explicitly selected tomas")
    c=ev["candidates"][0]
    need(c.get("provider")=="colab" and c.get("account")=="tomas" and
         c.get("authenticated") is True and c.get("ready") is True and
         c.get("profile_binding_ready") is True and c.get("active_runtime_count")==0 and
         c.get("blockers")==[] and c.get("allocation_blockers")==[],"Observed fresh account readiness")
    source=Path(r["source"])
    need(source.name=="source.py" and source.parent.parent==CACHE and
         re.fullmatch("[0-9a-f]{64}",source.parent.name),"Normal source cache")
    read(source,262144,config["cloud_entry"],True)
    need(r.get("private_input_manifest") is None,"Pure public source, no private input route")
    return r
def release_confirmed(r):
    release=(r.get("receipts") or {}).get("release") or {}
    effect=(r.get("effects") or {}).get("release") or {}
    # Actual installed normal route: finish_collection does not set outcome.resource_released.
    return (r.get("state")=="COLLECTED" and release.get("key")==r.get("provision_key") and
        release.get("phase")=="released" and effect.get("status")=="confirmed" and
        release.get("owned_runtime") is True and release.get("owned_kernel") is True)
def verify_collected_raw(r):
    outputs=r.get("outputs") or {}
    root=Path(r["source"]).parent/"outputs"
    need(outputs.get("directory")==str(root),"Ordinary retained outputs root")
    files=outputs.get("files")
    need(type(files) is list and len(files)==2 and {x.get("name") for x in files}==set(ARTIFACTS),
         "Both raw custody and summary retained")
    total=0;raws={}
    for x in files:
        need(x["path"]==str(root/"artifacts"/x["name"]),"Exact ordinary artifact path")
        need(type(x["bytes"]) is int and 0<=x["bytes"]<=32<<20,"Per-artifact public32M limit")
        maximum=(31<<20) if x["name"].endswith(".zip") else (1<<20)
        raw=read(x["path"],maximum,x,True);total+=len(raw);raws[x["name"]]=raw
    need(total<=32<<20,"Combined collector32M limit")
    summary=unique(raws["NDU83_TRANSPORT_SUMMARY.json"])
    need(summary.get("schema")=="hepta.ndu83-public90.transport-summary.v1"
         and summary.get("execution_id")==RUN and summary.get("complete_raw_custody_pass") is True
         and summary.get("raw_archive")==desc(raws["NDU83_RAW_CUSTODY.zip"]),
         "Complete raw collector prerequisite")
    with zipfile.ZipFile(io.BytesIO(raws["NDU83_RAW_CUSTODY.zip"])) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        need(len(infos)<=97 and sum(x.file_size for x in infos)<=31<<20 and
             all(x.compress_type==zipfile.ZIP_STORED and x.file_size==x.compress_size and
                 stat.S_ISREG(x.external_attr>>16) for x in infos),"Bound exact stored raw members")
        need(len(names)==len(set(names)) and z.testzip() is None,"Raw archive namespace and CRC")
        index=unique(z.read("RAW_CUSTODY_INDEX.json"))
        rows=index["all_case_files"]
        need(index.get("execution_id")==RUN and index.get("all_present_actual_files_included") is True
             and index.get("missing_originals_are_not_recreated") is True
             and {x["path"] for x in rows}|{"RAW_CUSTODY_INDEX.json"}==set(names),"Full raw index")
        for x in rows:
            rel=Path(x["path"])
            need(not rel.is_absolute() and ".." not in rel.parts,"Raw member relative path")
            need(desc(z.read(x["path"]))=={k:x[k] for k in ("bytes","sha256")},"All saved bytes verified")
        need(summary["raw_member_count"]==len(rows),"Complete member count")
    return {"summary":summary,"raw_archive":desc(raws["NDU83_RAW_CUSTODY.zip"]),
            "collected_total_bytes":total,"full_raw_archive_verified":True}
def observation(r):
    out=r.get("outcome") or {};release=(r.get("receipts") or {}).get("release") or {}
    return {"state":r.get("state"),"digest":r.get("digest"),"account":r.get("account"),
       "compute_succeeded":out.get("compute_succeeded"),
       "provider_terminal_state":out.get("provider_terminal_state"),
       "release_phase":release.get("phase"),"release_same_key":release.get("key")==r.get("provision_key"),
       "release_effect_status":((r.get("effects") or {}).get("release") or {}).get("status"),
       "owned_runtime":release.get("owned_runtime"),"owned_kernel":release.get("owned_kernel"),
       "normal_release_confirmed":release_confirmed(r)}
def run_cli(name, argv, seconds, latest_start=None):
    need(name in ("plan","execute","inspect","collect") and COUNTS[name+"_attempts"] == 0,
         "At most one CLI attempt per step")
    check_time()
    phase_started = time.monotonic()
    phase_deadline = min(phase_started+seconds, SUCCESS_DEADLINE)
    record = {"step":name, "argv":argv, "started_monotonic":phase_started,
              "phase_deadline_monotonic":phase_deadline, "popen_created":False,
              "terminal_observed":False, "reaped":False, "exit_code":None,
              "cleanup_completed":False, "automatic_retry":False}
    RECEIPTS.append(record)
    signal.setitimer(signal.ITIMER_REAL, max(.001, phase_deadline-time.monotonic()))
    create(OUT/(name+".INTENT.json"), wire(record))
    files = []
    process = None
    caught = None
    wait_result = None
    cleanup_deadline = None
    try:
        for suffix in ("stdout","stderr"):
            fd = os.open(OUT/(name+"."+suffix), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            files.append(os.fdopen(fd, "wb", buffering=0))
        need(time.monotonic() < phase_deadline, "Phase prelaunch deadline")
        if latest_start is not None:
            need(time.monotonic() < latest_start, "Plan-to-execute dispatch gap exceeded; no replay")
        COUNTS[name+"_attempts"] += 1
        COUNTS["cli_popen_attempts"] += 1
        record["popen_attempt_monotonic"] = time.monotonic()
        spawn_signals = {signal.SIGALRM, signal.SIGTERM, signal.SIGXCPU}
        spawn_mask = signal.pthread_sigmask(signal.SIG_BLOCK, spawn_signals)
        try:
            need(not spawn_mask.intersection(spawn_signals), "Original deadline signals must be unblocked")
            def child_restore_mask():
                signal.pthread_sigmask(signal.SIG_SETMASK, spawn_mask)
            process = subprocess.Popen([CLI, *argv], cwd="/home/qian-qi", stdin=subprocess.DEVNULL,
                stdout=files[0], stderr=files[1], shell=False, close_fds=True, start_new_session=True,
                preexec_fn=child_restore_mask)
            COUNTS["cli_popen_created"] += 1
            record.update({"popen_created":True, "pid":process.pid, "pgid":process.pid,
                           "spawn_signal_mask_window_closed":True,
                           "child_restores_original_signal_mask":True})
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, spawn_mask)
        create(OUT/(name+".STARTED.json"), wire(record))
        while True:
            now = time.monotonic()
            need(now < phase_deadline, "CLI phase deadline")
            need(all(os.fstat(f.fileno()).st_size <= LOG_LIMIT for f in files), "CLI log cap")
            observed = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            if observed is not None:
                at = time.monotonic()
                need(at < phase_deadline, "First terminal observation after deadline")
                record.update({"terminal_observed":True, "terminal_observed_monotonic":at,
                               "terminal_code":observed.si_code, "terminal_status":observed.si_status})
                COUNTS["cli_terminal_observed"] += 1
                break
            time.sleep(min(.05, max(.001, phase_deadline-time.monotonic())))
    except BaseException as exc:
        caught = exc
        record["error_type"] = type(exc).__name__
        record["error"] = str(exc)[:1024]
    finally:
        if process is not None:
            cleanup_deadline = min(HARD_DEADLINE, time.monotonic()+5)
            record["cleanup_deadline_monotonic"] = cleanup_deadline
            blocked = {signal.SIGALRM, signal.SIGTERM, signal.SIGXCPU}
            previous = signal.pthread_sigmask(signal.SIG_BLOCK, blocked)
            try:
                COUNTS["group_cleanup_attempts"] += 1
                record["group_cleanup_attempted"] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    record["group_kill_signal_sent"] = True
                except ProcessLookupError:
                    record["group_already_absent"] = True
                record["cleanup_completed"] = True
                COUNTS["group_cleanup_completed"] += 1
                while time.monotonic() < cleanup_deadline:
                    ended = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                    if ended is not None:
                        pid, status, usage = os.wait4(process.pid, os.WNOHANG)
                        need(pid == process.pid, "Owned child reaped once")
                        code = os.waitstatus_to_exitcode(status)
                        process.returncode = code
                        COUNTS["cli_reaped"] += 1
                        record.update({"reaped":True, "exit_code":code,
                                       "reaped_cpu_seconds":usage.ru_utime+usage.ru_stime,
                                       "reaped_maxrss_kib":usage.ru_maxrss})
                        break
                    time.sleep(.01)
                need(record["reaped"], "Child not reaped before fixed cleanup deadline")
            except BaseException as exc:
                if caught is None:
                    caught = exc
                record["cleanup_error_type"] = type(exc).__name__
            finally:
                try:
                    signal.pthread_sigmask(signal.SIG_SETMASK, previous)
                except BaseException as exc:
                    if caught is None:
                        caught = exc
        else:
            record["popen_failure_without_handle_historical_effect_unknown"] = COUNTS[name+"_attempts"] > 0
        signal.setitimer(signal.ITIMER_REAL, max(.001, HARD_DEADLINE-time.monotonic()))
        for stream in files:
            try:
                need(os.fstat(stream.fileno()).st_size <= LOG_LIMIT, "Final CLI log cap")
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as exc:
                if caught is None:
                    caught = exc
            finally:
                stream.close()
        fsync_dir(OUT)
        for suffix in ("stdout","stderr"):
            path = OUT/(name+"."+suffix)
            if path.exists():
                record[suffix] = desc(read(path, LOG_LIMIT, private=True))
        record["elapsed_after_log_fsync"] = time.monotonic()-phase_started
        create(OUT/(name+".RETURN.json"), wire(record))
    if caught is not None:
        raise caught
    need(record["terminal_observed"] and record["reaped"] and record["exit_code"] == 0
         and record["cleanup_completed"], "Real zero CLI child plus cleanup required")
    check_time()
    return unique(read(OUT/(name+".stdout"), LOG_LIMIT, private=True)), record
def main():
    owned=False;phase="preflight";config=None
    try:
        raw=sys.stdin.buffer.read((128<<10)+1)
        need(len(raw)<=128<<10,"Root config bound")
        config=unique(raw);metadata,intent,routes=preflight(config)
        need(not OUT.exists() and not OUT.is_symlink(),"New normal chain once-only namespace")
        OUT.mkdir(mode=0o700);owned=True;fsync_dir(ROOT)
        create(OUT/"ROOT_CONFIG.private.json",raw)
        create(OUT/"SUPERVISOR.py",sys.orig_argv[-1].encode())
        create(OUT/"PREFLIGHT.json",wire({"schema":"hepta.ndu83-public90.preflight.v1",
             "execution_id":RUN,"account":"tomas","expected_intent":intent,
             "actual_metadata":config["metadata_result"],"route_identity":routes,
             "local_math_cases":0,"normal_plan_is_not_atomic_allocation":True}))
        phase="plan"
        value,pplan=run_cli("plan",["plan","--request-id",RUN,"--provider","colab","--account","tomas",
            "--accelerator","cpu","--timeout","90","--source",str(ROOT/"cloud_entry.py"),
            "--colab-resource-profile",PROFILE["name"],
            "--artifact","NDU83_RAW_CUSTODY.zip","--artifact","NDU83_TRANSPORT_SUMMARY.json","--json"],90)
        planned=planned_job(value,config,intent)
        verify_unchanged(config,routes)
        latest=pplan["terminal_observed_monotonic"]+5
        need(time.monotonic()<latest,"Five-second plan-execute window")
        phase="execute"
        value,pexecute=run_cli("execute",["execute","--request-id",RUN],300,latest)
        executed=bound_job(value,intent,planned)
        phase="inspect"
        value,pinspect=run_cli("inspect",["inspect","--request-id",RUN],60)
        inspected=bound_job(value,intent,planned)
        phase="collect"
        value,pcollect=run_cli("collect",["collect","--request-id",RUN,"--max-bytes","33554432"],140)
        collected=bound_job(value,intent,planned)
        verify_unchanged(config,routes)
        outcome=collected.get("outcome") or {}
        released=release_confirmed(collected)
        retained=None
        if collected.get("outputs"):
            retained=verify_collected_raw(collected)
        cloud_ok=(retained is not None and retained["summary"].get("status")==
                 "completed_pending_independent_actual_review" and
                 retained["summary"].get("planned_process_exit_code")==0)
        complete=(collected.get("state")=="COLLECTED" and outcome.get("compute_succeeded") is True
                  and outcome.get("provider_terminal_state")=="succeeded" and released and cloud_ok)
        rejected=collected.get("state")=="REJECTED"
        code=0 if complete else 2 if rejected else 3
        status=("normal_collected_pending_independent_math_review" if complete else
                "normal_route_rejected" if rejected else "normal_observed_not_accepted")
        result={"schema":"hepta.ndu83-public90.normal-chain.result.v1","execution_id":RUN,"account":"tomas",
             "status":status,"planned_process_exit_code":code,"counts":COUNTS,"process_receipts":RECEIPTS,
             "steps":[observation(x) for x in (planned,executed,inspected,collected)],
             "source_config":config,"all_route_and_source_postchecks":True,
             "retained_custody":retained,"normal_release_confirmed":released,
             "release_contract_basis":"receipts.release key/phase/ownership and effects.release.status; no invented outcome field",
             "plan_to_execute_dispatch_gap_seconds":pexecute["popen_attempt_monotonic"]-pplan["terminal_observed_monotonic"],
             "automatic_account_rotation":False,"automatic_retry":False,
             "manual_release_or_foreign_runtime_mutation":False,
             "actual_scientific_acceptance_still_requires_independent_review":True,
             "elapsed_before_result_fsync":time.monotonic()-T0}
        check_time();create(OUT/"RESULT.private.json",wire(result));check_time()
        terminal={"schema":"hepta.ndu83-public90.normal-chain.terminal.v1","execution_id":RUN,
            "status":status,"planned_process_exit_code":code,"result":desc(wire(result)),
            "all_four_cli_reaped":COUNTS["cli_reaped"]==4,
            "elapsed_before_terminal_fsync":time.monotonic()-T0,
            "external_H_terminal_required":True,"scientific_review_complete":False}
        create(OUT/"TERMINAL.json",wire(terminal));check_time()
        print(json.dumps({"status":status,"result":desc(wire(result)),"terminal":desc(wire(terminal)),
                          "elapsed_after_fsync":time.monotonic()-T0}),flush=True)
        check_time();return code
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL,max(.001,HARD_DEADLINE-time.monotonic()))
        failure={"schema":"hepta.ndu83-public90.normal-chain.failure.v1","execution_id":RUN,
          "status":"failed_or_unknown_transport","phase":phase,"error_type":type(exc).__name__,
          "message":str(exc)[:2048],"counts":COUNTS,"process_receipts":RECEIPTS,
          "automatic_retry":False,"observe_only_same_normal_request":RUN,
          "remote_effects_not_assumed_zero":True,"elapsed":time.monotonic()-T0}
        if owned and time.monotonic()<HARD_DEADLINE:
            try:create(OUT/"FAILURE.private.json",wire(failure))
            except BaseException:pass
        print(json.dumps({"status":failure["status"],"phase":phase,"error_type":type(exc).__name__}),
              file=sys.stderr,flush=True)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
