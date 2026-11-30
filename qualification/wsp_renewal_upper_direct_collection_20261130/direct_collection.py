"""Bind direct official account/provision/job receipts and all complete files."""
import hashlib
from pathlib import Path
import cloud_collection as C

SOURCE={
 "account_launcher.py":"55a3cc7a5dced8da73b6047b360d0aafe45b3eb4add5784b2191eb54fc6478ce",
 "manage_colab.py":"d3b3c1b2d4c9b97c91fdea34597cf097cad71b353f239071f12f3ca200af2e46",
 "hepta_colab.py":"df65c50a3e34100c4b24225c2687c656a953ff2752da5a1cf4de3508e93d2a2e",
 "remote_runner.py":"e5c1ab1259a466772f91254f4ca2d87323083fab54ade944a795fe4eba73d9a7"}
IDENTITY=("job_id","payload_sha256","endpoint","kernel_id","session_id")


def exact_count(value,want):
    return type(value) is int and value==want


def original(raw,pin,work,budget):
    C.tick(work,budget,"original_direct_receipts_attempted")
    if type(raw) is not bytes or len(raw)>1<<20 or C.pin(raw)!=pin:
        raise ValueError("complete original formal command bytes")
    value=C.decode(raw);C.tick(work,budget,"original_direct_receipts_completed")
    return value


def bind(originals,expected,job,work,budget=lambda:None):
    """No JSON/hash signature assumption; sole owner authenticates original calls."""
    if (expected["source_sha256"]!=SOURCE or expected["resource_admission_sha256"]!=job["header"]["resource_admission_sha256"]
            or set(originals)!={"create","bind","inspect_key","status","release","fetches"}):
        raise ValueError("fixed official direct-account source/receipt closure")
    fixed={k:original(originals[k],expected["receipts"][k],work,budget)
           for k in ("create","bind","inspect_key","status","release")}
    created,bound,inspected,status,released=map(fixed.__getitem__,("create","bind","inspect_key","status","release"))
    key=expected["provision_key"];email=created["account_email"].casefold()
    if (hashlib.sha256(email.encode()).hexdigest()!=expected["account_email_sha256"]
            or any(r["key"]!=key or r["account_email"].casefold()!=email for r in (created,bound,released))
            or any(r["owned_runtime"] is not True or not exact_count(r["runtime_submit_attempts"],1)
                   or r["resource_contract"]!=C.PROFILE or r["actual_spec"]!=dict(variant="DEFAULT",accelerator="NONE",shape="STANDARD")
                   or r["requested_spec"]!=r["actual_spec"] for r in (created,bound,released))
            or created["phase"]!="runtime_ready" or not exact_count(created["kernel_submit_attempts"],0)
            or bound["phase"]!="bound" or bound["owned_kernel"] is not True
            or not exact_count(bound["kernel_submit_attempts"],1)
            or bound["jobs_ledger_initialized_before_kernel"] is not True
            or bound["bound_resource_contract_sha256"]!=C.PROFILE["sha256"]
            or released["phase"]!="released" or not exact_count(released["release_submit_attempts"],1)):
        raise ValueError("original single owned allocation/binding/release")
    if (any(r["endpoint"]!=created["endpoint"] for r in (bound,released))
            or any(released[k]!=bound[k] for k in ("profile_hash","kernel_id","client_session_id","jobs_state_dir"))
            or inspected["idempotency_key"]!=expected["submission_key"]
            or inspected["found"] is not True or inspected["ledger_present"] is not True
            or inspected["profile_hash"]!=bound["profile_hash"]
            or inspected["endpoint"]!=bound["endpoint"] or inspected["kernel_id"]!=bound["kernel_id"]
            or inspected["session_id"]!=bound["client_session_id"]):
        raise ValueError("original provisioning/profile/submission identity")
    request=inspected["request"];seen=inspected["job"]
    if (request["code_sha256"]!=job["code"]["sha256"] or request["runner_sha256"]!=SOURCE["remote_runner.py"]
            or request["runner_matches_current"] is not True or not exact_count(request["wall_seconds"],600)
            or request["artifacts"]!=sorted(C.NAMES)):
        raise ValueError("complete original code/runner/declared output contract")
    for k in IDENTITY+("code_sha256","remote_dir"):
        if type(status[k]) is not str or not status[k] or status[k]!=seen[k]:
            raise ValueError("same original adapter job")
    if (status["code_sha256"]!=job["code"]["sha256"] or status["state"]!="succeeded"
            or not exact_count(status["submit_attempts"],1) or status["cloud_execution_stopped"] is not True
            or status.get("cloud_observation") not in ("fresh","retained")
            or status["endpoint"]!=bound["endpoint"] or status["kernel_id"]!=bound["kernel_id"]
            or status["session_id"]!=bound["client_session_id"]):
        raise ValueError("original succeeded stopped one-submit job")
    receipt=status["cloud_receipt"]
    if (any(receipt[k]!=status[k] for k in IDENTITY)
            or receipt["state"]!="succeeded" or not exact_count(receipt["exit_code"],0)
            or receipt["cloud_execution_stopped"] is not True or receipt["cloud_process_group_alive"] is not False
            or type(receipt["artifact_manifest_size"]) is not int or not 0<receipt["artifact_manifest_size"]<=65536
            or not C.HEX.fullmatch(receipt["artifact_manifest_sha256"])):
        raise ValueError("original complete cloud termination/manifest proof")
    names=set(C.NAMES)|{"stdout","stderr"}
    if set(status["artifacts"])!=names or set(originals["fetches"])!=names or set(expected["fetches"])!=names:
        raise ValueError("all original32 artifacts and two logs")
    fetches={}
    for name in sorted(names):
        entry=status["artifacts"][name]
        suffix="/"+name+".bin" if name in ("stdout","stderr") else "/work/"+name
        if (entry["remote_path"]!=status["remote_dir"]+suffix or type(entry["size"]) is not int
                or not 0<=entry["size"]<=C.PROFILE["limits"]["max_artifact_bytes"]
                or not C.HEX.fullmatch(entry["sha256"])):raise ValueError("original job-owned output entry")
        f=original(originals["fetches"][name],expected["fetches"][name],work,budget)
        if (f["job_id"]!=status["job_id"] or f["artifact"]!=name or f["verified"] is not True
                or type(f["size"]) is not int or f["size"]!=entry["size"] or f["sha256"]!=entry["sha256"]):
            raise ValueError("whole original formal fetch identity")
        fetches[name]=f
    C.tick(work,budget,"original_direct_lifecycles_verified")
    return dict(records=fixed,fetches=fetches)


