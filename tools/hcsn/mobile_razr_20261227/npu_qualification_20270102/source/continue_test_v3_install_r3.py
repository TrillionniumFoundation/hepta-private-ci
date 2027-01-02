#!/usr/bin/env python3
"""One fixed continuation after the observed Android16 argument-parser failure.

Executes the unchanged frozen 032 installer only when root passes --install-once.
The sole command delta removes its last standalone "-"; the same checked APK FD
remains stdin. Original failures stay immutable. The original kernel flock gets
at most 8 seconds of acquisition waiting; no phone command is retried.
"""
from pathlib import Path
import argparse
import hashlib
import importlib
import json
import os
import re
import stat
import sys
import time

ROOT = Path("/home/qq/hepta-razr-d1b5e200-npu-groups-r1")
HERE = ROOT / "instrumentation-owner-operator032-wireless-r1"
BASE = ROOT / "instrumentation-owner-operator-source-r3"
OWN = Path("/home/qq/hepta-razr-7981e29f-npu-grouped-r1")
BASE_SHA = "260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219"
OVERLAY_SHA = "2e2fd041820b41348fc80802d707eb8217d548b8782552338a50e2f3b16fa7e5"
INPUT = ROOT / "OWNER-OPERATOR032-WIRELESS.INSTALL.private.json"
INPUT_SHA = "efa75bbfe95bf5c9c2a8ae2c6f82587a69151f3fa869c6eeb2e60942dfd16f87"
FAILURE = {"path": str(ROOT / "test-v3-install032-7981e29f-once-r1/RESULT.json"),
           "bytes": 121476, "sha256": "4ea07bfd7ede32d29f7152c45694d759db6e28bb4a509a004917ed2807672078"}
DIAGNOSIS = {"path": str(OWN / "install-diagnosis-r1/RESULT.json"), "bytes": 12899,
             "sha256": "154fb5f8188ba1cfdd8f1f331681c2b9f2ce19a328e5fa651b174528cd87ec0f"}
STDERR = {"path": str(ROOT / "test-v3-install032-7981e29f-once-r1/install.stderr"),
          "bytes": 1087, "sha256": "19e35c7465ba43c7c499ce999c08de9bb237934253f1951b26961c0a96e6001f"}
LOCK_FAILURE = {"path": str(ROOT / "test-v3-install032-7981e29f-once-r2/RESULT.json"),
                "bytes": 2084, "sha256": "0dfc23b725a80300a6eda5cf5cbb45dcc7f7debadcec0f9cea4ed3bba64d0f09"}
NAME = "test-v3-install032-7981e29f-once-r3"
OLD_TEST = "7ae23e2f2855fdaba1fe321cb1f7ae33029ca236629641a125d2b2c98cc69ac3"
TEST = "org.trillionnium.hepta.npuqualification"
APK = {"path": str(ROOT / "instrumentation-sign-r3/hepta-npu-qualification-r3.apk"),
       "bytes": 541276, "sha256": "430a807ad913436c714d6af52b8a59f10882df5258074cc4577f6181e895d1f1"}
OLD_COMMAND = ["cmd", "package", "install", "-t", "-r", "--user", "0",
               "--pkg", TEST, "-S", "541276", "-"]

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def read(path, digest, size=None):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1, "canonical original regular source required")
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k)
             for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))
         and hashlib.sha256(raw).hexdigest() == digest
         and (size is None or len(raw) == size), "exact frozen bytes required: " + str(path))
    return raw

def pinned(ref):
    return read(ref["path"], ref["sha256"], ref["bytes"])

