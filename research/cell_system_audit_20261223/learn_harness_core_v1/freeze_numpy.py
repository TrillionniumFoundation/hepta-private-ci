"""Read-only installed-package inventory; writes create-only qualification dependency pins."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys

def main():
    root = Path(__file__).resolve().parent
    d = importlib.metadata.distribution("numpy")
    if d.version != "2.3.5":
        raise ValueError("fixed NumPy2.3.5")
    package = Path(d.locate_file("numpy")).resolve()
    metadata = Path(d._path).resolve()
    command = ["/usr/bin/rg", "--files", "--hidden", "--no-ignore", str(package), str(metadata)]
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    paths = sorted(set(Path(p) for p in result.stdout.decode().splitlines()
                       if "__pycache__" not in Path(p).parts and not p.endswith((".pyc", ".pyo"))))
    if not paths or len(paths) > 6000:
        raise ValueError("bounded nonempty package namespace")
    records, total = [], 0
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError("unresolved package object")
        before = path.stat()
        if before.st_size > 64 * 1024 * 1024:
            raise ValueError("per-package-file bound")
        payload = path.read_bytes()
        after = path.stat()
        if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("package file changed")
        total += len(payload)
        if total > 256 * 1024 * 1024:
            raise ValueError("total installed package bound")
        base = package if path.is_relative_to(package) else metadata
        records.append({"path": str(path), "namespace": "numpy" if base == package else "dist-info",
                        "relative_path": str(path.relative_to(base)), "bytes": len(payload),
                        "sha256": hashlib.sha256(payload).hexdigest()})
    python = Path(sys.executable).resolve()
    data = python.read_bytes()
    obj = {
        "schema": "hepta.learn.har.numpy-installed-lock.v1",
        "version": d.version, "host": "pocket4", "python": sys.version,
        "python_executable": str(python), "python_sha256": hashlib.sha256(data).hexdigest(),
        "files": records, "file_count": len(records), "package_bytes": total,
        "distribution_record_available": d.files is not None,
        "enumeration": command, "excluded": ["__pycache__", "*.pyc", "*.pyo"],
        "coverage": "complete listed NumPy package and dist-info regular files plus Python executable; not a claim of all transitive OS libraries",
        "task_data_reads": 0, "qualification_runs": 0, "package_installations": 0,
    }
    payload = (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()
    path = root / "NUMPY_INSTALLED_LOCK_V1.json"
    with path.open("xb") as fp:
        fp.write(payload)
        fp.flush()
        os.fsync(fp.fileno())
    summary = {k: v for k, v in obj.items() if k != "files"}
    summary["lock_bytes"] = len(payload)
    summary["lock_sha256"] = hashlib.sha256(payload).hexdigest()
    summary["lock_path"] = str(path)
    with (root / "NUMPY_INSTALLED_LOCK_SUMMARY_V1.json").open("x") as fp:
        json.dump(summary, fp, sort_keys=True, indent=2)
        fp.write("\n")
    print(json.dumps(summary, sort_keys=True))

if __name__ == "__main__":
    main()
