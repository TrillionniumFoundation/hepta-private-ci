"""One bounded replay of the pinned ALTER author's public matrix example."""
import argparse
import contextlib
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check_inputs(root, pins):
    actual = {}
    for relative, pin in pins.items():
        path = root / relative
        require(not Path(relative).is_absolute() and ".." not in Path(relative).parts,
                "fixed relative source path")
        require(path.resolve(strict=True) == path and path.is_file(), "regular source path")
        require(path.stat().st_size <= 4 * 1024 * 1024, "source file size cap")
        actual[relative] = identity(path)
        require(actual[relative] == pin, "source identity differs: " + relative)
    return actual


def write_json(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) < 4 * 1024 * 1024, "result file cap")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def configure_limits():
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 10:
        os.nice(10 - os.getpriority(os.PRIO_PROCESS, 0))
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = "1"
    sys.dont_write_bytecode = True


def deadline(signum, frame):
    raise TimeoutError("fixed sixty-second replay deadline")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol_path = root / "PROTOCOL.json"
    protocol_raw = protocol_path.read_bytes()
    require(hashlib.sha256(protocol_raw).hexdigest() == args.protocol_sha256,
            "fixed protocol SHA")
    protocol = json.loads(protocol_raw)
    require(protocol["schema"] == "hepta.wsp.alter-public-replay.protocol.v1", "protocol schema")
    output = root / "qualification"
    require(not output.exists(), "one new output directory; no rerun")
    output.mkdir(mode=0o700)
    started, cpu_started = time.monotonic(), time.process_time()
    result = {
        "schema": "hepta.wsp.alter-public-replay.result.v1", "status": "FAILED_OR_PARTIAL",
        "protocol_sha256": args.protocol_sha256, "author_example_executions": 0,
        "example_exit_code": None, "automatic_retries": 0, "forbidden_attempts": [],
        "policy_or_private_checkpoint_loads": 0, "model_forwards": 0,
        "gradient_training_steps": 0, "robot_rollouts": 0, "external_model_calls": 0,
        "HIA_calls": 0, "cgroup_OOM_counters_observed": False,
    }
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(60)
    try:
        configure_limits()
        require(platform.python_version() == protocol["runtime"]["python"], "Python version")
        require(sys.byteorder == "little", "declared little-endian runtime")
        require(not any(name in sys.modules for name in ("numpy", "scipy", "torch", "wsp_cl")),
                "fresh numerical library imports")
        require(not list((root / "replay").rglob("*.pyc")), "no prior replay bytecode")
        require(os.environ.get("WSP_MAX_RANK", "64") == "64", "author rank cap")
        result["input_identities_before"] = check_inputs(root, protocol["input_files"])

        def audit(name, audit_args):
            if name in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.spawn",
                        "os.exec", "socket.connect", "socket.bind"}:
                result["forbidden_attempts"].append(name)
                raise RuntimeError("public matrix replay forbids: " + name)
            if name == "open":
                _, mode, flags = audit_args
                writing = (isinstance(mode, str) and any(c in mode for c in "wax+"))
                writing |= isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR))
                if writing and isinstance(audit_args[0], (str, bytes, os.PathLike)):
                    path = Path(os.fsdecode(audit_args[0])).resolve()
                    require(path.is_relative_to(output), "writes confined to new result directory")

        sys.addaudithook(audit)
        numpy = importlib.import_module("numpy")
        scipy = importlib.import_module("scipy")
        require(numpy.__version__ == protocol["runtime"]["numpy"]
                and scipy.__version__ == protocol["runtime"]["scipy"], "fixed package versions")
        sys.path.insert(0, str(root / "replay"))
        ridge_module = importlib.import_module("wsp_cl.ridge_path")
        require(hasattr(ridge_module, "ModulePath"), "required author SciPy path before example")
        result["required_numeric_libraries_loaded_before_example"] = True
        example = root / "replay/examples/minimal_ridge.py"
        namespace = {"__file__": str(example), "__name__": "__main__", "__package__": None}
        with (output / "author_stdout.txt").open("x") as stdout:
            with (output / "author_stderr.txt").open("x") as stderr:
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    result["author_example_executions"] = 1
                    try:
                        exec(compile(example.read_bytes(), str(example), "exec"), namespace)
                    except SystemExit as stop:
                        result["example_exit_code"] = stop.code
        require(result["example_exit_code"] == 0, "author example did not return zero")
        require(namespace["ModulePath"] is not None, "SciPy path required; no fallback")
        numpy, scipy = sys.modules["numpy"], sys.modules["scipy"]
        require(numpy.__version__ == protocol["runtime"]["numpy"]
                and scipy.__version__ == protocol["runtime"]["scipy"], "fixed package versions")
        modules = {}
        for name, module in sorted(sys.modules.items()):
            if name == "wsp_cl" or name.startswith("wsp_cl."):
                path = Path(module.__file__).resolve(strict=True)
                require(path.is_relative_to(root / "replay"), "only pinned author modules")
                relative = str(path.relative_to(root))
                require(relative in protocol["input_files"], "declared imported author module")
                require(identity(path) == protocol["input_files"][relative], "imported source identity")
                modules[name] = {"file": relative, **identity(path)}
        require("torch" not in sys.modules and "safetensors" not in sys.modules,
                "no checkpoint or training library loaded")
        result["loaded_author_modules"] = modules
        result["author_checks"] = {name: bool(namespace[name]) for name in ("p1", "p2", "ge", "fam", "ok")}
        result["metrics"] = {
            "dense_solution_frobenius_gap": float(namespace["gap"]),
            "normal_equation_residual_norm": float(numpy.linalg.norm(namespace["grad"])),
            "numerical_rank_in_this_example": int(namespace["rank"]),
            "factor_width": int(namespace["r"]), "ridge_mu": float(namespace["mu"]),
            "generalized_path_max_frobenius_gap": float(namespace["err"]),
            "generalized_path_terms_max_relative_error": float(namespace["err_terms"]),
            "guard_basis_residual": float(namespace["o4_res"]),
            "regmean_ridge_gap": float(namespace["rm_gap"]),
            "strength_grid": namespace["ss"].tolist(),
            "guard_energy": namespace["Tg"].tolist(),
            "new_fidelity_error": namespace["Tn"].tolist(),
            "edited_frobenius_norm_squared": namespace["N"].tolist(),
            "new_fidelity_plus_ridge": namespace["F"].tolist(),
            "author_finite_difference_slope_lines": namespace["lines"],
        }
        result["runtime_versions"] = {"python": platform.python_version(),
                                      "numpy": numpy.__version__, "scipy": scipy.__version__}
        result["input_identities_after"] = check_inputs(root, protocol["input_files"])
        require(result["input_identities_after"] == result["input_identities_before"], "unchanged inputs")
        require(protocol_path.read_bytes() == protocol_raw, "unchanged protocol")
        require(all(result["author_checks"].values()) and not result["forbidden_attempts"], "all gates")
        result["status"] = "PASS_PUBLIC_AUTHOR_MATRIX_EXAMPLE"
    except BaseException as error:
        result["error_type"], result["error"] = type(error).__name__, str(error)[:1024]
    finally:
        signal.alarm(0)
        result["wall_seconds"], result["CPU_seconds"] = time.monotonic() - started, time.process_time() - cpu_started
        result["maximum_RSS_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["actual_limits"] = {"address_space": resource.getrlimit(resource.RLIMIT_AS),
                                  "CPU": resource.getrlimit(resource.RLIMIT_CPU),
                                  "affinity_count": len(os.sched_getaffinity(0)),
                                  "nice": os.getpriority(os.PRIO_PROCESS, 0)}
        write_json(output / "RESULT.json", result)
        files = {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()}
        write_json(output / "OUTPUT_MANIFEST.json", {"schema": "hepta.fixed-output-identities.v1", "files": files})
        print(json.dumps({"status": result["status"], "author_example_executions": result["author_example_executions"],
                          "result": identity(output / "RESULT.json")}, sort_keys=True))
    return 0 if result["status"] == "PASS_PUBLIC_AUTHOR_MATRIX_EXAMPLE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
