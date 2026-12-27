"""Fixed CPU600 scientific application. Provider limits and ownership remain unchanged."""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import time
import traceback
import warnings
import zlib

BOOT = json.loads(__BOOT_JSON_STRING__)
FRAMES = __FRAME_SOURCE_STRING__
STARTED = time.monotonic()
IO = {}
BOOT_RECORD = {"schema":"hepta.FIT64.task-cpu600-bootstrap.v2",
               "source_materialized":{},"stage":"start","complete":False,
               "observed_execution_binding":None}
WORKDIR = None
FINALIZING = False


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def tick():
    need(time.monotonic()-STARTED <= (580 if FINALIZING else 500)
         and time.process_time() <= (540 if FINALIZING else 500),
         "CPU600 application bootstrap budget")


def bump(key, amount, cap):
    value = IO.get(key,0)+amount
    need(value <= cap, "bounded bootstrap I/O:"+key)
    IO[key] = value


def metadata(value):
    return {"dev":value.st_dev,"ino":value.st_ino,"mode":value.st_mode,
            "nlink":value.st_nlink,"size":value.st_size,
            "mtime_ns":value.st_mtime_ns,"ctime_ns":value.st_ctime_ns}


def read(path, cap, expected=None):
    tick()
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "canonical bootstrap read path")
    bump("open_attempts",1,1024)
    fd = os.open(path,os.O_RDONLY | os.O_NOFOLLOW)
    IO["opens"] = IO.get("opens",0)+1
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "bounded regular bootstrap input")
        chunks, total = [], 0
        while True:
            tick()
            amount = min(65536,cap-total+1)
            need(amount > 0, "bounded EOF sentinel")
            bump("read_attempts",1,8192)
            bump("read_requested_bytes",amount,512<<20)
            part = os.read(fd,amount)
            total += len(part)
            IO["read_returned_bytes"] = IO.get("read_returned_bytes",0)+len(part)
            need(total <= cap, "actual bootstrap byte cap")
            if not part:
                break
            chunks.append(part)
        after, named = os.fstat(fd),os.stat(path,follow_symlinks=False)
        need(metadata(before) == metadata(after) == metadata(named)
             and total == before.st_size, "stable complete bootstrap read")
        raw = b"".join(chunks)
        observed = {"pin":pin(raw),"metadata":metadata(after)}
        need(expected is None or observed["pin"] == expected, "complete expected bootstrap pin")
        return raw,observed
    finally:
        IO["close_attempts"] = IO.get("close_attempts",0)+1
        os.close(fd)
        IO["closes"] = IO.get("closes",0)+1


def write_new(path, raw, cap):
    tick()
    need(type(raw) is bytes and 0 < len(raw) < cap <= 4<<20
         and not path.exists() and not path.is_symlink(), "bounded create-only bootstrap output")
    bump("open_attempts",1,1024)
    fd = os.open(path,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,0o600)
    IO["opens"] = IO.get("opens",0)+1
    try:
        position = 0
        while position < len(raw):
            tick()
            part = raw[position:position+65536]
            bump("write_attempts",1,8192)
            bump("write_requested_bytes",len(part),8<<20)
            count = os.write(fd,part)
            need(0 < count <= len(part), "bootstrap write progress")
            position += count
            IO["written_bytes"] = IO.get("written_bytes",0)+count
        bump("fsync_attempts",1,128)
        os.fsync(fd)
    finally:
        IO["close_attempts"] = IO.get("close_attempts",0)+1
        os.close(fd)
        IO["closes"] = IO.get("closes",0)+1
    recovered, observed = read(path,cap,pin(raw))
    need(recovered == raw, "complete bootstrap materialization readback")
    return observed


def load_source(name, source, body):
    need(name not in sys.modules, "fresh application module")
    path = source/(name+".py")
    spec = importlib.util.spec_from_file_location(name,str(path))
    need(spec is not None and spec.loader is not None, "module specification")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(body,str(path),"exec"),module.__dict__)
    return module

