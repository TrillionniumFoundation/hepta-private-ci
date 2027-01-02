"""Prepare a frozen input request; execute it once with explicit full accounting."""
import os
for _name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time
import traceback
sys.dont_write_bytecode = True

SOURCE = Path(__file__).resolve().parent


def write(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen_check(source):
    manifest = json.loads((source / "FROZEN_MANIFEST.json").read_text())
    expected = {record["path"] for record in manifest["files"]}
    declared = set(json.loads((source / "PROTOCOL.json").read_text())["source_files"])
    if expected != declared or any(p.name not in expected for p in source.glob("*.py")):
        raise ValueError("source coverage or undeclared Python module")
    for record in manifest["files"]:
        path = source / record["path"]
        if path.is_symlink() or path.stat().st_size != record["bytes"] or sha(path) != record["sha256"]:
            raise ValueError("frozen source mismatch: " + record["path"])
    return manifest


def load_modules():
    import importlib
    name = "_fit_risk_request_v1"
    spec = importlib.util.spec_from_file_location(
        name, SOURCE / "__init__.py", submodule_search_locations=[str(SOURCE)])
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    spec.loader.exec_module(package)
    return (importlib.import_module(name + ".cache_io"),
            importlib.import_module(name + ".solver"))


def runtime_identity():
    import importlib
    import numpy as np
    import scipy
    import scipy.optimize._slsqp_py as slsqp_source
    extension = None
    for name in ("scipy.optimize._slsqplib", "scipy.optimize._slsqp"):
        spec = importlib.util.find_spec(name)
        if spec is not None and spec.origin and Path(spec.origin).is_file():
            extension = {"module": name, "sha256": sha(spec.origin)}
            break
    if extension is None:
        raise ValueError("installed SLSQP extension identity unavailable")
    return {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
            "slsqp_python_source_sha256": sha(slsqp_source.__file__),
            "slsqp_extension": extension}


def prepare(cache, request):
    frozen_check(SOURCE)
    request.mkdir(parents=True, exist_ok=False)
    source, inputs = request / "source", request / "input"
    source.mkdir()
    inputs.mkdir()
    protocol = json.loads((SOURCE / "PROTOCOL.json").read_text())
    for name in protocol["source_files"] + ["FROZEN_MANIFEST.json"]:
        shutil.copyfile(SOURCE / name, source / name)
    for name in ("CACHE_ARRAYS.npz", "CACHE_METADATA.json"):
        shutil.copyfile(cache / name, inputs / name)
    io, _ = load_modules()
    _, metadata = io.load_cache(inputs)
    binding = {"schema": "hepta.fit-risk-request.v1",
               "created_utc": datetime.now(timezone.utc).isoformat(),
               "source_manifest_sha256": sha(source / "FROZEN_MANIFEST.json"),
               "cache_sha256": sha(inputs / "CACHE_ARRAYS.npz"),
               "cache_metadata_sha256": sha(inputs / "CACHE_METADATA.json"),
               "parent_f32_raw_sha256": metadata["parent_f32_raw_sha256"],
               "prior_solver_executions": 0,
               "selected_dependency_identity": runtime_identity(),
               "scope": "new frozen request; no optimization performed during prepare"}
    write(request / "REQUEST.json", binding)
    inventory = io.input_inventory(request)
    write(request / "INPUT_INVENTORY.json", inventory)
    io.input_inventory(request)
    return binding


def execute(request):
    start, cpu = time.perf_counter(), time.process_time()
    if SOURCE != (request / "source").resolve():
        raise ValueError("execute the copied request/source/runner.py")
    frozen_check(SOURCE)
    marker = request / "STARTED.json"
    fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as handle:
        json.dump({"started_utc": datetime.now(timezone.utc).isoformat()}, handle)
    result, exit_code = {"status": "running"}, 1
    try:
        io, solver = load_modules()
        budget = solver.Budget()
        budget.started = start
        binding = json.loads((request / "REQUEST.json").read_text())
        expected = {"source_manifest_sha256": sha(SOURCE / "FROZEN_MANIFEST.json"),
                    "cache_sha256": sha(request / "input/CACHE_ARRAYS.npz"),
                    "cache_metadata_sha256": sha(request / "input/CACHE_METADATA.json")}
        if any(binding.get(k) != v for k, v in expected.items()) or binding["prior_solver_executions"] != 0:
            raise ValueError("request input/source binding")
        if binding["selected_dependency_identity"] != runtime_identity():
            raise ValueError("runtime dependency identity changed after prepare")
        result["job_input_inventory"] = io.input_inventory(request)
        arrays, metadata = io.load_cache(request / "input")
        import numpy as np
        import scipy
        from threadpoolctl import threadpool_limits, threadpool_info
        import scipy.optimize._slsqp_py as slsqp_source
        with threadpool_limits(limits=1):
            pools = threadpool_info()
            if any(pool["num_threads"] != 1 for pool in pools):
                raise ValueError("single-thread profile")
            result["environment"] = {
                "python": sys.version, "numpy": np.__version__,
                "scipy": scipy.__version__, "cache_numpy": metadata["numpy_version"],
                "slsqp_python_source_sha256": sha(slsqp_source.__file__),
                "threadpools": pools}
            solved, u, coefficients, d = solver.solve_once(arrays, 50304, budget)
            result.update(solved)
            np.save(request / "U.npy", u, allow_pickle=False)
            np.save(request / "D.npy", d, allow_pickle=False)
            np.save(request / "COEFFICIENTS.npy", coefficients, allow_pickle=False)
        result["output_array_sha256"] = {
            name: sha(request / name) for name in ("U.npy", "D.npy", "COEFFICIENTS.npy")}
        result["budget"] = budget.report()
        result["request_sha256"] = sha(request / "REQUEST.json")
        result["source_manifest_sha256"] = sha(SOURCE / "FROZEN_MANIFEST.json")
        exit_code = 0 if result.get("numerical_candidate_accepted") is True else 1
    except Exception as exc:
        result.update(status="failed_preserved", exception={
            "type": type(exc).__name__, "message": str(exc),
            "traceback": traceback.format_exc()})
    result.update(completed_utc=datetime.now(timezone.utc).isoformat(),
                  wall_seconds=time.perf_counter() - start,
                  cpu_seconds=time.process_time() - cpu,
                  scope="one optimization request; extraction is a separate prior job; saved model/F32/full head verification not performed")
    write(request / "result.json", result)
    print(json.dumps({"status": result["status"], "result": str(request / "result.json")}))
    return exit_code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--cache-dir", type=Path, required=True)
    p.add_argument("--request-dir", type=Path, required=True)
    e = sub.add_parser("execute")
    e.add_argument("--request-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        print(json.dumps(prepare(args.cache_dir.resolve(), args.request_dir.resolve())))
        return 0
    return execute(args.request_dir.resolve())


if __name__ == "__main__":
    sys.exit(main())
