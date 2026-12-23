"""Formal private-Colab child entry. No local/scientific fallback is provided."""
import os
import sys

sys.dont_write_bytecode = True
sys.set_int_max_str_digits(20000)
INPUT_ROOT = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
ATTESTATION_PATH = os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION")
if not INPUT_ROOT or not ATTESTATION_PATH:
    raise RuntimeError("formal private CPU bootstrap required")
INPUT_ROOT = os.path.abspath(INPUT_ROOT)
ATTESTATION_PATH = os.path.abspath(ATTESTATION_PATH)
SOURCE = os.path.abspath(__file__)
WORK = os.path.dirname(ATTESTATION_PATH)
RESOURCE_PATH = os.path.join(WORK, "hepta-process-resources.json")
OUTPUT_PATH = os.path.join(WORK, "FIXED_C_RESULT.zip")
CODE_ZIP_SHA256 = "730c288b5d987aedac336ad52348e78652f134c9ddc3816cd68ba6153c2288cd"
CODE_NAMES = {"terminal_box.py", "fixed_path.py", "path_reference.py",
              "stage_format.py", "stage_science.py", "colab_private_protocol.py"}
OFFICIAL_SHA = "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae"
MASTER_SHA = "5a776c0c1b7f0d168ac1d18f8bc87c324ba07eab2c2cabfca25f8d9be139550c"
OLD_TASK = "wsp0b80-risk-support-preflight-305-tomas-v1"
EVENT = "fixed-c-terminal-305-v2"
OPEN_LOG = []
PAYLOAD_RELEASED = False
exact_read = {SOURCE, ATTESTATION_PATH, RESOURCE_PATH,
              *(os.path.join(INPUT_ROOT, n) for n in
                ("BATCH.json", "CODE.zip", "GLOBAL_SEAL.json", "CANDIDATES.zip"))}
stdlib = {os.path.realpath(os.path.join(p, "lib",
            "python" + str(sys.version_info.major) + "." + str(sys.version_info.minor)))
          for p in (sys.base_prefix, sys.prefix)}
stdlib |= {os.path.realpath(os.path.join(p, "lib64",
            "python" + str(sys.version_info.major) + "." + str(sys.version_info.minor)))
           for p in (sys.base_prefix, sys.prefix)}


def audit_hook(event, args):
    if event == "open":
        p, mode, flags = args
        if type(p) is int:
            if p in (0, 1, 2):
                name = "inherited-fd:" + str(p)
                permitted = True
                writing = p in (1, 2)
            else:
                name = os.path.realpath("/proc/self/fd/" + str(p))
                writing = bool(type(flags) is int and flags & (os.O_WRONLY | os.O_RDWR))
                permitted = name == OUTPUT_PATH if writing else name in exact_read or (
                    PAYLOAD_RELEASED and name == os.path.join(INPUT_ROOT, "PAYLOAD.zip"))
        else:
            name = os.path.realpath(os.fsdecode(p))
            writing = bool(type(flags) is int and flags & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if type(mode) is str:
                writing = writing or any(c in mode for c in "wax+")
            permitted = name == OUTPUT_PATH if writing else name in exact_read or (
                PAYLOAD_RELEASED and name == os.path.join(INPUT_ROOT, "PAYLOAD.zip")) or any(
                    name.startswith(root + os.sep) for root in stdlib)
        if len(OPEN_LOG) >= 512 or len(name) > 2048:
            raise PermissionError("bounded open audit exhausted")
        OPEN_LOG.append({"path": name, "writing": writing, "permitted": permitted})
        if not permitted:
            raise PermissionError("open outside declared input/source/stdlib boundary")
    elif event.startswith(("socket.", "subprocess.")) or event in {
            "os.system", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec",
            "os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.chmod",
            "os.link", "os.symlink", "os.truncate"}:
        raise PermissionError("scientific child cannot start network/process or mutate inputs")


sys.addaudithook(audit_hook)
import time
START_WALL = time.monotonic()
import fractions
import gzip
import hashlib
import heapq
import io
import json
import math
import re
import resource
import signal
import stat
import struct
import traceback
import types
import zipfile
import zlib


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(raw):
    def pairs(rows):
        out = {}
        for k, v in rows:
            require(k not in out, "duplicate metadata key")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, "nonfinite metadata"))


