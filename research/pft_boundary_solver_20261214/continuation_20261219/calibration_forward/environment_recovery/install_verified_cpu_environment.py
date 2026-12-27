"""Install the verified official CPU wheel into this task's isolated environment."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219")
WHEEL = ROOT / "wheel_recovery_v1/torch-2.13.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl"
WHEEL_SHA = "4ca4a9394b0c771238a4f73590fdbbc4debad85ed0fa63d026ae1b085da7d6e2"
VENV = ROOT / "forward_venv"
OUT = ROOT / "cpu_environment_recovery_v2"
REQUIREMENTS = [
    "numpy==2.3.5", "transformers==4.57.3", "safetensors==0.7.0",
    "tokenizers==0.22.2", "huggingface-hub==0.36.0", "sympy==1.14.0",
    "setuptools==78.1.0",
]


def emit(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def bounded_child():
    if os.name == "posix":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 8 * 1024**3))
        resource.setrlimit(resource.RLIMIT_CPU, (600, 600))


def main():
    started = time.monotonic()
    if WHEEL.is_symlink() or not WHEEL.is_file():
        raise ValueError("The wheel must be the observed regular file")
    wheel_hash = hashlib.file_digest(WHEEL.open("rb"), "sha256").hexdigest()
    if wheel_hash != WHEEL_SHA or WHEEL.stat().st_size != 191817609:
        raise ValueError("Official wheel identity changed")
    before = sorted(p.name for p in (VENV / "lib/python3.12/site-packages").glob("*.dist-info"))
    if before != ["pip-25.1.1.dist-info"]:
        raise ValueError("The observed isolated environment changed before recovery")
    OUT.mkdir(exist_ok=False)
    command = [
        str(VENV / "bin/python"), "-m", "pip", "install", "--no-input",
        "--disable-pip-version-check", "--no-compile", "--retries", "1",
        "--timeout", "20", "--index-url", "https://pypi.org/simple",
        "--report", str(OUT / "PIP_REPORT.json"), str(WHEEL), *REQUIREMENTS,
    ]
    result = {
        "schema": "pft.cpu-environment-recovery.v2", "complete": False,
        "wheel_sha256": wheel_hash, "wheel_bytes": WHEEL.stat().st_size,
        "command": command, "packages_before": before,
        "prior_torch_install_job": "1a291c258a4-774e-b2a3",
        "prior_torch_install_state": "observed_timeout_exit_124",
        "prior_core_install_job": "1a291d68836-774e-b3ff",
        "prior_core_install_state": "historical_unknown_future_fenced",
        "recovery_admission": "Both original unit scopes were observed absent; the isolated environment was freshly observed to contain pip only. This is a new local-wheel recovery action, not a replay or reinterpretation of the old job.",
    }
    emit(OUT / "STARTED.json", result)
    try:
        with (OUT / "PIP.stdout").open("xb") as stdout, (OUT / "PIP.stderr").open("xb") as stderr:
            completed = subprocess.run(
                command, stdout=stdout, stderr=stderr, timeout=480,
                preexec_fn=bounded_child if os.name == "posix" else None,
                check=False,
            )
        result["pip_returncode"] = completed.returncode
        if completed.returncode != 0:
            raise RuntimeError(f"pip exited {completed.returncode}")
        probe = "import json, importlib.metadata as m, torch, transformers, numpy, safetensors, tokenizers; print(json.dumps({'torch':torch.__version__,'transformers':transformers.__version__,'numpy':numpy.__version__,'safetensors':safetensors.__version__,'tokenizers':tokenizers.__version__,'cuda_available':torch.cuda.is_available(),'torch_threads':torch.get_num_threads(),'distributions':sorted((d.metadata['Name'],d.version) for d in m.distributions())},sort_keys=True))"
        env = dict(os.environ, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
        imported = subprocess.run([str(VENV / "bin/python"), "-B", "-c", probe], capture_output=True, text=True, timeout=120, env=env, check=False)
        result["probe_returncode"] = imported.returncode
        result["probe_stderr"] = imported.stderr
        if imported.returncode != 0:
            result["probe_stdout"] = imported.stdout
            raise RuntimeError("Fresh imports failed")
        result["runtime"] = json.loads(imported.stdout)
        if result["runtime"]["torch"] != "2.13.0+cpu" or result["runtime"]["transformers"] != "4.57.3":
            raise ValueError("Registered CPU runtime versions differ")
        result["pip_report_sha256"] = hashlib.file_digest((OUT / "PIP_REPORT.json").open("rb"), "sha256").hexdigest()
        result["complete"] = True
    except Exception as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
    result["wall_seconds"] = time.monotonic() - started
    emit(OUT / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
