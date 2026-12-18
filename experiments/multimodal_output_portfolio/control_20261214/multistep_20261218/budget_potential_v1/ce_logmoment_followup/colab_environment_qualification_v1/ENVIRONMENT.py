"""Qualify one ordinary Colab kernel; zero CE cases, model calls, fits or installs."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

SCIENCE_COMMIT = "3ec75bf1bf7237bfc2be7708b7ca17eeff8a2a2b"
ORIGINAL_PROTOCOL_SHA256 = "482a63e46b53fe3a3660971c809698535d64ebfefc0f357408535c509f47bcac"
ORIGINAL_PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"
PROBE = r'''import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys

observed = {
    "python_version": platform.python_version(),
    "python_full": sys.version,
    "executable": str(Path(sys.executable).resolve()),
    "implementation": sys.implementation.name,
    "platform": platform.platform(),
    "machine": platform.machine(),
    "byteorder": sys.byteorder,
    "float_info": {"mant_dig": sys.float_info.mant_dig,
                   "max_exp": sys.float_info.max_exp, "radix": sys.float_info.radix},
    "limits": {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
               "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
               "file_size": list(resource.getrlimit(resource.RLIMIT_FSIZE))},
    "scientific_cases": 0, "model_calls": 0, "fit_calls": 0,
    "mpmath_imported": False, "package_installations": 0,
}
try:
    dist = importlib.metadata.distribution("mpmath")
    observed["mpmath_version"] = dist.version
    selected = sorted(str(name) for name in (dist.files or ())
                      if str(name).startswith("mpmath/") and str(name).endswith(".py"))
    if not selected or len(selected) > 256:
        raise ValueError("mpmath Python file count outside qualification bound")
    total, binding = 0, {}
    for name in selected:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Non-relative package metadata entry")
        path = Path(dist.locate_file(name))
        if path.is_symlink() or not path.is_file():
            raise ValueError("Package source is not an ordinary non-symlink file")
        with path.open("rb") as stream:
            raw = stream.read(4194305-total)
        total += len(raw)
        if total > 4194304:
            raise ValueError("mpmath source exceeds 4 MiB qualification bound")
        binding[name] = hashlib.sha256(raw).hexdigest()
    canonical = json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
    observed["mpmath_source_binding"] = binding
    observed["mpmath_source_binding_sha256"] = hashlib.sha256(canonical).hexdigest()
    observed["mpmath_source_bytes"] = total
except Exception as exc:
    observed["mpmath_metadata_error"] = {"type": type(exc).__name__, "message": str(exc)}
print(json.dumps(observed, sort_keys=True, allow_nan=False), flush=True)
'''


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    folder = Path.cwd()/"admission_v1"
    folder.mkdir(exist_ok=False)
    started, clock = datetime.now(timezone.utc).isoformat(), time.monotonic()
    source = Path(__file__).resolve().read_bytes()
    save(folder/"CLAIM.json", {
        "schema": "ce-colab-environment-claim-v1", "started_utc": started,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "science_commit": SCIENCE_COMMIT, "original_protocol_sha256": ORIGINAL_PROTOCOL_SHA256,
        "automatic_retry": False, "scientific_execution_authorized": False,
    })
    probe_file = folder/"PROBE_SOURCE.py"
    with probe_file.open("x", encoding="utf-8") as stream:
        stream.write(PROBE)
        stream.flush()
        os.fsync(stream.fileno())
    result = {
        "schema": "ce-colab-environment-qualification-v1", "started_utc": started,
        "science_commit": SCIENCE_COMMIT, "original_protocol_sha256": ORIGINAL_PROTOCOL_SHA256,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "probe_source_sha256": hashlib.sha256(PROBE.encode()).hexdigest(),
        "qualification_only": True, "scientific_cases": 0, "model_calls": 0,
        "fit_calls": 0, "package_installations": 0, "automatic_retry": False,
        "qualified_for_original_versions": False, "original_wrapper_path_matches": False,
        "child_exit_code": None, "fatal": None, "timed_out": False,
        "child_limits_requested": {"cpu_seconds": 60, "address_space_bytes": 536870912},
        "probe_wall_seconds": 20, "science_wall_seconds_if_later_authorized": 90,
    }
    child = None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        environment = dict(os.environ)
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            environment[name] = "1"
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        limits_requested = {"cpu": (resource.RLIMIT_CPU, 60),
                            "address_space": (resource.RLIMIT_AS, 536870912)}
        inherited = {name: list(resource.getrlimit(kind))
                     for name, (kind, _) in limits_requested.items()}
        applied_targets = {}
        for name, (_, requested) in limits_requested.items():
            finite = [value for value in inherited[name] if value != resource.RLIM_INFINITY]
            target = min([requested]+finite)
            applied_targets[name] = [target, target]
        result["limits_inherited_before_dispatch"] = inherited
        result["limits_clamped_targets"] = applied_targets
        result["limits_applied_confirmed"] = False
        def limits():
            for name, (kind, _) in limits_requested.items():
                if list(resource.getrlimit(kind)) != inherited[name]:
                    raise RuntimeError("Inherited resource limit changed before application")
                resource.setrlimit(kind, tuple(applied_targets[name]))
        with (folder/"STDOUT.raw.txt").open("x") as out, (folder/"STDERR.raw.txt").open("x") as err:
            child = subprocess.Popen([sys.executable, "-B", str(probe_file)], env=environment,
                                     stdout=out, stderr=err, preexec_fn=limits)
            try:
                result["child_exit_code"] = child.wait(timeout=20)
            except subprocess.TimeoutExpired:
                child.kill()
                result["child_exit_code"] = child.wait(timeout=5)
                result["timed_out"] = True
        if result["child_exit_code"] == 0 and not result["timed_out"]:
            observed = json.loads((folder/"STDOUT.raw.txt").read_text())
            save(folder/"ENVIRONMENT.json", observed)
            result["environment"] = observed
            result["original_wrapper_path_matches"] = observed["executable"] == ORIGINAL_PYTHON
            result["limits_applied_confirmed"] = all(
                observed["limits"][name] == value for name, value in applied_targets.items())
            result["limits_readback_matches"] = (
                observed["limits"]["cpu"] == [60, 60] and
                observed["limits"]["address_space"] == [536870912, 536870912])
            result["qualified_for_original_versions"] = (
                observed["python_version"] == "3.12.16" and
                observed.get("mpmath_version") == "1.3.0" and
                "mpmath_source_binding_sha256" in observed and
                result["limits_readback_matches"])
    except BaseException:
        result["fatal"] = traceback.format_exc()
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            result["cleanup_exit_code"] = child.wait(timeout=5)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(
            ended_utc=datetime.now(timezone.utc).isoformat(),
            wall_seconds=time.monotonic()-clock,
            child_user_cpu_seconds=after.ru_utime-before.ru_utime,
            child_system_cpu_seconds=after.ru_stime-before.ru_stime,
            child_peak_rss_kib=after.ru_maxrss,
            source_unchanged=(Path(__file__).resolve().read_bytes() == source),
        )
        if not (folder/"ENVIRONMENT.json").exists():
            save(folder/"ENVIRONMENT.json", {"observed": False, "fatal": result["fatal"],
                                            "child_exit_code": result["child_exit_code"]})
        save(folder/"QUALIFICATION.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0 if result["child_exit_code"] == 0 and result["fatal"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
