"""Fixed sources, admission receipts and shared owned-tree controls."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
BASE = Path("/home/qian-qi/.cache/ndu-native-build-readback-supervisor-282018167c22-v4")
ADMISSION = Path("/home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v6")
ADMISSION_SHA = "a567d51fd6c3cf83b20b4650a2a4e2b5f9abeb1da7f4c5daccc61abca8ee550b"
ROOT, OWN = ADMISSION/"execution_v1", ADMISSION/"execution_v1/build_readback_v4"
BUDGETS = {"build_core": (290,300,2147483648,100,285,1),
 "build_state_id": (890,900,4294967296,200,885,2),
 "readback_core": (90,120,536870912,100,10,1),
 "readback_state_id": (90,120,536870912,100,10,1)}
START, CPU_START = time.monotonic(), time.process_time()
sys.dont_write_bytecode = True


def need(condition, code):
    if not condition:
        raise ValueError(code)


def identity(path):
    h, count = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while True:
            block = stream.read(1048576)
            if not block:
                break
            count += len(block)
            need(count <= 8589934592, "IDENTITY_BYTE_LIMIT")
            h.update(block)
    return dict(path=str(path), bytes=count, sha256=h.hexdigest())


def read_json(path, pin=None):
    if pin is not None:
        actual = identity(path)
        need(actual["bytes"] == pin["bytes"] and actual["sha256"] == pin["sha256"], "JSON_PIN")
    with path.open("rb") as stream:
        data = stream.read(2097153)
    need(len(data) <= 2097152, "JSON_BYTE_LIMIT")
    return json.loads(data)


def public_terminal(receipt):
    allowed = {"job_id","request_digest","exit_code","output_complete","output_durable",
        "terminal_publication_confirmed","stdout_eof","stderr_eof","stdout_bytes","stderr_bytes",
        "stage","phase","result","idempotency_key","state","stdout_sha256","stderr_sha256"}
    need(set(receipt) <= allowed, "PUBLIC_TERMINAL_FIELD_WHITELIST")
    if "result" in receipt:
        need(set(receipt["result"]) == {"path","bytes","sha256"}, "PUBLIC_RESULT_IDENTITY")
    if "state" in receipt:
        need(receipt["state"] == "succeeded", "H_STATE")
    need(receipt["job_id"] and len(receipt["request_digest"]) == 64, "ACTUAL_H_JOB")
    need(type(receipt["exit_code"]) is int and receipt["exit_code"] == 0, "ACTUAL_H_EXIT")
    need(all(receipt[k] is True for k in ("output_complete","output_durable",
        "terminal_publication_confirmed","stdout_eof","stderr_eof")), "ACTUAL_H_TERMINAL")
    need(receipt["stdout_bytes"] >= 0 and receipt["stderr_bytes"] >= 0, "ACTUAL_H_LOG_BYTES")


def source_and_auth(phase):
    need(phase in BUDGETS and Path(__file__).resolve().parent == BASE/"source", "FIXED_PHASE")
    own_manifest = read_json(BASE/"SOURCE_MANIFEST.json")
    source_sha = identity(BASE/"SOURCE_MANIFEST.json")["sha256"]
    for pin in own_manifest["files"]:
        need(not Path(pin["path"]).is_absolute() and ".." not in Path(pin["path"]).parts, "SOURCE_PATH")
        actual = identity(BASE/pin["path"])
        need(actual["bytes"] == pin["bytes"] and actual["sha256"] == pin["sha256"], "SOURCE_PIN")
    auth = read_json(BASE/("AUTHORIZATION_"+phase+".json"))
    allowed = {"schema","parent_authorized","phase","source_manifest_sha256",
               "published_source_commits","metadata_receipts"}
    if phase.startswith("readback_"):
        allowed.add("compile_receipt")
    if phase == "build_state_id":
        allowed.add("core_readback")
    need(set(auth) == allowed, "PUBLIC_AUTHORIZATION_FIELDS")
    need(auth["schema"] == "hepta.native-build-readback.authorization.v1"
         and auth["parent_authorized"] is True and auth["phase"] == phase
         and auth["source_manifest_sha256"] == source_sha and auth["published_source_commits"],
         "ROOT_PHASE_AUTHORIZATION")
    need(identity(ADMISSION/"SOURCE_MANIFEST.json")["sha256"] == ADMISSION_SHA, "ADMISSION_SOURCE")
    for pin in read_json(ADMISSION/"SOURCE_MANIFEST.json")["files"]:
        actual = identity(ADMISSION/pin["path"])
        need(actual["bytes"] == pin["bytes"] and actual["sha256"] == pin["sha256"], "BORROWED_SOURCE")
    sys.path.insert(0, str(ADMISSION/"source"))
    import bounded_process as bp
    import isolate
    import supervisor as helpers
    import owned_copy
    for module in (bp, isolate, helpers, owned_copy):
        need(Path(module.__file__).resolve().parent == ADMISSION/"source", "BORROWED_MODULE")
    config = read_json(ADMISSION/"CONFIG.json")
    need(config["supervisor_root"] == str(ADMISSION), "ADMISSION_ROOT")
    manifest, prepared = helpers.frozen_inputs(config)
    helpers.owned_sources(ROOT, config, manifest, prepared)
    receipts = auth["metadata_receipts"]
    need([r["stage"] for r in receipts] == ["prepare_owned","core_metadata","state_id_metadata"],
         "THREE_METADATA_RECEIPTS")
    for receipt in receipts:
        public_terminal(receipt)
        stage = receipt["stage"]
        path = ROOT/"stages"/stage/"RESULT.json"
        need(receipt["result"]["path"] == str(path), "METADATA_RESULT_PATH")
        result = read_json(path, receipt["result"])
        need(result["succeeded"] is True and result["failure"] is None
             and result["stage"] == stage and result["source_manifest_sha256"] == ADMISSION_SHA,
             "METADATA_RESULT_FAILED")
        need(result["evidence"]["native_before"] == result["evidence"]["native_after"], "METADATA_NATIVE")
        expected = [] if stage == "prepare_owned" else ["git_head_before","git_status_before",
                    "cargo_metadata","verify_lock","git_head_after","git_status_after"]
        need([r["name"] for r in result["actual_commands"]] == expected, "METADATA_COMMAND_SET")
        for command in result["actual_commands"]:
            need(command["succeeded"] is True and command["complete_double_eof"] is True
                 and command["returncode"] == 0 and command["final_postcondition"]["passed"] is True
                 and command["timed_out"] is False, "METADATA_COMMAND")
            for stream in command["streams"].values():
                current = identity(Path(stream["path"]))
                need(stream["eof"] and not stream["truncated"] and stream["seen"] == stream["stored"]
                     and current["bytes"] == stream["bytes"] and current["sha256"] == stream["sha256"],
                     "METADATA_STREAM")
    return auth, source_sha, config, manifest, prepared, bp, isolate, helpers


def locks(config):
    result = {}
    for stage in ("core","state_id"):
        crate = ROOT/"harness/prepared_v1"/stage
        admission = read_json(crate/"LOCK_ADMISSION.json")
        need(admission["stage"] == stage and admission["locked_dependencies_match_native"] is True
             and admission["native_lock_sha256"] == config["native_lock_sha256"]
             and admission["external_lock_sha256"] == identity(crate/"Cargo.lock")["sha256"]
             and admission["external_manifest_sha256"] == identity(crate/"Cargo.toml")["sha256"], "LOCKS")
        result[stage] = {name: identity(crate/name)
                        for name in ("Cargo.toml","Cargo.lock","LOCK_ADMISSION.json")}
    return result


def open_phase(phase, auth, source_sha, bp, isolation):
    need(ROOT.is_dir() and not ROOT.is_symlink(), "OWNED_TREE")
    fd = os.open(ROOT/"OWNER.lock", os.O_RDWR|os.O_CREAT, 0o600)
    logdir, created_logdir = None, False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
        OWN.mkdir(exist_ok=True, mode=0o700)
        need(not OWN.is_symlink(), "OWNED_SUBTREE")
        logdir = OWN/phase
        logdir.mkdir(exist_ok=False)
        created_logdir = True
        guard = bp.Guard(ROOT, BUDGETS[phase][0])
        guard.start, guard.cpu, guard.last_scan = START, CPU_START, START
        guard.check()
        bp.write_json(logdir/"RESERVATION.json", dict(phase=phase, authorization=auth,
            controller_source_sha256=source_sha, budgets=BUDGETS[phase]))
        isolation_result = isolation.restrict_to(ROOT)
        _, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        limit = bp.HARD_BYTES if hard == resource.RLIM_INFINITY else min(hard,bp.HARD_BYTES)
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit,limit))
        return fd, logdir, guard, isolation_result
    except Exception as error:
        failure = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        record_error = None
        if created_logdir:
            try:
                bp.write_json(logdir/"SETUP_FAILURE.json", dict(phase=phase, failure=failure,
                    owned_logdir_created_by_this_attempt=True, physical_children_started=0))
            except Exception as write_error:
                record_error = dict(type=type(write_error).__name__, message=str(write_error))
        os.close(fd)
        if record_error is not None:
            print(json.dumps(dict(setup_failure=failure, setup_record_failure=record_error)),
                  file=sys.stderr, flush=True)
        raise


def git_check(label, logdir, records, config, overrides, guard, bp):
    git = ["/usr/bin/git","--no-optional-locks","-c","core.fsmonitor=false",
           "-C",config["native_checkout"]]
    for key, args, seconds in (("head",["rev-parse","HEAD"],3),
            ("status",["status","--porcelain=v1","--untracked-files=no"],5)):
        name = "git_"+key+"_"+label
        row = bp.command(logdir,name,git+args,ROOT,overrides,seconds,guard)
        records.append(row)
        need(row["succeeded"] and row["final_postcondition"]["passed"] is True
             and row["timed_out"] is False, "ACTUAL_GIT_FAILED:"+name)
        data = (logdir/(name+".stdout")).read_text()
        need(data.strip() == config["native_commit"] if key == "head" else data == "",
             "NATIVE_HEAD_OR_TRACKED_SOURCE")


def receipt_and_binary(auth, stage, source_sha):
    pin = auth["compile_receipt"]
    path = OWN/("COMPILE_RECEIPT_"+stage+".json")
    need(pin["path"] == str(path), "COMPILE_RECEIPT_PATH")
    receipt = read_json(path,pin)
    need(receipt["schema"] == "hepta.native-readback.compile-receipt.v1"
         and receipt["stage"] == stage and receipt["exit_code"] == 0
         and receipt["controller_source_sha256"] == source_sha
         and receipt["tests_executed"] is False and receipt["native_sources_unchanged"] is True
         and receipt["locked_dependency_identity_verified"] is True, "COMPILE_RECEIPT")
    public_terminal(receipt["actual_outer_h"])
    result_path = OWN/("build_"+stage)/"RESULT.json"
    need(receipt["build_result"]["path"] == str(result_path), "BUILD_RESULT_PATH")
    result = read_json(result_path, receipt["build_result"])
    need(result["succeeded"] is True and result["failure"] is None, "ACTUAL_BUILD_RESULT")
    name = "hepta-native-target-readback-reference" if stage == "core" else "hepta-native-state-id-readback-reference"
    binary = ROOT/(stage+"_target")/"debug"/name
    need(receipt["binary_path"] == str(binary) and identity(binary)["sha256"] == receipt["binary_sha256"],
         "COMPILED_BINARY")
    candidate = result["compile_receipt_pending_outer_h"]
    for key,value in candidate.items():
        if key != "schema":
            need(receipt[key] == value, "COMPILE_PENDING_BINDING:"+key)
    return receipt,binary