def predecessors():
    lock_failed = json.loads(pinned(LOCK_FAILURE))
    need(lock_failed.get("passed") is False and lock_failed.get("commands") == []
         and lock_failed.get("install_attempted") is False
         and lock_failed.get("native_execution_started") is False
         and lock_failed.get("error") == "BlockingIOError: [Errno 11] Resource temporarily unavailable",
         "preserve exact lock-before-phone r2 failure")
    failed = json.loads(pinned(FAILURE))
    error = pinned(STDERR).decode()
    need(failed.get("passed") is False and failed.get("install_attempted") is True
         and failed.get("test_installed") is False
         and failed.get("install_outcome") == "UNKNOWN_UNTIL_OBSERVED"
         and failed.get("error") == "RuntimeError: package manager success required",
         "retain exact original failed result")
    call = failed["install_command"]
    need(call["returncode"] == 255 and call["stderr"] == STDERR
         and call["stdout"]["bytes"] == 0
         and "IllegalArgumentException: Unknown option -\n" in error
         and "PackageManagerShellCommand.makeInstallParams" in error,
         "exact original command-parser rejection")
    read(call["stdout"]["path"], call["stdout"]["sha256"], 0)
    observed = json.loads(pinned(DIAGNOSIS))
    need(observed.get("schema") == "hepta.npu-install-observation.v1"
         and observed.get("passed") is True and observed.get("install_calls") == 0
         and observed.get("UI_inputs") == 0, "original read-only reconciliation")
    need(observed["sha256_output"] == OLD_TEST + "  " + observed["apk_path"] + "\n",
         "old test-v2 APK positively observed")
    versions = "\n".join(observed["version_lines"])
    need(re.search(r"\bversionCode=2(?:\s|$)", versions) is not None
         and "versionName=npu-qualification-r2" in versions, "old version positively observed")
    return failed, observed

