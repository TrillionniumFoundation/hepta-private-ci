"""One fixed four-OOF output-direction execution; never replay any earlier request."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile

REQUEST = "ndu-oof-output-directions-288d085a-stdlib-v1"
SOURCE_SCHEMA = "hepta.oof-output-direction-execution-source.v1"
PLAN_SCHEMA = "hepta.oof-output-direction-local-plan.v1"
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "TBB_NUM_THREADS")
IO = {"file_reads": 0, "bytes_read": 0, "sha256_bytes": 0, "file_writes": 0, "bytes_written": 0}


def identity(raw):
    IO["sha256_bytes"] += len(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def strict(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = value
        return out
    def no_constant(_):
        raise ValueError("nonfinite JSON")
    def finite_float(value):
        result = float(value)
        if not math.isfinite(result):
            raise ValueError("nonfinite JSON float")
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=no_constant,
                      parse_float=finite_float)


def read(path, cap=4*1024**2, empty=False):
    p = Path(path)
    if not p.is_absolute() or p.resolve() != p or p.is_symlink() or not p.is_file():
        raise ValueError("canonical regular source/evidence file")
    before = p.stat()
    if not (0 if empty else 1) <= before.st_size <= cap:
        raise ValueError("bounded evidence file")
    raw = p.read_bytes()
    after = p.stat()
    IO["file_reads"] += 1; IO["bytes_read"] += len(raw)
    if len(raw) != before.st_size or any(getattr(before,k) != getattr(after,k)
            for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
        raise ValueError("evidence changed during read")
    return raw


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if len(raw) > 32*1024**2:
        raise ValueError("bounded create-only evidence")
    with Path(path).open("xb") as f:
        if f.write(raw) != len(raw):
            raise OSError("short evidence write")
        f.flush(); os.fsync(f.fileno())
    directory_fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    IO["file_writes"] += 1; IO["bytes_written"] += len(raw)
    return identity(raw)


def verify_source(bundle, expected):
    raw = read(bundle/"SOURCE_FREEZE.json", 131072)
    if identity(raw)["sha256"] != expected:
        raise ValueError("external new source identity")
    freeze = strict(raw)
    if (freeze["schema"] != SOURCE_SCHEMA
            or freeze["request_id"] != REQUEST
            or freeze["entry"] != "run_oof_direction.py"
            or freeze["automatic_retry"] is not False
            or freeze["basis_rank8_source_freeze_sha256"] != "e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4"
            or freeze["new_model_calls"] != 0 or freeze["new_ndu_inverse_roots"] != 0):
        raise ValueError("new read-only source contract")
    required = {"run_oof_once.py", "run_oof_direction.py", "alpha_input_binding.py",
                "alpha_child_entry.py", "local_supervisor.py", "INPUT_BINDINGS.json", "RESOURCE_PROTOCOL_ZH.md",
                "stdlib_binary64_profile.py", "oof_input_binding.py", "oof_numeric_profile.py",
                "exact_output_rays.py", "robust_direction_math.py"}
    if not required <= set(freeze["files"]) or not 7 <= len(freeze["files"]) <= 24:
        raise ValueError("complete bounded execution closure")
    observed = {}
    for name, pin in sorted(freeze["files"].items()):
        if (type(name) is not str or Path(name).name != name or name in (".", "..")
                or set(pin) != {"bytes","sha256"} or type(pin["bytes"]) is not int
                or not 0 < pin["bytes"] <= 1024**2):
            raise ValueError("flat bounded frozen source members")
        actual = identity(read(bundle/name, 1024**2))
        if actual != pin:
            raise ValueError("source member identity differs")
        observed[name] = actual
    if {p.name for p in bundle.glob("*.py")} != {n for n in freeze["files"] if n.endswith(".py")}:
        raise ValueError("no extra Python execution modules")
    return freeze, observed, identity(raw)


def environment(plan):
    from stdlib_binary64_profile import EXPECTED_PYTHON, PROFILE
    if sys.version.split()[0] != EXPECTED_PYTHON or plan["environment"] != {
            "python":EXPECTED_PYTHON,"numeric_profile":PROFILE}:
        raise ValueError("exact newly observed stdlib environment")
    executable = Path(sys.executable).resolve()
    if executable != Path(plan["python"]).resolve():
        raise ValueError("same exact interpreter path")
    executable_pin = identity(read(executable, 32*1024**2))
    if executable_pin["sha256"] != plan["python_executable_sha256"]:
        raise ValueError("exact Python binary")
    if "torch" in sys.modules or "numpy" in sys.modules:
        raise ValueError("stdlib-only wrapper")
    status = dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    if os.getuid() == 0 or os.geteuid() == 0 or int(status["CapEff"].strip(),16) != 0:
        raise ValueError("unprivileged resource contract")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise ValueError("available CPU affinity")
    os.sched_setaffinity(0, allowed[:1])
    for key in THREAD_ENV:
        os.environ[key] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ["PYTHONNOUSERSITE"] = "1"
    resource.setrlimit(resource.RLIMIT_AS, (16*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_DATA, (512*1024**2,1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*1024**2,)*2)
    priority = os.getpriority(os.PRIO_PROCESS, 0)
    if priority > 15:
        raise ValueError("cannot raise lower inherited priority")
    os.nice(15-priority)
    return {
        "python":sys.version,"python_executable":executable_pin,"numeric_profile":PROFILE,
        "affinity":sorted(os.sched_getaffinity(0)),
        "as_bytes":list(resource.getrlimit(resource.RLIMIT_AS)),
        "parent_data_bytes":list(resource.getrlimit(resource.RLIMIT_DATA)),
        "real_uid":os.getuid(),"effective_uid":os.geteuid(),"effective_capabilities":status["CapEff"].strip(),
        "numpy_imported":False,"torch_imported":False,
        "original_cache_environment_is_provenance_not_an_import_dependency":True,
        "cgroup_memory_hard_limit_claimed":False,"cgroup_cpu_quota_claimed":False}


def collect(root):
    """No invocation until the dedicated kernel child tree reached ECHILD."""
    rows, total = {}, 0
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("no evidence symlinks")
        if not p.is_file():
            continue
        name = str(p.relative_to(root))
        if name in {"PRIVATE_EVIDENCE.zip","PRIVATE_EVIDENCE_MANIFEST.json"}:
            raise ValueError("collection is not repeatable")
        raw = read(p, 32*1024**2, empty=True)
        rows[name] = identity(raw); total += len(raw)
        if len(rows) > 128 or total > 96*1024**2:
            raise ValueError("bounded private archive")
    archive = root/"PRIVATE_EVIDENCE.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
        for name, pin in rows.items():
            raw = read(root/name, 32*1024**2, empty=True)
            if identity(raw) != pin:
                raise ValueError("evidence changed before archiving")
            info = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
            info.create_system = 3; info.external_attr = 0o600 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, raw)
    with archive.open("rb") as stream:
        os.fsync(stream.fileno())
    IO["file_writes"] += 1; IO["bytes_written"] += archive.stat().st_size
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None or z.namelist() != list(rows):
            raise ValueError("archive CRC and ordered namespace")
        for name, pin in rows.items():
            if identity(z.read(name)) != pin:
                raise ValueError("archived member bytes")
    archive_pin = identity(read(archive, 96*1024**2, empty=False))
    report = {
        "schema":"hepta.oof-output-direction-private-evidence.v1",
        "archive":archive_pin,"members":rows,"original_bytes":total,
        "quiescent_before_collection":True,"input_files_excluded":True,
        "source_files_saved_in_separate_frozen_bundle":True,
        "public_publish_authorized":False,"wrapper_io_at_manifest":dict(IO)}
    write(root/"PRIVATE_EVIDENCE_MANIFEST.json",report)
    return report


def review_result(directory, freeze_sha, bindings_pin):
    raw = read(directory/"RESULT.json", 4*1024**2)
    result = strict(raw)
    if (result["schema"] != "hepta.oof-output-direction-actual.v1"
            or result["source_freeze_sha256"] != freeze_sha
            or result["input_bindings_identity"] != bindings_pin
            or result["functional_completion"] is not True
            or result["inputs_unchanged"] is not True
            or result["production_adoption_authorized"] is not False
            or result["model_calls"] != 0 or result["tanh_calls"] != 0
            or result["fits_or_svd"] != 0 or result["ndu_inverse_roots"] != 0
            or result["weights_written"] != 0
            or result["output_path"] != "alpha_times_stored_post_tanh_output"
            or result["alpha_selected"] is not None or result["lambda_selected"] is not None
            or result["finite_step_selected"] is not False
            or len(result["reports"]) != 4 or len(result["direction_status"]) != 4
            or result["new_OOF_direction_computed"] is not True
            or result["validation_test_numeric_inputs_read"] is not False
            or result["numpy_imported"] is not False or result["torch_imported"] is not False):
        raise ValueError("exact read-only result contract")
    return {"schema":"hepta.oof-output-direction-result-review.v1","passed":True,
            "result":identity(raw),"direction_status":result["direction_status"],
            "scope":"schema/identity/forbidden-work guards; no recomputation of the train algebra",
            "new_train_dot_products":0,"new_model_calls":0,"new_ndu_inverse_roots":0}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode",choices=("preflight","run"),required=True)
    p.add_argument("--source-freeze-sha256",required=True)
    p.add_argument("--plan",required=True); p.add_argument("--plan-sha256",required=True)
    p.add_argument("--preflight-sha256")
    a = p.parse_args()
    bundle = Path(__file__).resolve().parent
    freeze, source_before, freeze_pin = verify_source(bundle, a.source_freeze_sha256)
    plan_raw = read(Path(a.plan),131072)
    if identity(plan_raw)["sha256"] != a.plan_sha256:
        raise ValueError("exact private execution plan")
    plan = strict(plan_raw)
    if (plan["schema"] != PLAN_SCHEMA or plan["request_id"] != REQUEST
            or plan["automatic_retry"] is not False
            or plan["replay_prior_cloud_or_h_request"] is not False
            or plan["source_freeze_sha256"] != a.source_freeze_sha256):
        raise ValueError("new once-only local request")
    sys.path.insert(0, str(bundle))
    from oof_input_binding import Meter, check_bindings, decode_json, exact_read, load_oof, check_unchanged
    from oof_numeric_profile import qualify_oof
    from local_supervisor import supervise
    bindings_raw = read(bundle/"INPUT_BINDINGS.json",131072)
    bindings_pin = identity(bindings_raw)
    bindings = decode_json(bindings_raw); check_bindings(bindings)
    paths = plan["inputs"]
    if set(paths) != set(bindings["inputs"]):
        raise ValueError("eight explicit input mappings")
    input_meter = Meter()
    root, marker_path = Path(plan["root"]), Path(plan["durable_once_marker"])
    persistent = Path(plan["persistent_workspace_root"])
    preflight_path = Path(plan["preflight_receipt"])
    if (persistent != Path("/workspace/scratch/288d085a0982")
            or not bundle.is_relative_to(persistent)
            or not root.is_relative_to(persistent) or not marker_path.is_relative_to(persistent)
            or not preflight_path.is_relative_to(persistent)
            or root.resolve() != root or marker_path.resolve() != marker_path
            or preflight_path.resolve() != preflight_path
            or root.exists() or marker_path.exists()
            or root == bundle or any(root in Path(p).parents for p in paths.values())):
        raise ValueError("fresh durable output and once locations")
    if freeze["execution_environment"] != plan["environment"]:
        raise ValueError("source freeze pins the actual interpreter profile")
    if a.mode == "preflight":
        if a.preflight_sha256 is not None or preflight_path.parent.exists():
            raise ValueError("fresh independent preflight directory")
        preflight_path.parent.mkdir(mode=0o700,parents=False,exist_ok=False)
        parent_fd=os.open(preflight_path.parent.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(parent_fd)
        finally:os.close(parent_fd)
        write(preflight_path.parent/"START.private.json",{
            "schema":"hepta.oof-stdlib-preflight-start.v1","request_id":REQUEST,
            "source_freeze":freeze_pin,"private_plan_sha256":a.plan_sha256,
            "scientific_child_dispatched":False,"once_marker_consumed":False})
        try:
            env = environment(plan)
            bound = load_oof(paths,bindings,input_meter)
            before = {name:identity(raw) for name,raw in bound.input_snapshots}
            numeric = qualify_oof(bindings["parameter_words"],bound)
            inputs_unchanged = check_unchanged(paths,bindings,bound,input_meter)
            if not inputs_unchanged:
                raise ValueError("preflight immutable input snapshots")
            preflight = {
                "schema":"hepta.oof-output-direction-preflight.v1","passed":True,"request_id":REQUEST,
                "source_freeze":freeze_pin,"source_members":len(source_before),
                "input_files":8,"input_payload_bytes":sum(x["bytes"] for x in before.values()),
                "inputs":before,"inputs_unchanged":True,
                "input_bindings_identity":bindings_pin,"environment":env,
                "private_plan_sha256":a.plan_sha256,"numeric_qualification":numeric,
                "input_io":input_meter.snapshot(),"wrapper_io":dict(IO),
                "actual_train_algebra_runs_started":0,"train_dot_products":0,"model_calls":0}
            pin = write(preflight_path,preflight)
            print(json.dumps({"passed":True,"request_id":REQUEST,"preflight":pin,
                              "train_dot_products":0,"model_calls":0},sort_keys=True),flush=True)
            return 0
        except BaseException as exc:
            failure = {
                "schema":"hepta.oof-output-direction-preflight-failure.v1","passed":False,
                "request_id":REQUEST,"source_freeze":freeze_pin,"private_plan_sha256":a.plan_sha256,
                "input_io":input_meter.snapshot(),"scientific_child_dispatched":False,
                "once_marker_consumed":False,"type":type(exc).__name__,
                "message":str(exc)[:1024],"traceback":traceback.format_exc()[-16384:]}
            write(preflight_path.parent/"FAILURE.private.json",failure)
            print(json.dumps({k:failure[k] for k in ("passed","request_id","type","message")}),flush=True)
            return 1
    if a.preflight_sha256 is None:
        raise ValueError("run requires the externally observed preflight digest")
    preflight_raw = read(preflight_path,131072)
    if identity(preflight_raw)["sha256"] != a.preflight_sha256:
        raise ValueError("exact successful preflight receipt")
    preflight = strict(preflight_raw)
    env = environment(plan)
    before = {name:identity(exact_read(paths[name],pin,input_meter))
              for name,pin in sorted(bindings["inputs"].items())}
    if (preflight["schema"]!="hepta.oof-output-direction-preflight.v1"
            or preflight["passed"] is not True or preflight["request_id"]!=REQUEST
            or preflight["source_freeze"]!=freeze_pin
            or preflight["private_plan_sha256"]!=a.plan_sha256
            or preflight["inputs"]!=before or preflight["inputs_unchanged"] is not True
            or preflight["input_bindings_identity"]!=bindings_pin
            or preflight["environment"]!=env
            or preflight["numeric_qualification"]["passed"] is not True
            or preflight["numeric_qualification"]["counters"]["word_comparisons_completed"]!=1048589):
        raise ValueError("preflight must bind this exact source, data, and runtime")
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    marker = {
        "schema":"hepta.oof-output-direction-once-marker.v1","request_id":REQUEST,
        "created_unix_seconds":time.time(),"source_freeze_sha256":a.source_freeze_sha256,
        "private_plan_sha256":a.plan_sha256,"automatic_retry_authorized":False,
        "scientific_child_not_yet_dispatched":True}
    marker["preflight_sha256"] = a.preflight_sha256
    write(marker_path,marker); write(root/"RUN_STARTED.private.json",marker)
    print(json.dumps({"request_id":REQUEST,"phase":"durable_start_before_child",
                      "source_freeze_sha256":a.source_freeze_sha256}),flush=True)
    write(root/"PREFLIGHT.private.json",preflight)
    write(root/"IDENTITY_BEFORE.json",{"source":source_before,"inputs":before,"plan":identity(plan_raw)})
    supervision = error = result_review = None
    quiescent = False; phase = "before_scientific_child"; start = time.monotonic()
    try:
        input_map_pin = write(root/"INPUT_PATHS.private.json",{"schema":"hepta.oof-output-direction-input-map.v1","inputs":paths})
        argv = ["--inputs-map",str(root/"INPUT_PATHS.private.json"),"--inputs-map-sha256",input_map_pin["sha256"],
                "--bindings",str(bundle/"INPUT_BINDINGS.json"),"--bindings-sha256",bindings_pin["sha256"],
                "--source-freeze",str(bundle/"SOURCE_FREEZE.json"),"--source-freeze-sha256",a.source_freeze_sha256,
                "--output",str(root/"results")]
        child_config = {
            "schema":"hepta.local-readonly-algebra-child.v1","entry":str(bundle/freeze["entry"]),
            "scientific_args":argv,"cpu":env["affinity"][0],
            "resource_receipt":str(root/"CHILD_RESOURCE_BEFORE.private.json"),
            "resource_after_receipt":str(root/"CHILD_RESOURCE_AFTER.private.json")}
        child_pin = write(root/"CHILD_COMMAND.private.json",child_config)
        command = {
            "schema":"hepta.local-rss-supervisor-command.v1",
            "argv":[plan["python"],"-I","-S","-B",str(bundle/"alpha_child_entry.py"),
                    "--config",str(root/"CHILD_COMMAND.private.json"),"--config-sha256",child_pin["sha256"]],
            "stdout":str(root/"SCIENCE.stdout.txt"),"stderr":str(root/"SCIENCE.stderr.txt"),
            "deadline_seconds":210,"rss_threshold_bytes":2*1024**3}
        write(root/"SUPERVISOR_COMMAND.private.json",command)
        phase = "scientific_child_dispatch"
        supervision = supervise(command)
        write(root/"SUPERVISION.private.json",supervision)
        quiescent = supervision["complete_tree_quiescent"] is True
        if not quiescent:
            raise RuntimeError("no ECHILD proof; scientific outputs remain unread")
        for log_name in ("SCIENCE.stdout.txt","SCIENCE.stderr.txt"):
            with (root/log_name).open("rb") as log_stream:
                os.fsync(log_stream.fileno())
        phase = "quiescent_postcheck"
        _,source_after,freeze_after = verify_source(bundle,a.source_freeze_sha256)
        after_meter = Meter()
        after = {name:identity(exact_read(paths[name],pin,after_meter))
                 for name,pin in sorted(bindings["inputs"].items())}
        plan_after = identity(read(Path(a.plan),131072))
        write(root/"IDENTITY_AFTER.json",{"source":source_after,"inputs":after,"plan":plan_after})
        write(root/"INPUT_POSTCHECK_IO.json",after_meter.snapshot())
        if (source_after != source_before or after != before
                or plan_after != identity(plan_raw) or freeze_after != freeze_pin):
            raise ValueError("source/input/plan changed across execution")
        if supervision["passed"] is not True:
            raise RuntimeError("child/resource supervision did not pass")
        child_before = strict(read(root/"CHILD_RESOURCE_BEFORE.private.json",131072))
        child_after = strict(read(root/"CHILD_RESOURCE_AFTER.private.json",131072))
        if (child_before["threads_before_science"] != 1 or child_after["threads_at_exit"] != 1
                or child_before["real_uid"] == 0 or child_after["real_uid"] == 0
                or child_before["effective_uid"] == 0 or child_after["effective_uid"] == 0
                or int(child_before["effective_capabilities"],16) != 0
                or child_before["no_new_privileges"] is not True
                or child_before["inherited_data_bytes"] != [512*1024**2,1024**3]
                or child_before["cpu_seconds"] != [180,185]
                or child_before["scientific_alarm_seconds"] != 180):
            raise ValueError("actual child guard")
        for actual in (child_before,child_after):
            if (actual["as_bytes"] != [16*1024**3]*2 or actual["data_bytes"] != [1024**3]*2
                    or actual["nproc"] != [0,0] or actual["affinity"] != env["affinity"]):
                raise ValueError("unchanged resource limits")
        phase = "result_review"
        result_review = review_result(root/"results",a.source_freeze_sha256,bindings_pin)
        write(root/"RESULT_REVIEW.json",result_review)
        phase = "complete"
    except BaseException as exc:
        error = {"type":type(exc).__name__,"message":str(exc)[:1024],
                 "traceback":traceback.format_exc()[-16384:]}
    finally:
        if supervision is None and phase == "before_scientific_child":
            quiescent = True
        receipt = {
            "schema":"hepta.oof-output-direction-local-run.v1","request_id":REQUEST,
            "phase":phase,"functional_completion":bool(error is None and result_review and result_review["passed"]),
            "complete_tree_quiescent":quiescent,"supervision":supervision,"result_review":result_review,
            "error":error,"elapsed_seconds":time.monotonic()-start,
            "source_freeze_sha256":a.source_freeze_sha256,"private_plan_sha256":a.plan_sha256,
            "input_files_modified_by_wrapper":False,"old_science_replayed":False,
            "automatic_retry":False,"production_adoption_authorized":False,"wrapper_io":dict(IO)}
        write(root/"RUN_RECEIPT.private.json",receipt)
        if quiescent:
            try:
                collect(root)
            except BaseException as exc:
                write(root/"COLLECTION_FAILURE.private.json",{
                    "type":type(exc).__name__,"message":str(exc)[:1024],
                    "originals_retained_in_place":True,"scientific_retry_performed":False})
                receipt["collection_failed"] = True
    print(json.dumps({**{k:receipt[k] for k in ("request_id","phase","functional_completion","complete_tree_quiescent")},
                      "scientific_exit_code":None if supervision is None else supervision.get("scientific_exit_code"),
                      "error_type":None if error is None else error["type"],
                      "error_message":None if error is None else error["message"]}),flush=True)
    return 0 if receipt["functional_completion"] and not receipt.get("collection_failed") else 1

if __name__ == "__main__":
    raise SystemExit(main())
