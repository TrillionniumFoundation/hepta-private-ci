"""Own one frozen tail/frontier exact-arithmetic menu with bounded failure records."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def err(phase, error):
    record = {"phase": phase, "type": type(error).__name__}
    try:
        record["message"] = str(error)[:4096]
    except BaseException as formatting_error:
        record["message"] = "<error formatting unavailable>"
        record["formatting_error_type"] = type(formatting_error).__name__
    return record


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if len(raw) > 4194304:
        raise ValueError("owner artifact cap")
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise OSError("owner artifact complete readback")
    return pin(raw)


def restrict():
    for kind, limit in ((resource.RLIMIT_FSIZE, 4194304),
                        (resource.RLIMIT_AS, 805306368), (resource.RLIMIT_CPU, 45)):
        soft, hard = resource.getrlimit(kind)
        cap = limit if hard == resource.RLIM_INFINITY else min(limit, hard)
        if soft != resource.RLIM_INFINITY:
            cap = min(cap, soft)
        resource.setrlimit(kind, (cap, cap))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    source = base.parent / "ndu_r372_tail_frontier_v1"
    owner = base / "RUN_OWNER_v1"
    tracked, after, streams, errors = {}, {}, {}, []
    rc, child_started, owner_ready = None, False, False
    began = time.monotonic()
    try:
        owner.mkdir(mode=0o700, exist_ok=False)
        owner_ready = True
        disk = os.statvfs(base)
        if disk.f_bavail * disk.f_frsize < 33554432:
            raise OSError("requires at least 32 MiB available before dispatch")
        python = Path(sys.executable)
        info = python.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1:
            raise ValueError("owned regular single-link interpreter")
        expected_python = {"bytes": 13363368, "sha256": "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"}
        if pin(python.read_bytes()) != expected_python:
            raise ValueError("exact reviewed interpreter identity")
        tracked[str(python)] = expected_python
        tracked[str(Path(__file__).resolve())] = pin(Path(__file__).read_bytes())
        freeze = source / "SOURCE_FREEZE.json"
        raw = freeze.read_bytes()
        if pin(raw)["sha256"] != args.freeze_sha256:
            raise ValueError("external source freeze")
        tracked[str(freeze)] = pin(raw)
        for name, expected in json.loads(raw)["files"].items():
            if Path(name).name != name or name in (".", ".."):
                raise ValueError("flat source name")
            path = source / name
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid():
                raise ValueError("owned regular source")
            content = path.read_bytes()
            if pin(content) != expected:
                raise ValueError("frozen source identity: " + name)
            if path.suffix == ".py":
                ast.parse(content, filename=str(path))
            tracked[str(path)] = expected
        original = base.parent / "ndu_r372_probability_endpoint/actual_v1/RESULT.json"
        saved_metadata = json.loads((source / "MENU.json").read_bytes())["saved_input"]
        expected = {k: saved_metadata[k] for k in ("bytes", "sha256")}
        if pin(original.read_bytes()) != expected:
            raise ValueError("original result identity")
        tracked[str(original)] = expected
        bootstrap = ("import runpy,sys; p=sys.argv[1]; e=sys.argv[2]; "
                     "sys.argv=sys.argv[2:]; sys.path.insert(0,p); runpy.run_path(e,run_name='__main__')")
        argv = [str(python), "-I", "-S", "-B", "-c", bootstrap, str(source),
                str(source / "QUALIFY_TAIL_MENU.py"), "--saved-result", str(original),
                "--freeze-sha256", args.freeze_sha256, "--output", str(base / "actual_v1"), "--execute-frozen-menu"]
        save(owner / "PRE_EXECUTION.json", {"argv": argv, "source_inputs": tracked,
             "timeout_seconds": 60, "normal_provider_qualification": False,
             "available_bytes": disk.f_bavail * disk.f_frsize})
        with (owner / "stdout.bin").open("xb") as out, (owner / "stderr.bin").open("xb") as stderr:
            child_started = True
            proc = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=stderr,
                                  timeout=60, check=False, preexec_fn=restrict, cwd=owner,
                                  env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"})
            rc = proc.returncode
            for handle in (out, stderr):
                handle.flush()
                os.fsync(handle.fileno())
    except BaseException as error:
        errors.append(err("primary", error))
    finally:
        for path in tracked:
            try:
                after[path] = pin(Path(path).read_bytes())
            except BaseException as error:
                after[path] = {"error": type(error).__name__}
                errors.append(err("final_identity:" + path, error))
        for name in ("stdout.bin", "stderr.bin"):
            try:
                path = owner / name
                if path.exists():
                    streams[name] = pin(path.read_bytes())
            except BaseException as error:
                errors.append(err("stream_readback:" + name, error))
    passed = rc == 0 and not errors and tracked == after
    record = {"schema": "ndu.r372.tail-frontier.local-owner.v1", "passed": passed,
              "returncode": rc, "errors": errors, "child_dispatch_attempted": child_started,
              "child_terminal_returned": rc is not None, "source_before": tracked, "source_after": after,
              "source_unchanged": tracked == after, "elapsed_seconds": time.monotonic() - began,
              "timeout_seconds": 60, "normal_provider_qualification": False,
              "new_native_calls": 0, "new_model_training_calls": 0,
              "capture": "ordinary files", "streams": streams}
    receipt_pin = None
    try:
        if not owner_ready:
            raise OSError("owner directory unavailable")
        receipt_pin = save(owner / "OWNER_RECEIPT.json", record)
    except BaseException as error:
        errors.append(err("owner_receipt_write_or_readback", error))
        passed = False
        record.update({"passed": False, "errors": errors})
        if owner_ready:
            try:
                save(owner / "OWNER_FAILURE.json", record)
            except BaseException as fallback:
                errors.append(err("owner_fallback_artifact", fallback))
    try:
        print(json.dumps({"passed": passed, "returncode": rc, "errors": errors,
                          "child_dispatch_attempted": child_started,
                          "source_unchanged": tracked == after, "owner_receipt": receipt_pin},
                         ensure_ascii=False, sort_keys=True), flush=True)
    except BaseException:
        return 1
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