def collect_local(directory,originals,expected,job,consume,work,budget=lambda:None):
    bound=bind(originals,expected,job,work,budget);status=bound["records"]["status"]
    root=Path(directory)
    if not root.is_absolute() or root.is_symlink() or root.resolve()!=root:
        raise ValueError("original retained root")
    pins={};logs={};declared=groups=total=0
    for name in C.NAMES[29:]+C.NAMES[:29]+("stdout","stderr"):
        f=bound["fetches"][name];log=name in ("stdout","stderr")
        path=root/("logs/"+name+".log" if log else "artifacts/"+name)
        if f["path"]!=str(path):raise ValueError("original complete retained path")
        cap=8<<20 if log else (64<<20 if name.endswith(".frames") else (32<<20 if name.endswith(".bin") else 4<<20))
        data=C.read_entry(path,dict(bytes=f["size"],sha256=f["sha256"]),cap,work,budget);total+=len(data)
        if total>512<<20:raise ValueError("fixed whole collection allowance")
        if log:logs[name]=data
        else:
            declared+=len(data);groups+=len(data) if name.endswith(".frames") else 0
            if declared>488<<20 or groups>448<<20:raise ValueError("fixed declared/group capacity")
            C.tick(work,budget,"retained_callbacks_attempted");consume(name,data)
            C.tick(work,budget,"retained_callbacks_completed");pins[name]=C.pin(data)
    stdout=[C.decode(line) for line in logs["stdout"].splitlines() if line]
    exits=[C.decode(line) for line in logs["stderr"].splitlines() if line.startswith(b'{"bootstrap_exit_observed"')]
    if len(stdout)!=1 or len(exits)!=1:raise ValueError("one original body/exit observation")
    body,tail=stdout[0],exits[0]
    if (body["schema"]!="hepta-upper-cloud-body-result-v1" or body["body_completed"] is not True
            or (body["fit"],body["domain"])!=(job["fit"],job["domain"]) or not exact_count(body["complete_worlds"],512)
            or tail["bootstrap_exit_observed"] is not True or tail["error"] is not None
            or C.number(tail["cpu_seconds"])>480 or C.number(tail["wall_seconds"])>540
            or C.number(body["cpu_prefix_seconds"])>tail["cpu_seconds"]
            or C.number(body["wall_prefix_seconds"])>tail["wall_seconds"]):
        raise ValueError("whole original scientific completion and final cost")
    receipt_pins=dict(receipts=expected["receipts"],fetches=expected["fetches"])
    C.tick(work,budget,"complete_direct_collections_verified")
    return dict(schema="hepta-upper-direct-collected-local-v1",record_sha256=C.pin(C.canonical(receipt_pins))["sha256"],
        artifacts=pins,body=body,bootstrap_exit=tail,local_consistency_complete=True,
        original_receipts=receipt_pins,original_provider_authenticity_checked_here=False,
        cloud_observation=status["cloud_observation"],refresh_error=status.get("refresh_error"),
        original_direct_source_sha256=SOURCE,router_executed=False,
        model_calls=0,graph_builds=0,policy_DPs=0,entropy_draws=0,production_adoptions=0)
