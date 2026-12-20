"""ROOT bounded invocation of the frozen, saved-only complete T56 reader."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types

PINS = {
    "full_reception/audit_saved_originals.py": (14660, "ef1cc9cf19a446d90afc0869eb6d8fdddab313af04ac2dbe7fa3078f949e0915"),
    "reception_pack_preparation/INPUT.json": (23939, "b9a3e1226b6f6b92c00695a02fb624b11d4c1aed89a77169e88e2ed079a7113f"),
    "NORMAL_SCIENCE_TERMINAL.json": (730, "9578a398bb1e9a2947da5a177e4a3359a8f28e1fdaeb32d63e759ae525619508"),
}


def need(value, name):
    if not value:
        raise ValueError(name)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("T56_saved_audit_alarm30")))
    signal.alarm(30)
    for kind, target in ((resource.RLIMIT_CPU, (20, 21)),
                         (resource.RLIMIT_AS, (512 << 20, 512 << 20)),
                         (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
                         (resource.RLIMIT_NOFILE, (32, 32)), (resource.RLIMIT_CORE, (0, 0))):
        old = resource.getrlimit(kind)
        hard = target[1] if old[1] == resource.RLIM_INFINITY else min(old[1], target[1])
        soft = min(target[0], hard) if old[0] == resource.RLIM_INFINITY else min(old[0], target[0], hard)
        resource.setrlimit(kind, (soft, hard))
    need(len(sys.argv) == 2, "expected_entry_sha_argument")
    entry = Path(__file__).resolve()
    own = entry.read_bytes()
    need(len(own) <= 16384 and sha(own) == sys.argv[1], "entry_identity")
    base = entry.parent.parent
    files = {}
    for name, (size, digest) in PINS.items():
        raw = (base / name).read_bytes()
        need(len(raw) == size and sha(raw) == digest, "fixed_reader_input_" + name)
        files[name] = raw
    spec = json.loads(files["reception_pack_preparation/INPUT.json"])
    need(len(spec["all_files"]) == 56
         and sum(v["bytes"] for v in spec["all_files"].values()) == 45965732,
         "frozen_complete_T56_scope")
    output = entry.parent / "FULL56_SAVED_AUDIT.json"
    receipt_path = entry.parent / "ROOT_BOUNDED_AUDIT_RECEIPT.json"
    need(not output.exists() and not output.is_symlink()
         and not receipt_path.exists() and not receipt_path.is_symlink(), "fresh_saved_audit_outputs")
    with open("/proc/self/stat", "rb") as f:
        stat_raw = f.read(8193)
    need(len(stat_raw) <= 8192 and b") " in stat_raw, "linux_process_birth")
    birth = int(stat_raw.rsplit(b") ", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
    source_path = base / "full_reception/audit_saved_originals.py"
    module = types.ModuleType("hepta_T56_saved_reader_fixed")
    module.__file__ = str(source_path)
    sys.modules[module.__name__] = module
    exec(compile(files["full_reception/audit_saved_originals.py"], str(source_path), "exec"), module.__dict__)
    module.main()
    report_raw = output.read_bytes()
    report = json.loads(report_raw)
    need(len(report_raw) <= 4 << 20 and report["complete"] is True
         and report["original_files"] == 56 and report["original_bytes"] == 45965732,
         "complete_saved_reader_report")
    for name, raw in files.items():
        need((base / name).read_bytes() == raw, "reader_and_metadata_postidentity")
    need(entry.read_bytes() == own, "entry_postidentity")
    for name, pin in spec["all_files"].items():
        raw = (base / "actual_reception_complete" / name).read_bytes()
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "original_postidentity_" + name)
    wall = time.clock_gettime(time.CLOCK_BOOTTIME) - birth
    need(time.process_time() <= 20.0 and 0 <= wall <= 30.0, "whole_process_end_budget")
    receipt = {"schema": "hepta.T56.saved-audit-bounded-root.v1", "complete": True,
               "entry_sha256": sha(own), "pinned_metadata": PINS,
               "reader_report": {"bytes": len(report_raw), "sha256": sha(report_raw)},
               "all_56_originals_postidentity": True, "new_model_codec_solver_or_exp_log_calls": 0,
               "python": sys.version, "executable": sys.executable,
               "pid": os.getpid(), "linux_process_birth_boottime": birth,
               "cpu_seconds_before_receipt": time.process_time(), "whole_process_wall_seconds": wall,
               "observed_rlimits": {n: list(resource.getrlimit(getattr(resource, "RLIMIT_" + n)))
                                    for n in ("CPU", "AS", "FSIZE", "NOFILE", "CORE")},
               "dedicated_cgroup_claimed": False, "normal_zero_exit_still_required": True,
               "original_unknown_remote_pack_unchanged": True}
    body = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(body) <= 16384, "bounded_receipt")
    with receipt_path.open("xb") as f:
        need(f.write(body) == len(body), "whole_receipt_write")
        f.flush()
        os.fsync(f.fileno())
    need(receipt_path.read_bytes() == body, "receipt_readback")
    need(time.process_time() <= 20.0
         and time.clock_gettime(time.CLOCK_BOOTTIME) - birth <= 30.0, "final_publication_budget")
    signal.alarm(0)
    print(json.dumps({"complete": True, "report_bytes": len(report_raw), "report_sha256": sha(report_raw),
                      "receipt_sha256": sha(body), "cpu_seconds": time.process_time(),
                      "whole_process_wall_seconds": time.clock_gettime(time.CLOCK_BOOTTIME) - birth,
                      "saved_reader_checks": module.CHECKS}, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        signal.alarm(0)
        print(json.dumps({"complete": False, "status": "SAVED_AUDIT_FAILED_OR_PREFIX",
                          "error_type": type(error).__name__, "reason": str(error)[:240],
                          "new_scientific_calls": 0}), flush=True)
        raise SystemExit(1)
