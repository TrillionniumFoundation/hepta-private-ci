"""One frozen Colab private-input fit; no model or held-out-panel access."""
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_name] = "1"
import contextlib
import hashlib
import json
from pathlib import Path
import platform
import runpy
import shutil
import sys
import time
import traceback

MANIFEST_SHA256 = "118e4014a0d96d51007aab43ed102ee9e7e319fe228af03e118159ecb996c4da"
PARENT_SHA256 = "cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(name, value):
    with Path(name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    started, cpu = time.monotonic(), time.process_time()
    receipt = {"schema": "pft.local-field.colab-fit.v1", "completed": False,
        "all_cached_checks": False, "source_manifest_sha256": MANIFEST_SHA256,
        "parent_statistics_sha256": PARENT_SHA256, "fit_attempts": 0,
        "model_calls": 0, "third_panel_reads": 0, "automatic_retries": 0}
    try:
        inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        if digest(inputs/"SOURCE_MANIFEST.json") != MANIFEST_SHA256:
            raise ValueError("frozen source manifest changed")
        if digest(inputs/"PARENT_STATISTICS.npz") != PARENT_SHA256:
            raise ValueError("frozen parent statistics changed")
        import numpy as np
        import scipy
        from threadpoolctl import threadpool_info
        save("ENVIRONMENT.json", {"python": sys.version,
            "platform": platform.platform(), "numpy": np.__version__,
            "scipy": scipy.__version__, "threadpools": threadpool_info(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "thread_environment": {k: os.environ[k] for k in
                ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}})
        sys.path.insert(0, str(inputs))
        sys.argv = [str(inputs/"fit.py"), "--manifest-sha256", MANIFEST_SHA256,
            "--parent-cache", str(inputs/"PARENT_STATISTICS.npz"),
            "--output", str(Path.cwd()/"science")]
        receipt["fit_attempts"] = 1
        with Path("SCIENCE_STDOUT.txt").open("x") as out, Path("SCIENCE_STDERR.txt").open("x") as err:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                runpy.run_path(str(inputs/"fit.py"), run_name="__main__")
        result = json.loads(Path("science/RESULTS.json").read_text())
        for name in ("FIELD.npz", "RESULTS.json"):
            shutil.copyfile(Path("science")/name, name)
        receipt["completed"] = True
        receipt["all_cached_checks"] = result["all_cached_checks"] is True
    except BaseException as error:
        receipt["error_type"] = type(error).__name__
        receipt["error"] = str(error)
        Path("FAILURE.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        receipt["wall_seconds"] = time.monotonic()-started
        receipt["cpu_seconds"] = time.process_time()-cpu
        receipt["outputs"] = {name: {"bytes": Path(name).stat().st_size,
            "sha256": digest(name)} for name in
            ("FIELD.npz", "RESULTS.json", "ENVIRONMENT.json", "SCIENCE_STDOUT.txt",
             "SCIENCE_STDERR.txt", "FAILURE.txt") if Path(name).is_file()}
        save("TASK_RECEIPT.json", receipt)
    if not receipt["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