def read_file(path, maximum, expected=None, owner_private=False):
    path = os.path.abspath(path)
    cursor = path
    while cursor != os.path.dirname(cursor):
        require(not stat.S_ISLNK(os.lstat(cursor).st_mode), "symlink component")
        cursor = os.path.dirname(cursor)
    parent = os.stat(os.path.dirname(path))
    require(parent.st_uid == os.geteuid() and not parent.st_mode & 0o077,
            "private owned parent directory")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                before.st_uid == os.geteuid() and 0 <= before.st_size <= maximum,
                "bounded owned regular file")
        if owner_private:
            require(not before.st_mode & 0o077, "private declared input mode")
        raw = f.read(maximum + 1)
        after = os.fstat(f.fileno())
    current = os.lstat(path)
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
              "st_mode", "st_nlink", "st_uid")
    require(all(getattr(before, k) == getattr(after, k) == getattr(current, k)
                for k in fields) and len(raw) == before.st_size, "stable complete read")
    if expected:
        require(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"],
                "private declared file identity")
    return raw


def main():
    global PAYLOAD_RELEASED
    require(os.getcwd() == WORK and os.path.basename(SOURCE) == "code.py" and
            os.path.dirname(SOURCE) == os.path.dirname(WORK) and
            ATTESTATION_PATH == os.path.join(WORK, "hepta-input-attestation.json") and
            INPUT_ROOT == os.path.join(os.path.dirname(WORK), "inputs"),
            "official runner root/code.py, work and private-input layout")
    require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53 and
            sys.float_info.max_exp == 1024, "binary64 numeric-word producer")
    att_raw = read_file(ATTESTATION_PATH, 65536)
    att = unique(att_raw)
    require(att["schema"] == "hepta-colab-private-input-attestation-v1" and
            att["all_file_bytes_verified_before_child"] is True and
            att["all_file_bytes_unchanged_after_child"] is None and
            os.path.abspath(att["input_root"]) == INPUT_ROOT, "before-child attestation")
    inventory = att["files"]
    require(type(inventory) is list and 1 <= len(inventory) <= 16 and
            len({x["name"] for x in inventory}) == len(inventory), "private inventory")
    declared = {x["name"]: x for x in inventory}
    require(all(set(x) == {"name", "bytes", "sha256"} and type(x["bytes"]) is int and
                0 < x["bytes"] <= 4 << 20 and
                re.fullmatch(r"[a-f0-9]{64}", x["sha256"]) for x in inventory) and
            sum(x["bytes"] for x in inventory) == att["total_bytes"] <= 8 << 20,
            "formal file/total input bounds")
    batch_raw = read_file(os.path.join(INPUT_ROOT, "BATCH.json"), 4 << 20,
                          declared["BATCH.json"], True)
    batch = unique(batch_raw)
    phase = batch["phase"]
    names = {"BATCH.json", "CODE.zip", "PAYLOAD.zip"}
    if phase == "audit":
        names |= {"GLOBAL_SEAL.json", "CANDIDATES.zip"}
    require(phase in ("construct", "audit") and set(declared) == names,
            "disjoint phase private input namespace")
    require(batch["schema"] == "fixed-c-batch-v2" and batch["event"] == EVENT and
            batch["master_metadata_sha256"] == MASTER_SHA and
            batch["request_id"] == att["router_binding"]["task_id"] != OLD_TASK,
            "new frozen event and formal task binding")
    index = batch["batch_index"]
    require(type(index) is int and 0 <= index < 20, "batch axis")
    cases = batch["cases"]
    require([x["index"] for x in cases] == list(range(index * 16, min(305, (index + 1) * 16))),
            "fixed 305 case partition")
    own_source = read_file(SOURCE, 1 << 20)
    source_sha = sha(own_source)
    require(source_sha == batch["entry_sha256"], "fixed child source identity")
    code_raw = read_file(os.path.join(INPUT_ROOT, "CODE.zip"), 1 << 20,
                         declared["CODE.zip"], True)
    require(sha(code_raw) == CODE_ZIP_SHA256 == batch["code_zip_sha256"],
            "immutable scientific module bundle")
    code = zipfile.ZipFile(io.BytesIO(code_raw))
    infos = code.infolist()
    require(len(infos) == len(CODE_NAMES) and set(code.namelist()) == CODE_NAMES and
            not code.comment and all(i.compress_type == zipfile.ZIP_STORED and
            not i.flag_bits & 1 and not i.is_dir() and
            stat.S_ISREG(i.external_attr >> 16) and i.file_size <= 65536
            for i in infos), "exact code bundle namespace")
    loaded = {}
    order = ("terminal_box", "fixed_path", "path_reference", "stage_format",
             "stage_science", "colab_private_protocol")
    for name in order:
        raw = code.read(name + ".py")
        if name == "colab_private_protocol":
            require(sha(raw) == OFFICIAL_SHA, "unchanged official resource verifier")
        module = types.ModuleType(name)
        module.__file__ = "<fixed-C:" + name + ".py>"
        sys.modules[name] = module
        exec(compile(raw, module.__file__, "exec"), module.__dict__)
        loaded[name] = {"bytes": len(raw), "sha256": sha(raw)}
    sf, science = sys.modules["stage_format"], sys.modules["stage_science"]
    official = sys.modules["colab_private_protocol"]
    resource_raw = read_file(RESOURCE_PATH, 65536)
    resources = unique(resource_raw)
    identity = {k: att[k] for k in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    official.verify_resource_receipt(resources, identity | {"code_sha256": source_sha})
    require(resources["pid"] == os.getpid() and
            resources["source_imports_before_limits"] is False, "same limited scientific child")
    require(sorted(os.sched_getaffinity(0)) == resources["affinity"] and
            os.nice(0) >= 15, "live single-core low priority")
    for label, kind in (("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS),
                        ("FSIZE", resource.RLIMIT_FSIZE), ("NOFILE", resource.RLIMIT_NOFILE),
                        ("CORE", resource.RLIMIT_CORE)):
        require(list(resource.getrlimit(kind)) == resources["actual_rlimits"][label],
                "live unchanged resource limit " + label)

    candidates, release = {}, None
    if phase == "audit":
        seal_raw = read_file(os.path.join(INPUT_ROOT, "GLOBAL_SEAL.json"), 4 << 20,
                             declared["GLOBAL_SEAL.json"], True)
        require(sf.pin(seal_raw) == batch["global_seal"], "exact prereleased global seal")
        seal = sf.unique_json(seal_raw)
        require(seal["schema"] == "fixed-c-global-candidate-seal-v2" and
                seal["event"] == EVENT and seal["master_metadata_sha256"] == MASTER_SHA and
                seal["unknown_jobs"] == [] and seal["all_305_cases_sealed"] is True and
                len(seal["batches"]) == 20 and
                [x["index"] for x in seal["cases"]] == list(range(305)),
                "all candidates sealed before evaluation-law access")
        frozen_batch = seal["batches"][index]
        require(frozen_batch["batch_index"] == index and
                frozen_batch["request_id"] != OLD_TASK, "candidate batch seal axis")
        candidate_raw = read_file(os.path.join(INPUT_ROOT, "CANDIDATES.zip"), 4 << 20,
                                  declared["CANDIDATES.zip"], True)
        require(sf.pin(candidate_raw) == frozen_batch["artifact"], "sealed result archive")
        archive = sf.safe_zip(candidate_raw, sf.OUTPUT_CAP)
        report = sf.unique_json(archive.read("BATCH_RESULT.json"))
        require(report["phase"] == "construct" and report["batch_index"] == index and
                report["all_declared_cases_recorded"] is True and
                [x["index"] for x in report["cases"]] == [x["index"] for x in cases],
                "complete candidate batch outcomes")
        require(set(archive.namelist()) ==
                {"BATCH_RESULT.json", *(x["member"] for x in report["cases"])},
                "sealed result member namespace")
        for row, case in zip(report["cases"], cases):
            frozen = seal["cases"][case["index"]]
            require(row == frozen["record"] and row["case_id"] == case["case_id"],
                    "global per-case raw identity")
            raw = sf.checked(archive.read(row["member"]), row["compressed"])
            expanded = sf.inflate(raw, sf.CASE_JSON_CAP)
            require(len(expanded) == row["raw_json_bytes"], "sealed case inflation size")
            require(sf.pin(expanded) == frozen["expanded_json"], "globally sealed full case bytes")
            candidates[case["index"]] = raw
            del expanded
        release = {"global_seal": sf.pin(seal_raw),
                   "candidate_artifact": sf.pin(candidate_raw),
                   "all_case_byte_pins_verified_before_law_read": True}
    PAYLOAD_RELEASED = True
    payload_raw = read_file(os.path.join(INPUT_ROOT, "PAYLOAD.zip"), 4 << 20,
                            declared["PAYLOAD.zip"], True)
    payload = sf.Payload(payload_raw)
    expected_objects = {x["object"] for case in cases for x in
                        case["candidate_files" if phase == "construct" else "evaluation_files"].values()}
    require(set(payload.archive.namelist()) == expected_objects, "exact phase payload objects")
    max_cpu = min(40.0, float(resource.getrlimit(resource.RLIMIT_CPU)[0]) - 5.0)

    def work():
        if time.process_time() >= max_cpu:
            raise sf.WorkBudgetExceeded("fixed CPU result-reserve threshold")
        if time.monotonic() - START_WALL >= 50.0:
            raise sf.WorkBudgetExceeded("fixed wall result-reserve threshold")

    def soft_cpu(_sig, _frame):
        raise sf.WorkBudgetExceeded("formal CPU soft limit")

    signal.signal(signal.SIGXCPU, soft_cpu)
    counts = dict(eta_requested=0, eta_returned=0, eta_verified=0,
                  fixed_path_forward_requested=0, fixed_path_forward_completed=0,
                  history_forward_requested=0, history_forward_completed=0,
                  history_policy_audits=0, saved_eta_witness_checks=0, sealed_candidate_JSON_decodes=0,
                  Actor=0, Bellman_max_DP=0, new_worlds=0)
    output = sf.Output()
    stopped = False
    for case in cases:
        begin = time.process_time()
        common = {"index": case["index"], "case_id": case["case_id"], "group": case["group"],
                  "split": case["split"], "phase": phase}
        try:
            if stopped:
                value = common | {"outcome": "NOT_ATTEMPTED_RESOURCE"}
            else:
                work()
                if phase == "construct":
                    value = science.construct(case, payload, work, counts)
                else:
                    sealed_candidate = sf.unique_json(sf.inflate(candidates[case["index"]], sf.CASE_JSON_CAP))
                    counts["sealed_candidate_JSON_decodes"] += 1
                    value = science.evaluate(case, sealed_candidate, payload, work, counts)
                    del sealed_candidate
                if value.get("outcome") == "INCOMPLETE":
                    stopped = True
        except sf.WorkBudgetExceeded as exc:
            stopped = True
            value = common | {"outcome": "FAILED_RESOURCE", "error": str(exc)[:1024]}
        except (Exception, MemoryError) as exc:
            value = common | {"outcome": "FAILED_CONTRACT_OR_ARITHMETIC",
                               "error_type": type(exc).__name__, "error": str(exc)[:1024],
                               "traceback": traceback.format_exc()[-4096:]}
        value["case_cpu_seconds_before_encoding"] = time.process_time() - begin
        administrative = value["outcome"].startswith(("FAILED_", "NOT_ATTEMPTED"))
        try:
            output.add_case(case["index"], value, administrative=administrative)
        except (Exception, MemoryError) as exc:
            failure = common | {"outcome": "FAILED_OUTPUT_CAP",
                                 "original_outcome": value["outcome"],
                                 "error_type": type(exc).__name__, "error": str(exc)[:1024]}
            output.add_case(case["index"], failure, administrative=True)
            stopped = True
    report = dict(schema="fixed-c-batch-result-v2", event=EVENT, phase=phase,
                  batch_index=index, request_id=batch["request_id"],
                  master_metadata_sha256=MASTER_SHA, batch_input=sf.pin(batch_raw),
                  payload_input=sf.pin(payload_raw), entry_sha256=source_sha,
                  modules=loaded, all_declared_cases_recorded=True,
                  global_release=release, counts=counts,
                  payload_reads=payload.reads, payload_bytes_read=payload.bytes,
                  scientific_JSON_objects_decoded=payload.decoded,
                  source_open_audit=OPEN_LOG,
                  input_attestation_sha256=sha(att_raw), resources_sha256=sha(resource_raw),
                  resource_summary={k: resources[k] for k in (
                      "profile", "actual_rlimits", "affinity", "nice", "python", "pid")},
                  runtime_identity_sha256=sha(sf.raw_json(identity)),
                  cpu_seconds_before_final_archive=time.process_time(),
                  wall_seconds_before_final_archive=time.monotonic() - START_WALL,
                  max_rss_units="Linux KiB", max_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  full_wrapper_cost_required=True, case_times_exclude_shared_read_and_output_cost=True)
    require([x["index"] for x in output.records] == [x["index"] for x in cases],
            "complete output case axis")
    saved = output.finish(report, OUTPUT_PATH)
    print(json.dumps({"event": EVENT, "phase": phase, "batch_index": index,
                      "output": saved, "cpu_seconds_after_output": time.process_time(),
                      "wall_seconds_after_output": time.monotonic() - START_WALL,
                      "formal_process_termination_still_required": True}))


if __name__ == "__main__":
    main()
