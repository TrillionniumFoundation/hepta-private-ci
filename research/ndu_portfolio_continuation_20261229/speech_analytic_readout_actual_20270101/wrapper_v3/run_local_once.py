"""Create-only local invocation of scientific freeze 9915839; no automatic retry."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile

BUNDLE_NAMES = {"run_local_once.py","child_entry.py","local_supervisor.py",
                "runner_common.py","review_result.py","stage_payload.py","LOCAL_PLAN.private.json","INPUT_PINS.json"}
THREAD_ENV = ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","TBB_NUM_THREADS")


def digest(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def strict(raw):
    def pairs(rows):
        out = {}
        for key,value in rows:
            if key in out:
                raise ValueError("duplicate JSON field")
            out[key] = value
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError("nonfinite JSON")))


def bare_read(path,cap=262144):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 1<=path.stat().st_size<=cap:
        raise ValueError("bounded regular wrapper file")
    return path.read_bytes()


def verify_bundle(bundle,expected):
    raw = bare_read(bundle/"LOCAL_WRAPPER_FREEZE.json")
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("external wrapper freeze identity")
    f = strict(raw)
    if (f["schema"]!="hepta.local-readout-wrapper-source.v1"
            or set(f["files"])!=BUNDLE_NAMES
            or f["scientific_source_freeze_sha256"]!="9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474"
            or f["automatic_scientific_retry"] is not False):
        raise ValueError("exact local wrapper contract")
    observed = {}
    for name,pin in sorted(f["files"].items()):
        got = digest(bare_read(bundle/name))
        if got!=pin:
            raise ValueError("wrapper file changed: "+name)
        observed[name] = got
    return observed


def paths_in(directory,expected):
    if directory.resolve()!=directory or directory.is_symlink():
        raise ValueError("absolute non-symlink payload root")
    found = set()
    for p in directory.rglob("*"):
        if p.is_symlink():
            raise ValueError("payload link")
        if p.is_file():
            found.add(str(p.relative_to(directory)))
    if found!=set(expected):
        raise ValueError("exact payload file namespace")
    return {name:digest(bare_read(directory/name,4*1024**2)) for name in sorted(expected)}


def environment(plan):
    expected = plan["environment"]
    if sys.version.split()[0]!=expected["python"]:
        raise ValueError("exact preobserved Python version")
    executable = Path(sys.executable).resolve()
    if executable!=Path(plan["python"]).resolve() or digest(bare_read(executable,32*1024**2))["sha256"]!=plan["python_executable_sha256"]:
        raise ValueError("exact Python executable")
    records = {}
    for name,pin in plan["distribution_records"].items():
        d = importlib.metadata.distribution(name)
        if d.version!=pin["version"]:
            raise ValueError("exact installed distribution: "+name)
        members = [p for p in d.files or [] if len(p.parts)==2 and str(p).endswith(".dist-info/RECORD")]
        if len(members)!=1:
            raise ValueError("one distribution RECORD")
        got = digest(bare_read(d.locate_file(members[0]),4*1024**2))
        if got["sha256"]!=pin["record_sha256"]:
            raise ValueError("preobserved distribution RECORD: "+name)
        records[name] = dict(version=d.version,record=got)
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise ValueError("one available CPU")
    os.sched_setaffinity(0,allowed[:1])
    for name in THREAD_ENV:
        os.environ[name] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ["PYTHONNOUSERSITE"] = "1"
    resource.setrlimit(resource.RLIMIT_AS,(16*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_DATA,(512*1024**2,1024**3))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128*1024**2,)*2)
    current_nice = os.getpriority(os.PRIO_PROCESS,0)
    if current_nice>15:
        raise ValueError("cannot raise lower inherited priority")
    os.nice(15-current_nice)
    return dict(python=sys.version,python_executable=digest(bare_read(executable,32*1024**2)),
        distribution_records=records,affinity=sorted(os.sched_getaffinity(0)),
        address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
        supervisor_data_limit=list(resource.getrlimit(resource.RLIMIT_DATA)),
        nice=os.getpriority(os.PRIO_PROCESS,0),
        torch_imported=False,record_hashes_are_metadata_pins_not_full_installed_file_audit=True,
        cgroup_memory_hard_limit_claimed=False,cgroup_cpu_quota_claimed=False)


def collect_private(root,document,regular,identity):
    """Read only after ECHILD, preserve failures and original artifact bytes."""
    skip = {"PRIVATE_EVIDENCE.zip","PRIVATE_EVIDENCE_MANIFEST.json"}
    rows,total = {},0
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("artifact symlink")
        if not p.is_file() or p.name in skip:
            continue
        name = str(p.relative_to(root))
        body = regular(p,cap=32*1024**2,empty=True)
        rows[name] = identity(body)
        total += len(body)
        if len(rows)>128 or total>96*1024**2:
            raise ValueError("bounded private artifact envelope")
    archive = root/"PRIVATE_EVIDENCE.zip"
    with zipfile.ZipFile(archive,mode="x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
        for name,pin in rows.items():
            info = zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = 0o600<<16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info,regular(root/name,pin,cap=32*1024**2,empty=True))
    with archive.open("rb") as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None or set(z.namelist())!=set(rows):
            raise ValueError("archive CRC or namespace")
        for name,pin in rows.items():
            if identity(z.read(name))!=pin:
                raise ValueError("archive member changed")
    h = hashlib.sha256()
    with archive.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            h.update(block)
    report = dict(schema="hepta.local-readout-private-evidence.v1",
        archive=dict(bytes=archive.stat().st_size,sha256=h.hexdigest()),
        members=rows,original_bytes=total,scientific_quiescent_before_collection=True,
        private_models_and_paths_included=True,public_publish_authorized=False,
        original_inputs_and_scientific_source_payload_excluded=True)
    document(root/"PRIVATE_EVIDENCE_MANIFEST.json",report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("preflight","run"),required=True)
    parser.add_argument("--wrapper-freeze-sha256",required=True)
    args = parser.parse_args()
    bundle = Path(__file__).resolve().parent
    wrapper_before = verify_bundle(bundle,args.wrapper_freeze_sha256)
    plan = strict(bare_read(bundle/"LOCAL_PLAN.private.json"))
    if (plan["schema"]!="hepta.local-readout-plan.v1"
            or plan["automatic_scientific_retry"] is not False
            or plan["replay_prior_cloud_or_h_request"] is not False
            or plan["request_id"]!="ndu-readout9915839-288d085a-local-v1"):
        raise ValueError("new separate local request")
    sys.path.insert(0,str(bundle))
    from runner_common import source_expected,regular,decode,document,identity
    from local_supervisor import supervise
    from review_result import review
    payload,inputs,root = (Path(plan[k]) for k in ("payload","input_root","root"))
    if any(p.resolve()!=p or p.is_symlink() for p in (payload,inputs,root)):
        raise ValueError("absolute distinct local roots")
    if len({payload,inputs,root,bundle})!=4:
        raise ValueError("separate source/input/output/wrapper paths")
    freeze_raw = regular(payload/"SOURCE_FREEZE.json")
    frozen,source_map = source_expected(freeze_raw)
    source_pins = {r["path"]:{k:r[k] for k in ("bytes","sha256")} for r in frozen["files"]}
    sources_before = paths_in(payload/"science_repo",source_pins)
    if sources_before!=source_pins:
        raise ValueError("original 36 scientific source files")
    inputs_decl = decode(regular(bundle/"INPUT_PINS.json"))
    input_pins = inputs_decl["files"]
    if (inputs_decl["schema"]!="hepta.local-exact-readout-input-pins.v1"
            or len(input_pins)!=14 or sum(p["bytes"] for p in input_pins.values())!=3248049):
        raise ValueError("original 14-input contract")
    inputs_before = paths_in(inputs,input_pins)
    if inputs_before!=input_pins:
        raise ValueError("original 14 input identities")
    env = environment(plan)
    preflight = dict(schema="hepta.local-readout-preflight.v1",passed=True,
        request_id=plan["request_id"],source_freeze=identity(freeze_raw),
        source_files=36,source_bytes=227917,input_files=14,input_bytes=3248049,
        wrapper_freeze_sha256=args.wrapper_freeze_sha256,
        environment=env,scientific_runs_started=0,model_forward_calls=0)
    if args.mode=="preflight":
        print(json.dumps(preflight,sort_keys=True,allow_nan=False))
        return 0
    root.mkdir(mode=0o700,parents=False,exist_ok=False)
    marker = dict(
        schema="hepta.local-readout-once-marker.v1",request_id=plan["request_id"],
        created_unix_seconds=time.time(),wrapper_freeze_sha256=args.wrapper_freeze_sha256,
        source_freeze_sha256=identity(freeze_raw)["sha256"],
        automatic_retry_authorized=False,scientific_child_not_yet_dispatched=True)
    document(Path(plan["durable_once_marker"]),marker)
    document(root/"RUN_STARTED.private.json",marker)
    document(root/"PREFLIGHT.private.json",preflight)
    document(root/"IDENTITY_BEFORE.json",dict(sources=sources_before,inputs=inputs_before,wrapper=wrapper_before))
    result,error,supervision,scientific_review = None,None,None,None
    phase = "before_scientific_child"
    quiescent = False
    began = time.monotonic()
    try:
        entry = payload/"science_repo"/frozen["entry"]
        argv = [
            "--repo",str(payload/"science_repo"),"--inputs",str(inputs),
            "--manifest-sha256",input_pins["INPUT_MANIFEST.json"]["sha256"],
            "--source-freeze",str(payload/"SOURCE_FREEZE.json"),
            "--source-freeze-sha256",identity(freeze_raw)["sha256"],
            "--output",str(root/"results"),
            "--expected-python",plan["environment"]["python"],
            "--expected-torch",plan["environment"]["torch"],
            "--expected-numpy",plan["environment"]["numpy"]]
        child_config = dict(schema="hepta.local-readout-child.v1",entry=str(entry),
            scientific_args=argv,cpu=env["affinity"][0],
            resource_receipt=str(root/"CHILD_RESOURCE_BEFORE.private.json"),
            resource_after_receipt=str(root/"CHILD_RESOURCE_AFTER.private.json"))
        child_pin = document(root/"CHILD_COMMAND.private.json",child_config)
        command = dict(schema="hepta.local-rss-supervisor-command.v1",
            argv=[plan["python"],"-I","-B",str(bundle/"child_entry.py"),
                  "--config",str(root/"CHILD_COMMAND.private.json"),
                  "--config-sha256",child_pin["sha256"]],
            stdout=str(root/"SCIENTIFIC.stdout.txt"),stderr=str(root/"SCIENTIFIC.stderr.txt"),
            deadline_seconds=540,rss_threshold_bytes=2*1024**3)
        document(root/"SUPERVISOR_COMMAND.private.json",command)
        phase = "scientific_child_dispatch"
        supervision = supervise(command)
        document(root/"SUPERVISION.private.json",supervision)
        quiescent = supervision["complete_tree_quiescent"] is True
        if not quiescent:
            raise RuntimeError("owned process tree not proved quiescent; artifacts remain unread")
        phase = "quiescent_postcheck"
        after = dict(sources=paths_in(payload/"science_repo",source_pins),
                     inputs=paths_in(inputs,input_pins),
                     wrapper=verify_bundle(bundle,args.wrapper_freeze_sha256))
        document(root/"IDENTITY_AFTER.json",after)
        if after!=dict(sources=sources_before,inputs=inputs_before,wrapper=wrapper_before):
            raise ValueError("source/input/wrapper identity changed")
        if identity(regular(payload/"SOURCE_FREEZE.json"))!=identity(freeze_raw):
            raise ValueError("scientific freeze changed")
        if supervision["passed"] is not True:
            raise RuntimeError("scientific child exit/resource supervision did not pass")
        child_before = decode(regular(root/"CHILD_RESOURCE_BEFORE.private.json"))
        child_after = decode(regular(root/"CHILD_RESOURCE_AFTER.private.json"))
        if (child_before["threads_before_science"]!=1 or child_after["threads_at_exit"]!=1
                or child_before["real_uid"]==0 or child_after["real_uid"]==0
                or child_before["effective_uid"]==0 or child_after["effective_uid"]==0 or int(child_before["effective_capabilities"],16)!=0
                or child_before["no_new_privileges"] is not True
                or child_before["inherited_data_bytes"]!=[512*1024**2,1024**3]):
            raise ValueError("actual unprivileged single-process resource guard")
        for actual in (child_before,child_after):
            if (actual["as_bytes"]!=[16*1024**3]*2 or actual["data_bytes"]!=[1024**3]*2
                    or actual["nproc"]!=[0,0] or actual["affinity"]!=env["affinity"]):
                raise ValueError("actual unchanged child resource limits")
        phase = "result_review"
        scientific_review = review(root/"results",plan["environment"])
        document(root/"RESULT_REVIEW.json",scientific_review)
        phase = "complete"
    except BaseException as exc:
        error = dict(type=type(exc).__name__,message=str(exc)[:1024],
                     traceback=traceback.format_exc()[-16384:])
    finally:
        if supervision is None and phase=="before_scientific_child":
            quiescent = True
        result = dict(schema="hepta.local-analytic-readout-run.v1",
            request_id=plan["request_id"],phase=phase,
            functional_completion=bool(error is None and scientific_review and scientific_review["passed"]),
            complete_tree_quiescent=quiescent,supervision=supervision,
            scientific_review=scientific_review,error=error,
            wrapper_elapsed_seconds=time.monotonic()-began,
            scientific_source_freeze_sha256=identity(freeze_raw)["sha256"],
            wrapper_freeze_sha256=args.wrapper_freeze_sha256,
            source_or_input_modified_by_wrapper=False,
            original_rog_wrapper_modified=False,
            replay_prior_cloud_or_h_request=False,automatic_scientific_retry=False,
            resource_contract="local observed RSS v1, not ROG cgroup",
            production_adoption_authorized=False)
        document(root/"RUN_RECEIPT.private.json",result)
        if quiescent:
            try:
                collect_private(root,document,regular,identity)
            except BaseException as exc:
                document(root/"COLLECTION_FAILURE.private.json",dict(
                    type=type(exc).__name__,message=str(exc)[:1024],
                    all_originals_retained_in_place=True,scientific_retry_performed=False))
                result["collection_failed"] = True
    print(json.dumps({k:result[k] for k in ("request_id","phase","functional_completion","complete_tree_quiescent")}))
    return 0 if result["functional_completion"] and not result.get("collection_failed") else 1


if __name__=="__main__":
    raise SystemExit(main())