def load_installer():
    checked = []
    basis = json.loads(read(BASE / "SOURCE-MANIFEST.json", BASE_SHA))
    for row in basis["sources"]:
        if str(row.get("path", "")).endswith(".py"):
            p = Path(row["path"])
            need(p.parent == BASE, "frozen r3 helper directory")
            read(p, row["sha256"], row["bytes"])
            checked.append(str(p))
    manifest = json.loads(read(HERE / "SOURCE-MANIFEST.json", OVERLAY_SHA))
    need(manifest["schema"] == "hepta.numeric032.wireless-overlay.v1"
         and manifest["original_r3_manifest_sha256"] == BASE_SHA
         and manifest["native_jni_sdk_or_test_apk_rebuilt"] is False,
         "original reviewed overlay")
    sources = {}
    for row in manifest["sources"]:
        p = HERE / row["name"]
        need(p.parent == HERE, "original overlay source directory")
        sources[p.name] = read(p, row["sha256"], row["bytes"])
        checked.append(str(p))
    sys.path[:0] = [str(HERE), str(BASE)]
    for name in ("operator_common", "qualification_contract", "wireless_transport"):
        mod = importlib.import_module(name)
        need(Path(mod.__file__).resolve() == HERE / (name + ".py"), "unchanged overlay import")
    path = HERE / "install_test_v3.py"
    namespace = {"__name__": "reviewed_original_installer", "__file__": str(path)}
    exec(compile(sources[path.name], str(path), "exec"), namespace)
    original_command = namespace["install_command"]
    need(original_command(APK) == OLD_COMMAND, "exact old command before one-token correction")
    def corrected_command(apk):
        need(apk == APK and original_command(apk) == OLD_COMMAND,
             "same test-v3 artifact and original command required")
        return OLD_COMMAND[:-1]
    namespace["install_command"] = corrected_command
    original_run = namespace["run"]
    real_fcntl = namespace["fcntl"]
    lock_report = {"maximum_wait_seconds": 8.0, "attempts": 0, "acquired": False,
                   "phone_command_retries": 0, "owner_observations": []}
    expected_lock_path = [None]
    def owners(fd):
        st = os.fstat(fd)
        key = (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
        report = {"host_monotonic": time.monotonic(), "inode": st.st_ino,
                  "device_major": key[0], "device_minor": key[1], "owners": []}
        try:
            with open("/proc/locks", "r") as stream:
                raw = stream.read(262145)
            need(len(raw) <= 262144, "bounded kernel lock diagnostic")
            for line in raw.splitlines():
                fields = line.split()
                for i, value in enumerate(fields):
                    match = re.fullmatch(r"([0-9a-fA-F]+):([0-9a-fA-F]+):([0-9]+)", value)
                    if match and (int(match[1], 16), int(match[2], 16), int(match[3])) == key:
                        report["owners"].append({"record": line, "host_pid": fields[i-1]})
        except Exception as error:
            report["diagnostic_error"] = type(error).__name__ + ": " + str(error)
        return report
    class WaitForOriginalFlock:
        def __getattr__(self, name):
            return getattr(real_fcntl, name)
        def flock(self, fd, operation):
            # This proxy is installed only in the original installer namespace.
            # Other modules and every phone subprocess retain their old behavior.
            if operation != (real_fcntl.LOCK_EX | real_fcntl.LOCK_NB):
                return real_fcntl.flock(fd, operation)
            st = os.fstat(fd)
            path = Path(expected_lock_path[0])
            current = path.lstat()
            need(path.resolve() == path and stat.S_ISREG(current.st_mode)
                 and (st.st_dev, st.st_ino) == (current.st_dev, current.st_ino),
                 "only the original checked operation-lock inode may be waited on")
            began = time.monotonic()
            deadline = began + 8.0
            while True:
                lock_report["attempts"] += 1
                try:
                    value = real_fcntl.flock(fd, operation)
                    lock_report.update(acquired=True, elapsed_seconds=time.monotonic()-began)
                    lock_report["owner_observations"].append(owners(fd))
                    return value
                except BlockingIOError:
                    if lock_report["attempts"] == 1:
                        lock_report["owner_observations"].append(owners(fd))
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        lock_report.update(elapsed_seconds=time.monotonic()-began)
                        lock_report["owner_observations"].append(owners(fd))
                        raise
                    time.sleep(min(0.2, remaining))
    namespace["fcntl"] = WaitForOriginalFlock()
    def continued_run(cfg, out):
        predecessors()
        expected_lock_path[0] = cfg["lock"]["path"]
        result = original_run(cfg, out)
        result["bounded_lock_continuation"] = {"original_lock_failure": LOCK_FAILURE,
            "original_failure_rewritten": False, "kernel_flock_only": True,
            "original_lock_identity_checks_preserved": True, **lock_report}
        result["observed_parser_failure_continuation"] = {
            "original_failure": FAILURE, "original_stderr": STDERR, "read_only_reconciliation": DIAGNOSIS,
            "original_failure_rewritten": False, "command_before": OLD_COMMAND,
            "command_after": OLD_COMMAND[:-1], "only_final_standalone_dash_removed": True,
            "original_checked_apk_fd_still_stdin": True, "automatic_retry": False}
        return result
    namespace["run"] = continued_run
    return namespace, checked

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-sha256", required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-host", action="store_true")
    mode.add_argument("--install-once", action="store_true")
    args = p.parse_args()
    need(not sys.flags.optimize, "assertions enabled")
    os.umask(0o077)
    sys.dont_write_bytecode = True
    need(Path(__file__).resolve().parent == OWN, "fixed dedicated continuation directory")
    read(Path(__file__).resolve(), args.source_sha256)
    predecessors()
    namespace, checked = load_installer()
    cfg = json.loads(read(INPUT, INPUT_SHA))
    if args.check_host:
        def forbid(event, _):
            if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec"):
                raise RuntimeError("HOST check forbids process execution")
        sys.addaudithook(forbid)
        namespace["host_contract"](cfg, require_installed=False)
        need(namespace["install_command"](APK) == OLD_COMMAND[:-1], "exact corrected command")
        with namespace["verified_apk_input"](APK) as stream:
            need(stream.tell() == 0 and len(stream.read()) == APK["bytes"], "same verified stdin descriptor")
        report = {"schema": "hepta.test-v3.stdin-parser-continuation-host.v1", "passed": True,
                  "phone_operations": 0, "install_invocations": 0, "source_sha256": args.source_sha256,
                  "verified_source_count": len(checked), "original_failure": FAILURE, "reconciliation": DIAGNOSIS,
                  "command_delta": {"before": OLD_COMMAND, "after": OLD_COMMAND[:-1]},
                  "original_installer_function_source_unchanged": True, "no_sdk_or_apk_rebuild": True, "kernel_flock_maximum_wait_seconds": 8.0,
                  "phone_command_retries": 0, "original_lock_failure": LOCK_FAILURE,
                  "future_operation_directory": str(ROOT / NAME)}
        out = OWN / "prepare-install-r3"
        out.mkdir(mode=0o700, exist_ok=False)
        raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
        with (out / "RESULT.json").open("xb") as f:
            f.write(raw)
        print(json.dumps({"passed": True, "result": str(out / "RESULT.json"),
                          "sha256": hashlib.sha256(raw).hexdigest(), "phone_operations": 0}), flush=True)
        return 0
    need(not (ROOT / NAME).exists(), "fixed continuation attempt already exists; never retry")
    sys.argv = [str(HERE / "install_test_v3.py"), "--input", str(INPUT),
                "--input-sha256", INPUT_SHA, "--name", NAME, "--install-once"]
    return namespace["main"]()

if __name__ == "__main__":
    raise SystemExit(main())
