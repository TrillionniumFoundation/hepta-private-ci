"""Six new real-filesystem cases for the V2 OS-release adapter; no owner main."""
import argparse
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sys
import tempfile
import time

OWNER_SHA = "db7572ba71bb61c0ae45d1c6bec3ad4db91862ed73d757eb6d9f0401f0d6191e"
OWNED_SHA = "bfb4386e590925cd5096677d524639468f72c64ea786cfac0984df577681dba9"
PAYLOAD = b'ID=ubuntu\nVERSION_ID="24.04"\n'
EXPECTED = [
    ("regular", None), ("relative_vendor_link", None), ("absolute_vendor_link", None),
    ("unapproved_link", "OS_RELEASE_LINK_TARGET"),
    ("vendor_is_other_link", "OS_RELEASE_RESOLVED_TARGET"),
    ("target_changed_after_read", "OS_RELEASE_TARGET_CHANGED"),
]

def pin(path):
    raw = path.read_bytes()
    if len(raw) > 65536:
        raise ValueError("SOURCE_CAP")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    sys.dont_write_bytecode = True
    start = time.monotonic()
    def wall_expired(_signum, _frame):
        raise TimeoutError("CONTROL_WALL")
    signal.signal(signal.SIGALRM, wall_expired)
    signal.setitimer(signal.ITIMER_REAL, 5.0)
    result = {"schema": "pft.rankone.actions-os-release-controls.v2",
        "completed": False, "cases": [], "helper_attempted": 0, "helper_returned": 0,
        "expected_helper_rejections": 0, "baseline_nofollow_attempted": 0,
        "baseline_nofollow_eloop": 0, "owner_main_calls": 0, "child_processes": 0,
        "model_or_supply_calls": 0, "errors": []}
    work = None
    try:
        if sys.platform != "linux":
            raise ValueError("LINUX_REQUIRED")
        source = Path(args.source).resolve(strict=True)
        before = {n: pin(source / n) for n in ("actions_once.py", "actions_owned_children.py")}
        if before["actions_once.py"]["sha256"] != OWNER_SHA:
            raise ValueError("OWNER_PIN")
        if before["actions_owned_children.py"]["sha256"] != OWNED_SHA:
            raise ValueError("OWNED_PIN")
        if "actions_owned_children" in sys.modules:
            raise ValueError("OWNED_ALREADY_IMPORTED")
        result["source_before"] = before
        spec = importlib.util.spec_from_file_location("pft_actions88_os_release_control_owner", source / "actions_once.py")
        owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(owner)
        real_read = owner.read
        fd_before = len(os.listdir("/proc/self/fd"))
        work = Path(tempfile.mkdtemp(prefix="fixtures-", dir=out))
        for index, (name, rejection) in enumerate(EXPECTED):
            if time.monotonic() - start >= 5:
                raise ValueError("CONTROL_WALL")
            case = {"name": name, "expected_rejection": rejection, "returned": False,
                    "rejected": False, "passed": False}
            result["cases"].append(case)
            folder = work / str(index)
            (folder / "etc").mkdir(parents=True)
            (folder / "usr/lib").mkdir(parents=True)
            entry, vendor = folder / "etc/os-release", folder / "usr/lib/os-release"
            vendor.write_bytes(PAYLOAD)
            if name == "regular":
                entry.write_bytes(PAYLOAD)
            elif name == "absolute_vendor_link":
                entry.symlink_to(vendor)
            elif name == "unapproved_link":
                (folder / "other").write_bytes(PAYLOAD)
                entry.symlink_to("../other")
            else:
                entry.symlink_to("../usr/lib/os-release")
            if name == "vendor_is_other_link":
                vendor.unlink()
                (folder / "usr/lib/other").write_bytes(PAYLOAD)
                vendor.symlink_to("other")
            owner.RESULT = {"io": {}}
            if name == "relative_vendor_link":
                result["baseline_nofollow_attempted"] += 1
                try:
                    real_read(entry, 65536)
                except OSError as error:
                    if error.errno != errno.ELOOP:
                        raise
                    result["baseline_nofollow_eloop"] += 1
                else:
                    raise ValueError("BASELINE_MUST_REJECT_SYMLINK")
            if name == "target_changed_after_read":
                def changed(path, cap, *a, **kw):
                    returned = real_read(path, cap, *a, **kw)
                    replacement = vendor.with_name("replacement")
                    replacement.write_bytes(PAYLOAD)
                    os.replace(replacement, vendor)
                    return returned
                owner.read = changed
                case["fault_injection"] = "real read followed by an actual fixture inode replacement"
            result["helper_attempted"] += 1
            try:
                raw, observed = owner.read_os_release(entry, vendor)
                case["returned"] = True
                result["helper_returned"] += 1
                case["returned_identity"] = observed
                case["passed"] = rejection is None and raw == PAYLOAD and observed == {
                    "bytes": len(PAYLOAD), "sha256": hashlib.sha256(PAYLOAD).hexdigest()}
            except ValueError as error:
                case["rejected"] = True
                case["rejection"] = str(error)
                case["passed"] = rejection is not None and str(error) == rejection
                if case["passed"]:
                    result["expected_helper_rejections"] += 1
            finally:
                owner.read = real_read
                case["partial_owner_record"] = owner.RESULT
            if not case["passed"]:
                raise ValueError("CONTROL_CASE_FAILED")
        result["fd_count_before"] = fd_before
        result["fd_count_after"] = len(os.listdir("/proc/self/fd"))
        result["source_after"] = {n: pin(source / n) for n in before}
        if result["source_after"] != before:
            raise ValueError("SOURCE_CHANGED")
        if result["fd_count_after"] != fd_before:
            raise ValueError("FD_COUNT_CHANGED")
        if (result["helper_attempted"], result["helper_returned"],
            result["expected_helper_rejections"], result["baseline_nofollow_attempted"],
            result["baseline_nofollow_eloop"]) != (6, 3, 3, 1, 1):
            raise ValueError("CONTROL_COUNTS")
        result["completed"] = True
    except BaseException as error:
        result["errors"].append({"type": type(error).__name__,
            **({"code": str(error)[:128]} if isinstance(error, ValueError) else {}),
            **({"errno": error.errno} if isinstance(error, OSError) else {})})
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        if work is not None:
            try:
                shutil.rmtree(work)
            except BaseException as error:
                result["completed"] = False
                result["errors"].append({"stage": "fixture_cleanup", "type": type(error).__name__})
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result["cost_before_output"] = {"wall_seconds": time.monotonic()-start,
            "user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
            "maxrss_kib": usage.ru_maxrss}
        raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        if len(raw) > 65536:
            raise ValueError("CONTROL_OUTPUT_CAP")
        with (out / "CONTROLS_V2.json").open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
    return 0 if result["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
