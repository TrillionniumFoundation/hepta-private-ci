"""Root-only normal CLI transport. No local Stage A import or numeric decoding."""
import time
T0 = time.monotonic()
SUCCESS_DEADLINE = T0 + 450
HARD_DEADLINE = T0 + 455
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
lower(resource.RLIMIT_FSIZE, 8 << 20, 8 << 20)
lower(resource.RLIMIT_CORE, 0, 0)
signal.setitimer(signal.ITIMER_REAL, max(.001, SUCCESS_DEADLINE-time.monotonic()))
sys.dont_write_bytecode = True
import hashlib, io, json, re, stat, subprocess, zipfile
from pathlib import Path
RUN = "wsp-bd719729-two-parameter-stage-a-colab-v2"
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/wsp-two-parameter-stage-a-bd719729-colab-v2")
OUT = ROOT / "normal_cli_once"
CLI = "/home/qian-qi/.local/bin/hepta-compute"
CACHE = Path("/home/qian-qi/.local/state/hepta-compute/jobs")
LOG_LIMIT = 1 << 20
EXPECTED = json.loads("{\"TRAIN_EPISODES.jsonl.gz\":{\"bytes\":183544,\"sha256\":\"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea\"},\"TRAIN_FIELDS.npz\":{\"bytes\":5691,\"sha256\":\"4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06\"},\"ORIGINAL_CONSTRAINTS.json\":{\"bytes\":95551,\"sha256\":\"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4\"},\"ORIGINAL_FIELDS.npz\":{\"bytes\":1798,\"sha256\":\"e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5\"},\"POSTERIOR_FIT_RESULT.json\":{\"bytes\":113446,\"sha256\":\"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718\"},\"POSTERIOR_FIELDS.npz\":{\"bytes\":2606,\"sha256\":\"b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade\"},\"POSTERIOR_JOINT.npy\":{\"bytes\":73856,\"sha256\":\"d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358\"},\"HCSN_FIELDS.npz\":{\"bytes\":1314,\"sha256\":\"2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee\"},\"EWMA_FIELDS.npz\":{\"bytes\":1314,\"sha256\":\"22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261\"},\"two_parameter_contract.py\":{\"bytes\":7754,\"sha256\":\"0b8d7ed76c9058d05486be83d9ae9fece2192b161bf111c222d79023b0516cf7\"},\"STAGE_A_PROTOCOL.json\":{\"bytes\":9510,\"sha256\":\"d3084da7c08e06a715308d183f70c669f4b00c4d6e2961187040089430afd724\"},\"INPUT_DESCRIPTORS.json\":{\"bytes\":3140,\"sha256\":\"cff2c103703ab9b0e7be6b423d3dbb53ef4474bae6c511396ef245b2bb5ae0da\"},\"stage_a_colab.py\":{\"bytes\":43552,\"sha256\":\"50f41bd03455ea88abdc50153236921169197f8a0d997f46796000e8ea13e21f\"},\"SOURCE_FREEZE.json\":{\"bytes\":2463,\"sha256\":\"c87d442ab3300d60dcace4cbfbab2b46465487214529f730ca5595410f79947d\"}}")
PROFILE = json.loads("{\"address_space_bytes\":1073741824,\"affinity_count\":1,\"aggregate_memory_or_CPU_quota_claimed\":false,\"cgroup_enforced\":false,\"core_bytes\":0,\"cpu_hard_seconds\":46,\"cpu_soft_seconds\":45,\"file_bytes\":4194304,\"name\":\"private-cpu-process-60-v1\",\"nice\":15,\"nofile\":64,\"scope\":\"scientific-child-process\",\"wall_seconds\":60}")
ROUTE = json.loads("{\"wrapper\":{\"path\":\"/home/qian-qi/.local/bin/hepta-compute\",\"bytes\":470,\"sha256\":\"26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8\"},\"bootstrap\":{\"path\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py\",\"bytes\":4618,\"sha256\":\"da2aa3d65a4c3c34670bb8e4eb13b42923549e913d301e08a008f91e5eba27f0\"},\"private_protocol\":{\"path\":\"/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/colab_private_protocol.py\",\"bytes\":15695,\"sha256\":\"c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae\"}}")
ARTIFACTS = ["STAGE_A_SUMMARY.json", "TWO_PARAMETER_STAGE_A_COMPLETE.private.zip",
             "hepta-input-attestation.json", "hepta-process-resources.json"]
