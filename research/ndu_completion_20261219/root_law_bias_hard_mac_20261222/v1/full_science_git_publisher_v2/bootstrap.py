"""Frozen source admission for the two separately authorized Git stages."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

STARTED = time.monotonic_ns()
CPU_STARTED = time.process_time_ns()


def ensure(ok, message):
    if not ok:
        raise RuntimeError(message)


def read_file(path, bound):
    ensure(path.resolve(strict=True) == path, "real_frozen_source_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        ensure(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
               and before.st_size <= bound, "source_regular_bound")
        data = stream.read(bound + 1)
        after = os.fstat(stream.fileno())
    ensure((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
           == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
           and len(data) == before.st_size, "stable_frozen_source")
    return data


def admit(root, expected_sha):
    raw = read_file(root / "SOURCE_FREEZE.json", 65536)
    ensure(hashlib.sha256(raw).hexdigest() == expected_sha, "source_freeze_SHA")
    freeze = json.loads(raw)
    ensure(freeze["schema"] == "hepta.S3.git-publication-source.freeze.v1", "freeze_schema")
    expected = set(freeze["files"]) | {"SOURCE_FREEZE.json"}
    actual = set()
    for base, directories, names in os.walk(root, followlinks=False):
        for name in directories:
            ensure(not Path(base, name).is_symlink(), "source_directory_symlink")
        for name in names:
            actual.add(Path(base, name).relative_to(root).as_posix())
    ensure(actual == expected, "exact_source_inventory")
    total = len(raw)
    for name, pin in freeze["files"].items():
        ensure(re.fullmatch("[A-Za-z0-9_./-]+", name) and not name.startswith("/")
               and all(x not in ("", ".", "..") for x in name.split("/")), "source_name")
        data = read_file(root / name, 65536)
        total += len(data)
        ensure(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"],
               "frozen_source_pin:" + name)
    return total


def main():
    ensure(__debug__ and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
           "require_python_I_S_B_without_O")
    ensure(sys.version_info[:2] == (3, 14) and sys.platform == "linux", "python_linux_contract")
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=("publish", "verify"))
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--publisher-result-sha256")
    args = parser.parse_args()
    ensure(re.fullmatch("[0-9a-f]{40}", args.expected_head)
           and re.fullmatch("[0-9a-f]{64}", args.source_freeze_sha256), "explicit_root_bound_pins")
    ensure((args.mode == "verify") == (args.publisher_result_sha256 is not None),
           "verifier_requires_actual_publisher_result")
    root = Path(__file__).absolute().parent
    admission = admit(root, args.source_freeze_sha256)
    config_data = read_file(root / "CONFIG.json", 65536)
    admission += len(config_data)
    config = json.loads(config_data)
    sys.path.insert(0, str(root / "source"))
    module = importlib.import_module("git_runtime")
    rt = module.Runtime(config, args.mode, args.expected_head, STARTED, CPU_STARTED, admission)
    rt.source_freeze = args.source_freeze_sha256

    def recheck():
        rt.io["source_bootstrap_read"] += admit(root, args.source_freeze_sha256)

    rt.recheck_source = recheck
    body, failure = {}, None
    try:
        if args.mode == "publish":
            body = importlib.import_module("publisher").main(rt, root)
        else:
            body = importlib.import_module("remote_verify").main(
                rt, root, args.publisher_result_sha256)
        recheck()
        rt.check(sweep=True)
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc)}
    result = rt.finish(body, failure)
    rt.check(sweep=True)
    raw = module.encoded(result)
    print(json.dumps({"mode": args.mode, "complete": result["complete"],
                      "result": str(rt.root / "RESULT.json"), "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(),
                      "remote_effect_unknown": result["remote_effect_unknown"]}, sort_keys=True), flush=True)
    rt.check(sweep=True)
    return 0 if failure is None else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"complete": False, "bootstrap_failure": type(exc).__name__,
                          "message": str(exc)}, sort_keys=True))
        raise SystemExit(1)
