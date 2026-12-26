"""Explicit private-process dependency activation. Importing this file loads only stdlib."""
from dataclasses import dataclass
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import sys

THREAD_ENV = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
              "BLIS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()

def read_pinned(path, expected):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2 * 1024 * 1024,
            "bounded ordinary dependency manifest")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "dependency manifest identity")
    return json.loads(raw)

def verify_entries(root, entries):
    root = Path(root)
    require(root.is_dir(), "dependency root exists")
    observed = set()
    for path in root.rglob("*"):
        if path.is_symlink() and path.is_dir():
            observed.add(path.relative_to(root).as_posix())
        elif path.is_dir():
            continue
        else:
            require(path.is_file(), "ordinary dependency member")
            observed.add(path.relative_to(root).as_posix())
    require(len(entries) == len({e["relative_path"] for e in entries}), "unique frozen members")
    require(observed == {e["relative_path"] for e in entries}, "complete dependency member set")
    for e in entries:
        rel = PurePosixPath(e["relative_path"])
        require(not rel.is_absolute() and ".." not in rel.parts, "safe frozen member")
        path = root / rel
        if e.get("kind") == "directory_symlink":
            require(path.is_symlink() and path.is_dir() and os.readlink(path) == e["symlink"]
                    and str(path.resolve()) == e["resolved_path"], "exact explicit directory link")
            verify_entries(path.resolve(), e["entries"])
        else:
            if "symlink" in e:
                require(path.is_symlink() and os.readlink(path) == e["symlink"]
                        and str(path.resolve()) == e["resolved_path"], "exact file link")
            else:
                require(not path.is_symlink(), "ordinary frozen package member")
            before = path.stat()
            require(before.st_size == e["bytes"] and digest(path) == e["sha256"], "dependency bytes")
            after = path.stat()
            require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                    == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
                    "dependency changed while checking")

def verify_installed(spec):
    d = read_pinned(spec["manifest_path"], spec["manifest_sha256"])
    require(d["name"] == spec["name"] and d["version"] == spec["version"]
            and d["root"] == spec["root"], "installed metadata identity")
    verify_entries(d["root"], d["files"])
    metadata = Path(d["metadata_path"])
    if d["metadata_is_directory"]:
        verify_entries(metadata, d["metadata_files"])
    else:
        require(len(d["metadata_files"]) == 1, "single metadata file")
        e = d["metadata_files"][0]
        require(metadata.stat().st_size == e["bytes"] and digest(metadata) == e["sha256"],
                "metadata bytes")

def mapped_shared_objects():
    """Actual loader observations; no claim of a pre-frozen transitive OS closure."""
    paths = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/") and ".so" in Path(fields[5]).name:
            require(not fields[5].endswith(" (deleted)"), "deleted mapped shared object")
            paths.add(str(Path(fields[5]).resolve()))
    return [{"path": p, "bytes": Path(p).stat().st_size, "sha256": digest(p)} for p in sorted(paths)]

@dataclass(frozen=True)
class Dependencies:
    numpy: object
    autograd: object
    autograd_numpy: object
    scipy: object
    lsq_linear: object
    provenance: dict
    lock: dict

    def verify_unchanged(self):
        for spec in self.lock["installed_packages"]:
            verify_installed(spec)
        wheel = self.lock["autograd_wheel"]
        require(digest(wheel["path"]) == wheel["sha256"], "wheel unchanged")
        for item in self.provenance["mapped_shared_objects_after_import"]:
            require(Path(item["path"]).stat().st_size == item["bytes"]
                    and digest(item["path"]) == item["sha256"], "observed shared object changed")
        return mapped_shared_objects()

def activate(lock_path, expected_lock_sha256):
    """Call only after a source/explicit execution GO, before fixed_schedule imports NumPy."""
    require(sys.flags.optimize == 0 and sys.dont_write_bytecode and sys.flags.isolated == 1,
            "unoptimized isolated no-bytecode process")
    require(not any(n in sys.modules for n in ("numpy", "scipy", "autograd")),
            "fresh process before third-party imports")
    for key, value in THREAD_ENV.items():
        require(os.environ.get(key) == value, "explicit one-thread environment")
    unexpected = sorted(k for k in os.environ
                        if ((k.startswith(("OMP_", "OPENBLAS_", "MKL_", "BLIS_", "VECLIB_", "NUMEXPR_",
                                          "NPY_", "SCIPY_", "AUTOGRAD_")) and k not in THREAD_ENV)
                            or k in ("LD_PRELOAD", "LD_LIBRARY_PATH")))
    require(not unexpected, "unreviewed numerical/runtime override keys")
    lock = read_pinned(lock_path, expected_lock_sha256)
    require(lock["schema"] == "hepta.learn.baselines.dependencies.v1", "dependency lock schema")
    python = lock["python"]
    require(str(Path(sys.executable).resolve()) == python["path"]
            and Path(python["path"]).stat().st_size == python["bytes"]
            and digest(python["path"]) == python["sha256"], "actual Python executable")
    for spec in lock["installed_packages"]:
        verify_installed(spec)
    wheel = lock["autograd_wheel"]
    path = Path(wheel["path"])
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == wheel["bytes"]
            and digest(path) == wheel["sha256"], "official admitted wheel")
    require(str(path) not in sys.path, "single explicit wheel activation")
    sys.path.insert(0, str(path))
    np = importlib.import_module("numpy")
    ag = importlib.import_module("autograd")
    anp = importlib.import_module("autograd.numpy")
    scipy = importlib.import_module("scipy")
    optimize = importlib.import_module("scipy.optimize")
    require(np.__version__ == "2.3.5" and scipy.__version__ == "1.16.3", "actual imported versions")
    require(str(np.__file__).startswith("/usr/lib/python3/dist-packages/numpy/")
            and str(scipy.__file__).startswith("/usr/lib/python3/dist-packages/scipy/")
            and str(ag.__file__) == str(path) + "/autograd/__init__.py"
            and str(anp.__file__) == str(path) + "/autograd/numpy/__init__.py", "actual module origins")
    require(ag.grad is importlib.import_module("autograd.differential_operators").grad,
            "actual HIPS grad entry")
    provenance = {"dependency_lock_sha256": expected_lock_sha256,
                  "autograd_wheel_sha256": wheel["sha256"],
                  "module_origins": {"numpy": np.__file__, "autograd": ag.__file__,
                                     "autograd.numpy": anp.__file__, "scipy": scipy.__file__},
                  "thread_environment": dict(THREAD_ENV),
                  "mapped_shared_objects_after_import": mapped_shared_objects(),
                  "scope": "actual package activation only; no task data, model prediction or parameter adoption"}
    return Dependencies(np, ag, anp, scipy, optimize.lsq_linear, provenance, lock)
