"""One bounded stage; source custody precedes candidate imports."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

START = time.monotonic()
CPU = time.process_time()
C = None
ROOT = None
OUT = None
P = None
PROTO_PIN = None
STAGE = None


def expire(signum, frame):
    raise TimeoutError("fixed stage wall trigger")


def bootstrap(stage):
    global C, ROOT, OUT, P, PROTO_PIN, STAGE
    STAGE = stage
    ROOT = Path(sys.argv[1])
    path = ROOT / "PROTOCOL_R1.private.json"
    with path.open("rb") as stream:
        raw = stream.read((4 << 20) + 1)
    if len(raw) > 4 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("exact runtime protocol")
    P = json.loads(raw)
    wanted = P["files"]["source/native_common.py"]
    common = (ROOT / "source/native_common.py").read_bytes()
    if len(common) != wanted["bytes"] or hashlib.sha256(common).hexdigest() != wanted["sha256"]:
        raise ValueError("pinned helper before import")
    sys.path.insert(0, str(ROOT / "source"))
    import native_common
    C = native_common
    PROTO_PIN = C.pin(raw)
    C.need(P["schema"] == "hepta.prior-migration.runtime.r1" and
           stage in P["stages"] and P["execution_identity"]["run_attempt"] == "1",
           "explicit original execution identity")
    limits = P["stages"][stage]
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits["cpu_soft_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (70 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.signal(signal.SIGALRM, expire)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL,
                     max(.001, limits["wall_trigger_seconds"] - (time.monotonic() - START)))
    with open("/proc/self/cgroup", "rb") as stream:
        process_group = stream.read(4097)
    expected_group = "0::/system.slice/hepta-prior-r1-" + stage + "-" + P["execution_identity"]["run_id"] + "-1.service\n"
    C.need(process_group == expected_group.encode(), "stage belongs to original named service")
    C.need(resource.getrlimit(resource.RLIMIT_CPU) == tuple(limits["cpu_soft_hard_seconds"]) and
           resource.getrlimit(resource.RLIMIT_AS) == (limits["address_space_bytes"],) * 2,
           "actual process resource installation")
    C.need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
           "fresh isolated no-site interpreter")
    C.need(not sys.getprofile() and not sys.gettrace(), "no ambient instrumenter")
    OUT = Path(P["work"]) / "stages" / stage
    OUT.mkdir(mode=0o700)
    (OUT / "raw").mkdir(mode=0o700)
    C.save(OUT / "raw/INTENT.private.json", {
        "stage": stage, "protocol": PROTO_PIN, "limits": limits,
        "execution_identity": P["execution_identity"], "automatic_retries": 0})
    C.save(OUT / "raw/SOURCE_BEFORE.private.json", C.guard_inputs(ROOT, P, PROTO_PIN))
    compiler = Path(P["compiler_source_root"])
    index = C.read_regular(ROOT / "inputs/COMPILER_SOURCE_INVENTORY.json")
    C.save(OUT / "raw/COMPILER_BEFORE.private.json", C.guard_compiler(compiler, index))
    environment = C.strict_json(C.read_regular(ROOT / "FROZEN_ENVIRONMENT_R1.private.json"))
    modules = C.preload_official(compiler)
    C.save(OUT / "raw/ENVIRONMENT_BEFORE.private.json",
           C.audit_environment(environment, compiler, ROOT, P))
    C.need(os.statvfs(OUT).f_bavail * os.statvfs(OUT).f_frsize >= 1 << 30,
           "one GiB actual free capacity")
    return modules


def finish(result):
    raw_root = OUT / "raw"
    C.save(raw_root / "SOURCE_AFTER.private.json", C.guard_inputs(ROOT, P, PROTO_PIN))
    index = C.read_regular(ROOT / "inputs/COMPILER_SOURCE_INVENTORY.json")
    compiler = Path(P["compiler_source_root"])
    C.save(raw_root / "COMPILER_AFTER.private.json", C.guard_compiler(compiler, index))
    environment = C.strict_json(C.read_regular(ROOT / "FROZEN_ENVIRONMENT_R1.private.json"))
    C.save(raw_root / "ENVIRONMENT_AFTER.private.json",
           C.audit_environment(environment, compiler, ROOT, P))
    result.update(schema="hepta.prior-migration.stage-result.r1", status="passed",
                  stage=STAGE, protocol=PROTO_PIN, actual_pid=os.getpid(),
                  elapsed_prepublication_seconds=time.monotonic() - START,
                  CPU_prepublication_seconds=time.process_time() - CPU,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  new_statistical_samples=0, model_training=0, owner_calls=0)
    C.save(raw_root / "RESULT.json", result)
    archive = C.archive_closed(raw_root, OUT / "STAGE_RAW.zip")
    C.save(OUT / "CLOSED.json", {
        "result": C.file_pin(raw_root / "RESULT.json"), "archive": archive,
        "requires_original_outer_exit_zero_and_no_FAILURE": True})
    C.fsync_directory(OUT)
    C.need(time.monotonic() - START < P["stages"][STAGE]["wall_trigger_seconds"],
           "stage wall after result, archive and fsync")
    print(C.encode({"stage": STAGE, "result": C.file_pin(raw_root / "RESULT.json"),
                    "archive": archive["archive"]}).decode(), end="", flush=True)
    C.need(time.monotonic() - START < P["stages"][STAGE]["wall_trigger_seconds"],
           "stage wall after stdout publication")


def fail(error):
    if C is not None and OUT is not None:
        try:
            C.save(OUT / "FAILURE.json", {
                "stage": STAGE, "type": type(error).__name__, "message": str(error),
                "traceback": traceback.format_exc(),
                "wall_seconds": time.monotonic() - START})
            C.fsync_directory(OUT)
        except BaseException:
            pass
    traceback.print_exc()
