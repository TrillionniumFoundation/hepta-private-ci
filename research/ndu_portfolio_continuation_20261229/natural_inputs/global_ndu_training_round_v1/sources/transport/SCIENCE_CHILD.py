"""One frozen training entry inside the bounded scientific process tree."""
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if len(raw) > 65536:
        raise ValueError("bounded child metadata")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    began = time.monotonic()
    config = json.loads(Path(sys.argv[1]).read_bytes())
    if config["schema"] != "hepta.global-ndu-training-child-command.v1":
        raise ValueError("exact training child command")
    expected = config["expected_environment"]
    report = dict(schema="hepta.global-ndu-training-child-preflight.v1", passed=False,
        scientific_entry_attempts=0, model_or_native_called_by_wrapper=False)
    try:
        affinity, limits = sorted(os.sched_getaffinity(0)), list(resource.getrlimit(resource.RLIMIT_AS))
        report.update(affinity=affinity,address_space=limits,python=sys.version,python_version=sys.version.split()[0],
            aggregate_enforcement_not_inferred_from_AS=True)
        if len(affinity) != 1 or limits != [17179869184]*2:
            raise RuntimeError("fixed one-CPU and sixteen-GiB AS contract")
        if (expected["torch"] not in ("2.9.1+cpu","2.14.1+cpu") or expected["cuda"] is not None
                or sys.version.split()[0] != expected["python"]):
            raise RuntimeError("frozen CPU Python/Torch environment")
        argv = config["argv"]
        if (not isinstance(argv,list) or not 1 <= len(argv) <= 32
                or any(type(x) is not str or "\x00" in x for x in argv)
                or sum(map(len,argv)) > 32768 or not Path(argv[0]).is_absolute()):
            raise ValueError("bounded explicit absolute scientific argv")
        import torch
        report.update(torch=str(torch.__version__),torch_cuda=torch.version.cuda,
            torch_git=getattr(torch.version,"git_version",None),torch_build=torch.__config__.show())
        if str(torch.__version__) != expected["torch"] or torch.version.cuda is not None:
            raise RuntimeError("actual CPU Torch differs from immutable environment binding")
        report.update(passed=True,scientific_entry_attempts=1,
            preflight_host_seconds=time.monotonic()-began,thread_configuration_delegated_to_scientific_entry=True)
    except BaseException as error:
        report.update(error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:],preflight_host_seconds=time.monotonic()-began)
        try:
            write(config["receipt"],report)
        except BaseException as retention_error:
            try:
                print(json.dumps(dict(preflight_retention_error=type(retention_error).__name__,
                    original_error_type=type(error).__name__)),file=sys.stderr)
            except BaseException:
                pass
        raise
    write(config["receipt"],report)
    sys.argv = list(argv)
    runpy.run_path(argv[0],run_name="__main__")


if __name__ == "__main__":
    main()
