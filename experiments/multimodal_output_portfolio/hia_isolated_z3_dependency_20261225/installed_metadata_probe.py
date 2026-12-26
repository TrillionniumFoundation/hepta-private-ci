"""Inspect the installed distribution without importing Z3 or Hepta."""
import argparse
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from runtime_job_identity import observe_job

def main(args):
    job = observe_job(os.environ)
    if job["job_id"] != args.runtime_job_id:
        raise ValueError("metadata child did not preserve the original job")
    root = Path(args.venv).resolve(strict=True)
    executable = Path(sys.executable)
    if (Path(sys.prefix).resolve() != root or sys.prefix == sys.base_prefix
            or executable.is_symlink() or not executable.resolve().is_relative_to(root)
            or sha256(executable.read_bytes()).hexdigest() != args.base_python_sha256):
        raise ValueError("the copied interpreter or isolated prefix differs")
    distribution = importlib.metadata.distribution("z3-solver")
    if distribution.version != "4.15.4.0":
        raise ValueError("installed Z3 distribution version differs")
    rows = {}
    for item in distribution.files or ():
        path = Path(distribution.locate_file(item))
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("installed package member leaves the new venv")
        raw = path.read_bytes()
        name = str(path.resolve().relative_to(root))
        if name in rows:
            raise ValueError("duplicate installed package member")
        rows[name] = {
            "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    if not rows or "z3" in sys.modules or "hepta" in sys.modules:
        raise ValueError("package metadata scope differs")
    print(json.dumps({
        "metadata_verified": True, "version": distribution.version,
        "python_executable": str(executable), "python_prefix": sys.prefix,
        "python_base_prefix": sys.base_prefix, "runtime_job": job,
        "package_files": rows, "pip_version": importlib.metadata.version("pip"),
        "z3_imported": False, "hepta_imported": False,
        "solver_checks": 0, "native_calls": 0}, sort_keys=True), flush=True)
    return 0

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("venv", "runtime-job-id", "base-python-sha256"):
        p.add_argument("--" + key, required=True)
    raise SystemExit(main(p.parse_args()))
