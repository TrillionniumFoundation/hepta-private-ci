"""Set isolated-child limits and invoke the unchanged pure-Fraction entry once."""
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve(strict=True)
    if Path.cwd().resolve() != work:
        raise ValueError("execution-freeze relative paths require the fixed worker cwd")
    source = work / "source_root"
    freeze = source / "SOURCE_FREEZE_EXECUTION_V1.json"
    raw = freeze.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
        raise ValueError("path-only execution freeze identity")
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 1:
        raise ValueError("inherited single CPU affinity")
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    natural = "research/ndu_portfolio_continuation_20261229/natural_inputs"
    sys.path[:0] = [str(source / "science_repo" / natural),
                    str(work / "basis_repo" / natural)]
    sys.argv = ["qualify_prefix_bounds", "--source-root", str(source),
                "--source-freeze", str(freeze),
                "--freeze-sha256", args.freeze_sha256,
                "--output", str(work / "results")]
    record = {"schema": "hepta.compute-prefix-scientific-child.v1",
        "pid": os.getpid(), "python": sys.version, "python_executable": sys.executable,
        "affinity": sorted(os.sched_getaffinity(0)),
        "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "aggregate_memory_enforcement_claim": False, "entry_returned": False}
    started = time.monotonic()
    primary = None
    try:
        runpy.run_module("shared_capture_compute_choice_v1.qualify_prefix_bounds",
                         run_name="__main__", alter_sys=False)
        record["entry_returned"] = True
    except BaseException as error:
        primary = error
        record["primary_error"] = {"type": type(error).__name__,
            "message": str(error)[:2048], "traceback": traceback.format_exc()[-8192:]}
    finally:
        record["child_seconds"] = time.monotonic() - started
        record["torch_modules_loaded"] = any(k == "torch" or k.startswith("torch.") for k in sys.modules)
        record["candidate_modules"] = [
            {"name": name, "path": getattr(module, "__file__", None)}
            for name, module in sorted(sys.modules.items())
            if name.startswith(("shared_capture_compute_choice_v1",
                                "shared_capture_conditional_selector_v1",
                                "shared_capture_copy_catalog_v1"))]
        try:
            data = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
            if len(data) > 65536:
                raise ValueError("bounded child receipt")
            with (work / "CHILD_RECEIPT.json").open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            if primary is None:
                raise
            traceback.print_exc()
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


if __name__ == "__main__":
    main()