INPUT_NAMES = list(EXPECTED)[:9] + ["two_parameter_contract.py", "STAGE_A_PROTOCOL.json",
              "INPUT_DESCRIPTORS.json", "SOURCE_FREEZE.json", "SOURCE_REVIEW.json", "ROOT_ADMISSION.json"]
COUNTS = {"cli_popen_attempts":0, "cli_popen_created":0, "cli_reaped":0,
          "cli_terminal_observed":0, "group_cleanup_attempts":0, "group_cleanup_completed":0,
          "plan_attempts":0, "execute_attempts":0, "inspect_attempts":0, "collect_attempts":0,
          "local_stage_a_imports":0, "numerical_decodes":0, "local_actor_calls":0,
          "local_model_calls":0, "local_rng_calls":0, "automatic_retries":0}
RECEIPTS = []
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
    return {name:{"path":v["path"], **desc(read(v["path"], 128 << 10, v))}
            for name,v in ROUTE.items()}
def expected_bundle(manifest_raw, manifest, payloads):
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        entries = [("manifest.json", manifest_raw)] + [(r["name"],payloads[r["name"]]) for r in manifest["files"]]
        for name,raw in entries:
            zi = zipfile.ZipInfo(name, (1980,1,1,0,0,0))
            zi.create_system = 3
            zi.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(zi, raw)
    raw = memory.getvalue()
    need(len(raw) <= 9 << 20, "Normal private bundle limit")
    return desc(raw)
