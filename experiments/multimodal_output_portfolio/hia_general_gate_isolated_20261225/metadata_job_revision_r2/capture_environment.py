"""Metadata-only preparation; the resulting lock still needs separate approval."""
import argparse
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from admission import BASE_COMMIT, load_source
from retention import json_write, raw_write
from runtime_job_identity import observe_job, require_same_job

def capture(args):
    load_source(HERE, args.source_manifest)
    root = Path(args.output)
    root.mkdir(exist_ok=False)
    before = observe_job(os.environ)
    json_write(root / "RUNTIME_JOB_BEFORE.json", before)
    try:
        if platform.python_implementation() != "CPython" or platform.system() != "Linux":
            raise ValueError("CPython on Linux is required")
        tools = {}
        for name, given in (("git", args.git), ("linker", args.linker)):
            path = Path(given).resolve(strict=True)
            json_write(root / (name + ".intent.json"), {"argv": [str(path), "--version"]})
            returned = subprocess.run([str(path), "--version"], capture_output=True, timeout=10)
            raw_write(root / (name + ".stdout.bin"), returned.stdout)
            raw_write(root / (name + ".stderr.bin"), returned.stderr)
            json_write(root / (name + ".status.json"), {"returncode": returned.returncode})
            if returned.returncode:
                raise ValueError("tool version command failed")
            tools[name] = {"path": str(path), "sha256": sha256(path.read_bytes()).hexdigest(),
                           "version_stdout_sha256": sha256(returned.stdout).hexdigest()}
            if name == "linker" and b"GNU ld" not in returned.stdout:
                raise ValueError("this ELF plan requires GNU ld")
        version = importlib.metadata.version("z3-solver")
        if version != "4.15.4.0":
            raise ValueError("no approved pinned Z3 distribution; do not install implicitly")
        import z3
        function = z3.z3core.Z3_get_version.__defaults__[0].f
        libraries = [item for item in function._objects.values() if hasattr(item, "_name")]
        if len(libraries) != 1 or z3.get_version_string() != "4.15.4":
            raise ValueError("the pinned loaded Z3 identity is unavailable")
        digest = sha256()
        for path in sorted(Path(z3.__file__).parent.glob("*.py")):
            digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
        solver = {"name": "Z3", "version": z3.get_version_string(),
                  "binding_sha256": digest.hexdigest(),
                  "library_sha256": sha256(Path(libraries[0]._name).resolve().read_bytes()).hexdigest()}
        python = Path(sys.executable).resolve()
        lock = {"schema": "hia.isolated-shr.environment.v2", "base_commit": BASE_COMMIT,
                "source_manifest_sha256": args.source_manifest,
                "python": {"implementation": platform.python_implementation(),
                           "version": platform.python_version(), "executable": str(python),
                           "executable_sha256": sha256(python.read_bytes()).hexdigest()},
                "z3": solver, **tools}
    finally:
        after = observe_job(os.environ)
        json_write(root / "RUNTIME_JOB_AFTER.json", after)
        require_same_job(before, after)
    lock["capture_runtime_job"] = {"before": before, "after": after}
    json_write(root / "ENVIRONMENT_LOCK.json", lock)
    json_write(root / "PREPARATION_ONLY.json", {
        "source_manifest_sha256": args.source_manifest, "metadata_only": True,
        "capture_runtime_job": {"before": before, "after": after},
        "lock_sha256": sha256((root / "ENVIRONMENT_LOCK.json").read_bytes()).hexdigest(),
        "requires_independent_readback_and_publication_before_science": True,
        "hepta_imports": 0, "model_calls": 0, "solver_checks": 0,
        "native_gate_calls": 0, "production_runtime_modified": False})
    return 0

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("source-manifest", "output", "git", "linker"):
        p.add_argument("--" + name, required=True)
    raise SystemExit(capture(p.parse_args()))
