"""Isolated environment gate for the unchanged storage qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("child metadata limit")
    with path.open("xb") as stream:
        stream.write(raw)


def environment(torch_module=None):
    row = {
        "pid": os.getpid(), "python": ".".join(map(str, sys.version_info[:3])),
        "python_executable": sys.executable,
        "affinity": sorted(os.sched_getaffinity(0)),
        "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "cgroup_membership": Path("/proc/self/cgroup").read_text(),
    }
    if torch_module is not None:
        row.update(torch_version=torch_module.__version__,
                   torch_cuda_version=torch_module.version.cuda,
                   torch_module_file=torch_module.__file__,
                   torch_threads=torch_module.get_num_threads(),
                   torch_interop_threads=torch_module.get_num_interop_threads())
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-freeze", required=True)
    parser.add_argument("--run-sha256", required=True)
    args = parser.parse_args()
    raw = Path(args.run_freeze).read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.run_sha256:
        raise ValueError("exact RUN freeze")
    run = json.loads(raw)
    actual = Path(run["actual_directory"])
    began = time.perf_counter()
    primary = trace = torch_module = None
    attempted = False
    retention_errors = []
    try:
        before = environment()
        save(actual / "CHILD_ENVIRONMENT_PRE_IMPORT.json", before)
        if (before["python"] != "3.12.3"
                or before["rlimit_as"] != [17179869184, 17179869184]
                or before["rlimit_fsize"] != [4194304, 4194304]
                or len(before["affinity"]) != 1):
            raise ValueError("frozen Python or inherited child resources")
        import torch
        torch_module = torch
        observed = environment(torch)
        save(actual / "CHILD_ENVIRONMENT_BEFORE.json", observed)
        if observed["torch_version"] != "2.9.1+cpu" or observed["torch_cuda_version"] is not None:
            raise ValueError("frozen Torch 2.9.1+cpu without CUDA")
        # The original torch_cases sets threads/inter-op once. Do not pre-call it.
        sys.path.insert(0, run["namespace_parent"])
        sys.argv = list(run["qualification_argv"])
        attempted = True
        runpy.run_module(run["qualification_module"], run_name="__main__")
    except BaseException as error:
        primary, trace = error, error.__traceback__
        try:
            save(actual / "CHILD_FAILURE.json", {
                "type": type(error).__name__, "message": str(error)[:4096],
                "traceback": traceback.format_exc()[-16384:],
                "qualification_invocation_attempted": attempted,
            })
        except BaseException as error:
            retention_errors.append({"phase": "child-failure-save", "type": type(error).__name__})
            sys.stderr.write(json.dumps(retention_errors[-1]) + "\n")
    finally:
        try:
            save(actual / "CHILD_ENVIRONMENT_AFTER.json", {
                **environment(torch_module),
                "child_wall_seconds_including_import": time.perf_counter() - began,
                "qualification_invocation_attempted": attempted,
                "retention_errors": retention_errors,
            })
        except BaseException as error:
            sys.stderr.write(json.dumps({"phase": "child-environment-after-save", "type": type(error).__name__}) + "\n")
            if primary is None:
                primary, trace = error, error.__traceback__
    if primary is not None:
        raise primary.with_traceback(trace)


if __name__ == "__main__":
    main()