exit_code = 1
try:
    need(sys.version_info >= (3,10) and sys.float_info.radix == 2
         and sys.float_info.mant_dig == 53 and sys.float_info.max_exp == 1024,
         "Python with original binary64 arithmetic")
    need(BOOT["schema"] == "hepta.FIT64.task-cpu600-bootstrap-config.v2"
         and set(BOOT["physical"]) == {"data.frames","source.frames"}
         and sum(item["bytes"] for item in BOOT["physical"].values()) <= 8<<20,
         "two bounded physical inputs")
    declared = BOOT["binding"]
    need(declared["schema"] == "hepta.FIT64.task-cpu600-execution-destination.v2"
         and declared["binding_mode"] == "normal-router-owned-at-execution"
         and declared["task_source_version"] == 2
         and declared["task_id"] == "ndu-colab-ndu272-cpu600-282018-v2"
         and declared["provision_key"] == "hc-6dca37c6e2a6e0e8e0d88257bfcc440dc4c94502"
         and declared["provision_key"] ==
             "hc-"+hashlib.sha256(declared["task_id"].encode("utf-8")).hexdigest()[:40]
         and declared["account_alias"] == "qiqian"
         and declared["account_identity_sha256"] ==
             "ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01"
         and declared["resource_profile"] == "private-ml-cpu600-as16g-art96m-v1"
         and declared["future_scientific_intent_digest_embedded"] is False
         and declared["normal_router_owns_provision_bind_submit_run"] is True
         and declared["external_Root_router_and_bound_receipt_join_required"] is True,
         "explicit v2 task and unchanged original resource route")
    future_fields = (
        "endpoint","kernel_id","session_id","server_session_id_audit",
        "client_session_id_audit","profile_name","profile_file","profile_fingerprint",
        "binding_evidence_commit","actual_router_intent_sha256",
        "actual_router_private_input_execution","actual_provision_receipt","actual_bound_receipt")
    need(all(declared[key] is None for key in future_fields),
         "future runtime identities are not prefilled in source")
    script = Path(__file__).resolve(strict=True)
    attestation_path = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    WORKDIR = attestation_path.parent
    input_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    need(attestation_path.name == "hepta-input-attestation.json"
         and WORKDIR == script.parent/"work"
         and Path.cwd().resolve(strict=True) == WORKDIR
         and input_root == script.parent/"inputs"
         and script.parent.parent == Path(BOOT["binding"]["remote_root"]),
         "actual original provider source/work/input layout")
    need({path.name for path in WORKDIR.iterdir()} ==
         {"hepta-input-attestation.json","hepta-process-resources.json"}
         and {path.name for path in input_root.iterdir()} == set(BOOT["physical"]),
         "fresh provider-owned namespaces")
    provider_before, provider = {}, {}
    for name, key in (("hepta-input-attestation.json","input"),
                      ("hepta-process-resources.json","resources")):
        body,row = read(WORKDIR/name,65536)
        provider_before[name] = row
        provider[key] = json.loads(body)
    receipt, inputs = provider["resources"],provider["input"]
    need(receipt["schema"] == "hepta-colab-private-process-resource-cpu600-v1"
         and inputs["schema"] == "hepta-colab-private-input-attestation-cpu600-v1"
         and receipt["profile"] == BOOT["process_profile"]
         and receipt["source_imports_before_limits"] is False
         and receipt["cgroup_enforced"] is False,
         "original CPU600 resource attestation")
    identity = receipt["identity"]
    need(type(identity) is dict
         and set(identity) == {"job_id","payload_sha256","endpoint","kernel_id","session_id"}
         and all(type(value) is str and 0 < len(value) <= 512 for value in identity.values())
         and len(identity["payload_sha256"]) == 64
         and set(identity["payload_sha256"]) <= set("0123456789abcdef")
         and all(inputs[key] == value for key,value in identity.items())
         and script.parent.name == identity["job_id"],
         "same actual input/resource identity and provider job directory")
    need(receipt["python"] == sys.version and receipt["python_executable"] == sys.executable
         and receipt["pid"] == os.getpid(), "actual current child interpreter identity")
    limits = {"CPU":(550,560),"AS":(16<<30,16<<30),"FSIZE":(4<<20,4<<20),
              "NOFILE":(64,64),"CORE":(0,0)}
    observed_rlimits = {}
    for name, maximum in limits.items():
        actual = list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
        need(actual == receipt["actual_rlimits"][name]
             and all(type(value) is int and 0 <= value <= upper
                     for value,upper in zip(actual,maximum)), "original active process limit:"+name)
        observed_rlimits["RLIMIT_"+name] = actual
    need(receipt["nice"] == os.getpriority(os.PRIO_PROCESS,0) >= 15
         and receipt["affinity"] == sorted(os.sched_getaffinity(0))
         and len(receipt["affinity"]) == 1, "actual CPU600 priority and one-CPU affinity")
    need(inputs["all_file_bytes_verified_before_child"] is True
         and inputs["all_file_bytes_unchanged_after_child"] is None
         and inputs["input_root"] == str(input_root)
         and inputs["manifest_sha256"] == BOOT["private_manifest"]["sha256"]
         and inputs["router_binding"]["task_id"] == BOOT["binding"]["task_id"]
         and set(inputs["router_binding"]) ==
             {"task_id","intent_sha256","account_identity_sha256"},
         "real scientific router binding, with no self-referential digest embedded")
    for key in ("intent_sha256","account_identity_sha256"):
        value = inputs["router_binding"][key]
        need(type(value) is str and len(value) == 64
             and set(value) <= set("0123456789abcdef"), "actual router digest form")
    need(inputs["router_binding"]["account_identity_sha256"] ==
         declared["account_identity_sha256"],
         "same canonical account identity checked by the original provider context")
    need({row["name"]:{key:row[key] for key in ("bytes","sha256")}
          for row in inputs["files"]} == BOOT["physical"]
         and len(inputs["files"]) == 2
         and inputs["total_bytes"] == sum(item["bytes"] for item in BOOT["physical"].values()),
         "provider attests exactly the two original physical files")
    script_raw,script_before = read(script,262144)
    need(pin(script_raw)["sha256"] == receipt["code_sha256"],
         "entire submitted driver matches original provider code SHA")
    execution_binding = {
        "schema":"hepta.FIT64.task-cpu600-observed-execution-binding.v2",
        "binding_mode":declared["binding_mode"],"task_source_version":2,
        "task_id":inputs["router_binding"]["task_id"],
        "expected_provision_key":declared["provision_key"],
        "provision_key_derivation":"hc- plus first40 SHA256 UTF8 task_id",
        "account_alias":declared["account_alias"],
        "router_binding":dict(inputs["router_binding"]),"identity":dict(identity),
        "remote_dir":str(script.parent),"work_dir":str(WORKDIR),
        "input_root":str(input_root),"code_pin":pin(script_raw),
        "resource_profile":declared["resource_profile"],
        "process_profile":dict(receipt["profile"]),
        "declared_resource_contract_sha256":declared["resource_contract_sha256"],
        "declared_private_protocol_sha256":declared["private_protocol_sha256"],
        "declared_remote_runner_sha256":declared["remote_runner_sha256"],
        "provider_receipts_before":{name:row["pin"] for name,row in provider_before.items()},
        "external_router_bound_receipt_join_performed":False,
        "actual_provision_receipt":None,"actual_bound_receipt":None,
        "provider_final_attestation_pending_until_child_exit":True}
    BOOT_RECORD["observed_execution_binding"] = execution_binding
    physical_raw, physical_before = {}, {}
    for name in ("source.frames","data.frames"):
        body,row = read(input_root/name,4<<20,BOOT["physical"][name])
        physical_raw[name],physical_before[name] = body,row
    need(pin(FRAMES.encode("utf-8")) == BOOT["frames_source"],
         "exact readable embedded bounded decoder source")
    frame_scope = {"__name__":"hepta_fixed_bootstrap_frames"}
    exec(compile(FRAMES,"<hepta_fixed_bootstrap_frames>","exec"),frame_scope)
    codec_work = {}
    source_bytes = frame_scope["decode_archive"](
        physical_raw["source.frames"],BOOT["source_pins"],512<<10,2<<20,tick,codec_work)
    need(sum(value["bytes"] for value in BOOT["data_pins"].values()) == 10825509
         and len(BOOT["data_pins"]) == 272
         and sum(len(body) for body in source_bytes.values()) + 10825509 < 14<<20,
         "explicit combined logical source/data inventory bound")
    freeze = json.loads(source_bytes["SOURCE_FREEZE.json"])
    need(pin(source_bytes["SOURCE_FREEZE.json"]) == BOOT["source_freeze"]
         and freeze["files"] == {name:item for name,item in BOOT["source_pins"].items()
                                if name != "SOURCE_FREEZE.json"},
         "complete source freeze without self-reference")
    need(BOOT["frames_source"] == BOOT["source_pins"]["task_cpu600_frames.py"],
         "embedded and materialized decoder are the same complete source")
    source = WORKDIR/"source"
    need(not source.exists() and not source.is_symlink(), "fresh application source directory")
    source.mkdir(mode=0o700)
    source_before = {}
    BOOT_RECORD["stage"] = "source_materialization"
    for name, body in sorted(source_bytes.items()):
        need(Path(name).name == name and name not in ("",".",".."),
             "flat bounded materialized source name")
        BOOT_RECORD["source_materialized"][name] = {"pin":pin(body),"complete":False}
        source_before[name] = write_new(source/name,body,512<<10)
        BOOT_RECORD["source_materialized"][name]["complete"] = True
    need({path.name for path in source.iterdir()} == set(BOOT["source_pins"]),
         "complete actual source namespace")
    sys.path.insert(0,str(source))
    foundation = {}
    for name in ("task_cpu600_frames","task_cpu600_io","task_cpu600_journal",
                 "task_cpu600_runtime","task_cpu600_entry"):
        foundation[name] = load_source(name,source,source_bytes[name+".py"])
    budget = foundation["task_cpu600_io"].Budget(STARTED,IO)
    budget.sync_directory(source)
    budget.sync_directory(WORKDIR)
    BOOT_RECORD.update(stage="complete",complete=True,
        physical_source_container=BOOT["physical"]["source.frames"],
        physical_data_container=BOOT["physical"]["data.frames"],
        decoded_source_bytes=sum(len(value) for value in source_bytes.values()),
        logical_data_bytes=10825509,
        original_provider_caps_unchanged=True)
    ctx = {"budget":budget,"source":source,"workdir":WORKDIR,"script":script,
        "input_root":input_root,"binding":BOOT["binding"],
        "execution_binding":execution_binding,
        "physical":BOOT["physical"],"physical_before":physical_before,
        "provider":provider,"provider_before":provider_before,
        "script_before":script_before,"source_bytes":source_bytes,
        "source_pins":BOOT["source_pins"],"source_before":source_before,
        "data_raw":physical_raw["data.frames"],"data_pins":BOOT["data_pins"],
        "codec_work":codec_work,"bootstrap":BOOT_RECORD,"observed_rlimits":observed_rlimits}
    exit_code = foundation["task_cpu600_entry"].main(ctx)
except BaseException as exc:
    FINALIZING = True
    diagnostic = {"schema":"hepta.FIT64.task-cpu600-bootstrap-failure.v2",
        "complete":False,"passed":False,
        "error":{"type":type(exc).__name__,"message":str(exc)[:2000]},
        "bootstrap":BOOT_RECORD,"application_io":IO,
        "no_scientific_retry":True,"only_existing_durable_prefix_is_available":True}
    if WORKDIR is not None:
        for name in ("SCIENCE_INDEX.json","SCIENCE_SUMMARY.json"):
            try:
                target = WORKDIR/name
                if not target.exists() and not target.is_symlink():
                    write_new(target,canonical(diagnostic),65536)
            except BaseException as saving_error:
                diagnostic.setdefault("failure_record_errors",[]).append(
                    {"name":name,"type":type(saving_error).__name__,
                     "message":str(saving_error)[:1000]})
    print(canonical(diagnostic).decode("ascii"),flush=True)
    exit_code = 1
raise SystemExit(exit_code)
