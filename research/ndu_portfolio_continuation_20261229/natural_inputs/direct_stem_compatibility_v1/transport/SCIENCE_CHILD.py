"""One exact direct-stem-compatibility entry in an isolated supervised OS child."""
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time
import traceback


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 65536:
        raise ValueError("bounded preflight metadata")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    began = time.monotonic()
    config = json.loads(Path(sys.argv[1]).read_bytes())
    if config["schema"] != "hepta.direct-stem-compatibility-child-command.v1":
        raise ValueError("exact child command")
    report = dict(schema="hepta.direct-stem-compatibility-child-preflight.v1", passed=False,
        scientific_entry_attempts=0, model_or_native_called_by_wrapper=False)
    try:
        affinity = sorted(os.sched_getaffinity(0))
        limits = list(resource.getrlimit(resource.RLIMIT_AS))
        fsize = list(resource.getrlimit(resource.RLIMIT_FSIZE))
        report.update(affinity=affinity, per_process_AS=limits, file_size_limit=fsize,
            python_version=sys.version.split()[0], executable=sys.executable,
            aggregate_enforcement_not_inferred_from_AS=True)
        if len(affinity) != 1 or limits != [17179869184]*2 or fsize != [4194304]*2:
            raise RuntimeError("fixed one-CPU/AS16GiB/FSIZE4MiB child contract")
        expected = config["expected_environment"]
        if sys.version.split()[0] != expected["python_version"] or expected["cuda_version"] is not None:
            raise RuntimeError("exact reviewed CPU environment")
        argv = config["argv"]
        if (not isinstance(argv, list) or not 1 <= len(argv) <= 32
                or any(type(value) is not str or "\x00" in value for value in argv)
                or sum(map(len, argv)) > 32768 or not Path(argv[0]).is_absolute()):
            raise ValueError("bounded explicit absolute scientific argv")
        import torch
        actual = dict(python_version=sys.version.split()[0], torch_version=str(torch.__version__),
            torch_git_version=torch.version.git_version, cuda_version=torch.version.cuda,
            torch_config_sha256=hashlib.sha256(torch.__config__.show().encode()).hexdigest(),
            dtype="torch.float32", device="cpu")
        report["actual_environment"] = actual
        if actual != expected:
            raise RuntimeError("actual Torch build differs from frozen prerequisite environment")
        report.update(passed=True, scientific_entry_attempts=1,
            preflight_seconds=time.monotonic()-began, thread_settings_delegated_to_science=True)
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error)[:1024],
            traceback=traceback.format_exc()[-8192:], preflight_seconds=time.monotonic()-began)
        try:
            write(config["receipt"], report)
        except BaseException as retention_error:
            try:
                print(json.dumps(dict(preflight_retention_error=type(retention_error).__name__,
                    original_error=type(error).__name__)), file=sys.stderr)
            except BaseException:
                pass
        raise
    write(config["receipt"], report)
    sys.argv = list(argv)
    runpy.run_path(argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