def preflight(config):
    need(type(config) is dict and set(config) == {
        "schema","execution_id","account","root_normal_chain_admitted","metadata_result",
        "source_review_sha256","root_admission_sha256","supervisor_source_sha256",
        "external_timeout_seconds","automatic_retry","root_only_dispatch"}, "Exact chain config")
    need(config["schema"] == "hepta.two-parameter-stage-a.normal-chain.config.v2"
         and config["execution_id"] == RUN and config["account"] in ("qiqian","sunfo")
         and config["root_normal_chain_admitted"] is True and config["automatic_retry"] is False
         and config["root_only_dispatch"] is True and config["external_timeout_seconds"] == 460,
         "One Root-admitted fixed account")
    pin = config["metadata_result"]
    need(type(pin) is dict and set(pin) == {"bytes","sha256"}
         and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 128 << 10
         and type(pin["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", pin["sha256"]) is not None,
         "Actual metadata descriptor, never a placeholder")
    for key in ("source_review_sha256","root_admission_sha256","supervisor_source_sha256"):
        need(type(config[key]) is str and re.fullmatch("[0-9a-f]{64}", config[key]) is not None,
             "Complete Root binding "+key)
    need(sys.version_info[:3] == (3,12,3), "Original host control interpreter version")
    need(len(sys.orig_argv) >= 2 and sys.orig_argv[-2] == "-c"
         and desc(sys.orig_argv[-1].encode())["sha256"] == config["supervisor_source_sha256"],
         "Exact executing -c supervisor")
    need(ROOT.is_dir() and not ROOT.is_symlink(), "Completed new source root")
    metadata_raw = read(ROOT/"METADATA_RESULT.json", 128 << 10, config["metadata_result"], True)
    metadata = unique(metadata_raw)
    need(metadata["schema"] == "hepta.two-parameter-stage-a.materialize-result.v1"
         and metadata["execution_id"] == RUN and metadata["status"] == "metadata_completed"
         and metadata["source_root"] == str(ROOT) and metadata["analysis_executed"] is False
         and metadata["provider_plan_execute_calls"] == 0
         and metadata["all_original_before_after_exact"] is True
         and metadata["all_staged_readback_exact"] is True, "Actual metadata completion")
    need(metadata["counts"] == {"original_files_byte_read":9,"source_files_validated":7,"compile_only":2,
         "numerical_array_decodes":0,"helper_calls":0,"model_calls":0,"score_calls":0,"solver_calls":0,
         "RNG_calls":0,"CLI_calls":0,"provider_allocations":0}, "Actual metadata-only counters")
    source_raw = read(ROOT/"stage_a_colab.py", 128 << 10, EXPECTED["stage_a_colab.py"], True)
    manifest_raw = read(ROOT/"PRIVATE_INPUT_MANIFEST.json", 128 << 10, metadata["input_manifest"], True)
    manifest = unique(manifest_raw)
    need(set(manifest) == {"schema","owning_task","is_private","license_name","total_bytes","files"}
         and manifest["schema"] == "hepta-private-input-manifest-v1"
         and manifest["owning_task"] == RUN and manifest["is_private"] is True
         and manifest["license_name"] == "UserAuthorizedPrivateResearch", "Normal private manifest")
    need(type(manifest["files"]) is list and len(manifest["files"]) == 15
         and [r["name"] for r in manifest["files"]] == INPUT_NAMES, "Exact15 ordered names")
    payloads = {}
    for row in manifest["files"]:
        need(set(row) == {"name","path","bytes","sha256"} and row["path"] == str(ROOT/"inputs"/row["name"]),
             "Exact staged input path")
        payloads[row["name"]] = read(row["path"], 4 << 20, row, True)
        if row["name"] in EXPECTED:
            need(desc(payloads[row["name"]]) == EXPECTED[row["name"]], "Frozen scientific input")
    total = sum(map(len, payloads.values()))
    need(total == manifest["total_bytes"] == metadata["private_input_total_bytes"] and total <= 8 << 20
         and metadata["private_input_count"] == 15 and metadata["stage_files"] == manifest["files"],
         "Actual manifest totals and list")
    review_raw = payloads["SOURCE_REVIEW.json"]
    admission_raw = payloads["ROOT_ADMISSION.json"]
    need(desc(review_raw)["sha256"] == config["source_review_sha256"]
         and desc(admission_raw)["sha256"] == config["root_admission_sha256"]
         and metadata["source_review"] == desc(review_raw) and metadata["root_admission"] == desc(admission_raw),
         "Actual final review/admission bytes")
    review, admission = unique(review_raw), unique(admission_raw)
    need(review["schema"] == "hepta.two-parameter-stage-a.source-review.v1"
         and review["review_pass"] is True
         and review["source_freeze_sha256"] == EXPECTED["SOURCE_FREEZE.json"]["sha256"]
         and review["entry_source_sha256"] == EXPECTED["stage_a_colab.py"]["sha256"]
         and review.get("normal_cli_chain_source_review_pass") is True
         and review.get("normal_cli_chain_source_sha256") == config["supervisor_source_sha256"],
         "New scientific and normal-chain source review")
    need(admission["schema"] == "hepta.two-parameter-stage-a.root-admission.v1"
         and admission["execution_id"] == RUN and admission["analysis_execution_admitted"] is True
         and admission["automatic_retry"] is False
         and admission["source_review_sha256"] == config["source_review_sha256"]
         and admission["source_freeze_sha256"] == EXPECTED["SOURCE_FREEZE.json"]["sha256"]
         and admission["entry_source_sha256"] == EXPECTED["stage_a_colab.py"]["sha256"]
         and admission["protocol_sha256"] == EXPECTED["STAGE_A_PROTOCOL.json"]["sha256"], "Root scope")
    for key in ("model_execution_admitted","score_execution_admitted","candidate_materialization_admitted",
                "solver_execution_admitted","new_samples_admitted","production_adoption"):
        need(admission.get(key) is False, "No extra authorization")
    routes = route_identity()
    need(routes == metadata["installed_route_before"], "Original normal route identity")
    need(metadata["source_freeze"] == EXPECTED["SOURCE_FREEZE.json"]
         and metadata["entry_source"] == {"path":str(ROOT/"stage_a_colab.py"), **desc(source_raw)},
         "Actual metadata source chain")
    intent = {
        "accelerator":"cpu", "artifacts":ARTIFACTS,
        "colab_private_input_protocol":{
            "archive":expected_bundle(manifest_raw, manifest, payloads), "process_profile":PROFILE,
            "protocol_sha256":ROUTE["private_protocol"]["sha256"], "schema":"hepta-colab-private-inputs-v1"},
        "kaggle_internet":False, "kaggle_private":True,
        "private_input_files":[{k:row[k] for k in ("bytes","name","sha256")} for row in manifest["files"]],
        "private_input_manifest_sha256":desc(manifest_raw)["sha256"],
        "private_input_total_bytes":total, "requested_account":config["account"], "requested_provider":"colab",
        "source_sha256":desc(source_raw)["sha256"], "timeout":60}
    return metadata, manifest, intent, routes
def verify_same_inputs(manifest, intent, routes):
    need(route_identity() == routes, "Normal route before/after bytes")
    read(ROOT/"stage_a_colab.py", 128 << 10, EXPECTED["stage_a_colab.py"], True)
    raw = read(ROOT/"PRIVATE_INPUT_MANIFEST.json", 128 << 10, private=True)
    need(desc(raw)["sha256"] == intent["private_input_manifest_sha256"], "Manifest remains exact")
    for row in manifest["files"]:
        read(row["path"], 4 << 20, row, True)
def bound_job(value, config, intent, planned=None):
    need(type(value) is dict and value.get("ok") is True and type(value.get("result")) is dict,
         "Normal CLI JSON result")
    result = value["result"]
    need(result.get("schema") == "hepta-compute-job-v1" and result.get("request_id") == RUN
         and result.get("provider") == "colab" and result.get("account") == config["account"]
         and result.get("intent") == intent and type(result.get("digest")) is str
         and re.fullmatch("[0-9a-f]{64}", result["digest"]) is not None, "Exact normal job and intent")
    need(result.get("execution_configuration") == {
         "network":"provider_default","visibility":"authenticated_account_runtime"}, "Normal account runtime")
    if planned is not None:
        for key in ("digest","account_identity_sha256","source","private_input_manifest"):
            need(result.get(key) == planned[key], "Same original planned identity: "+key)
    return result
def planned_job(value, config, intent):
    result = bound_job(value, config, intent)
    need(result["state"] == "PLANNED" and result.get("receipts") == {} and result.get("effects") == {},
         "Fresh PLANNED normal route")
    evaluation = result["evaluation"]
    need(evaluation.get("automatic_account_rotation") is False, "No account rotation")
    candidates = evaluation["candidates"]
    need(type(candidates) is list and len(candidates) == 1, "One explicitly selected account")
    chosen = candidates[0]
    need(chosen.get("account") == config["account"] and chosen.get("provider") == "colab"
         and chosen.get("authenticated") is True and chosen.get("ready") is True
         and chosen.get("profile_binding_ready") is True and chosen.get("active_runtime_count") == 0
         and chosen.get("blockers") == [] and chosen.get("allocation_blockers") == [],
         "Observed ready, empty account; not an allocation guarantee")
    need(type(result.get("account_identity_sha256")) is str
         and re.fullmatch("[0-9a-f]{64}", result["account_identity_sha256"]) is not None,
         "Selected account identity")
    source, manifest = Path(result["source"]), Path(result["private_input_manifest"])
    need(source.name == "source.py" and manifest.name == "private-input-manifest.json"
         and source.parent == manifest.parent and source.parent.parent == CACHE
         and re.fullmatch("[0-9a-f]{64}", source.parent.name) is not None, "Normal job cache paths")
    read(source, 128 << 10, EXPECTED["stage_a_colab.py"], True)
    need(desc(read(manifest, 128 << 10, private=True))["sha256"] == intent["private_input_manifest_sha256"],
         "Normal cached manifest identity")
    return result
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
def job_summary(result):
    outcome = result.get("outcome") or {}
    summary = {"state":result.get("state"), "request_id":result.get("request_id"),
               "provider":result.get("provider"), "account":result.get("account"),
               "digest":result.get("digest"), "compute_succeeded":outcome.get("compute_succeeded"),
               "resource_released":outcome.get("resource_released"),
               "provider_terminal_state":outcome.get("provider_terminal_state")}
    receipts = result.get("receipts", {})
    summary["observed_ownership_fields"] = {
        name:{key:value[key] for key in ("phase","owned_runtime","owned_kernel",
              "runtime_submit_attempts","kernel_submit_attempts") if key in value}
        for name,value in receipts.items() if isinstance(value,dict)}
    return summary
def main():
    owned = False
    config = None
    phase = "preflight"
    try:
        raw = sys.stdin.buffer.read((128 << 10)+1)
        need(len(raw) <= 128 << 10, "Bounded Root config stdin")
        config = unique(raw)
        metadata, manifest, intent, routes = preflight(config)
        check_time()
        need(not OUT.exists() and not OUT.is_symlink(), "Exclusive chain namespace; never resume")
        OUT.mkdir(mode=0o700, exist_ok=False)
        owned = True
        fsync_dir(ROOT)
        create(OUT/"ROOT_CONFIG.private.json", raw)
        create(OUT/"SUPERVISOR.py", sys.orig_argv[-1].encode())
        create(OUT/"PREFLIGHT.json", wire({
            "execution_id":RUN, "account":config["account"], "metadata_result":config["metadata_result"],
            "source_review_sha256":config["source_review_sha256"],
            "root_admission_sha256":config["root_admission_sha256"],
            "expected_intent":intent, "route_identity":routes, "private_input_count":15,
            "numerical_decodes":0, "automatic_retry":False, "normal_plan_is_not_allocation_guarantee":True}))
        phase = "plan"
        value, plan_record = run_cli("plan", [
            "plan","--request-id",RUN,"--provider","colab","--account",config["account"],
            "--accelerator","cpu","--timeout","60","--source",str(ROOT/"stage_a_colab.py"),
            "--private-input-manifest",str(ROOT/"PRIVATE_INPUT_MANIFEST.json"),
            "--colab-private-inputs-v1","--artifact","TWO_PARAMETER_STAGE_A_COMPLETE.private.zip",
            "--artifact","STAGE_A_SUMMARY.json","--json"], 90)
        planned = planned_job(value, config, intent)
        verify_same_inputs(manifest, intent, routes)
        execute_latest = plan_record["terminal_observed_monotonic"] + 5
        need(time.monotonic() < execute_latest, "Plan checks exceeded five-second dispatch window")
        phase = "execute"
        value, execute_record = run_cli("execute", ["execute","--request-id",RUN], 180, execute_latest)
        executed = bound_job(value, config, intent, planned)
        phase = "inspect"
        value, inspect_record = run_cli("inspect", ["inspect","--request-id",RUN], 60)
        inspected = bound_job(value, config, intent, planned)
        phase = "collect"
        value, collect_record = run_cli("collect", ["collect","--request-id",RUN,"--max-bytes","8388608"], 120)
        collected = bound_job(value, config, intent, planned)
        verify_same_inputs(manifest, intent, routes)
        outcome = collected.get("outcome") or {}
        complete = (collected.get("state") == "COLLECTED" and outcome.get("compute_succeeded") is True
                    and outcome.get("resource_released") is True)
        rejected = collected.get("state") == "REJECTED"
        status = ("normal_chain_collected_pending_result_review" if complete else
                  "normal_route_rejected" if rejected else "normal_chain_observed_not_accepted")
        code = 0 if complete else 2 if rejected else 3
        result = {"schema":"hepta.two-parameter-stage-a.normal-chain.result.v2",
            "execution_id":RUN,"account":config["account"],"status":status,"planned_process_exit_code":code,
            "metadata_result":config["metadata_result"],"source_freeze":EXPECTED["SOURCE_FREEZE.json"],
            "supervisor_source_sha256":config["supervisor_source_sha256"],"counts":COUNTS,
            "steps":[job_summary(x) for x in (planned,executed,inspected,collected)],
            "process_receipts":RECEIPTS,"all_input_route_postchecks_pass":True,
            "plan_to_execute_start_seconds":execute_record["popen_attempt_monotonic"]-plan_record["terminal_observed_monotonic"],
            "fixed_account_no_rotation":True,"automatic_retry":False,"ordinary_ownership_guard_unmodified":True,
            "scientific_result_independently_accepted":False,
            "remote_scientific_count_not_inferred_from_transport":None,
            "manual_runtime_release_or_unassign_attempted":False,
            "elapsed_before_result_fsync":time.monotonic()-T0}
        check_time()
        create(OUT/"RESULT.private.json", wire(result))
        check_time()
        terminal = {"schema":"hepta.two-parameter-stage-a.normal-chain.terminal.v2",
            "execution_id":RUN,"status":status,"planned_process_exit_code":code,
            "result":desc(wire(result)),"all_cli_reaped":COUNTS["cli_reaped"] == 4,
            "complete_process_chain":True,"scientific_result_independently_accepted":False,
            "elapsed_before_terminal_fsync":time.monotonic()-T0}
        create(OUT/"TERMINAL.json", wire(terminal))
        check_time()
        print(json.dumps({"status":status,"result":desc(wire(result)),"terminal":desc(wire(terminal)),
                          "elapsed_after_fsync":time.monotonic()-T0,"automatic_retry":False}), flush=True)
        check_time()
        return code
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, max(.001,HARD_DEADLINE-time.monotonic()))
        failure = {"schema":"hepta.two-parameter-stage-a.normal-chain.failure.v2",
            "execution_id":RUN,"account":config.get("account") if type(config) is dict else None,
            "status":"failed_or_unknown_transport","phase":phase,"error_type":type(exc).__name__,
            "message":str(exc)[:2048],"counts":COUNTS,"process_receipts":RECEIPTS,
            "remote_effects_not_assumed_zero":True,"automatic_retry":False,
            "observe_same_normal_request_only":RUN,"elapsed":time.monotonic()-T0}
        if owned and time.monotonic() < HARD_DEADLINE:
            try:
                create(OUT/"FAILURE.private.json", wire(failure))
            except BaseException:
                pass
        print(json.dumps({"status":failure["status"],"phase":phase,"error_type":type(exc).__name__,
                          "automatic_retry":False}),file=sys.stderr,flush=True)
        return 1
if __name__ == "__main__":
    raise SystemExit(main())
