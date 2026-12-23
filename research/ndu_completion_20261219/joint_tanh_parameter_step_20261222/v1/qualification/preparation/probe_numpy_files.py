"""Read ordinary files in three previously observed NumPy installation roots."""
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time

SITE = Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages")
OUTPUT = Path("/home/qian-qi/.cache/ndu-joint-step-qualification-282018167c22-v1/runtime_metadata_v1")
ROOTS = ("numpy", "numpy.libs", "numpy-2.3.5.dist-info")


def need(ok, label):
    if not ok:
        raise ValueError(label)


def identity(path):
    need(path.is_file() and not path.is_symlink(), "ordinary_runtime_file")
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, key) == getattr(after, key) for key in fields), "stable_file_read")
    return dict(path=str(path), resolved_path=str(path.resolve(strict=True)),
                bytes=after.st_size, nlink=after.st_nlink, sha256=digest.hexdigest())


def collect():
    need(SITE.resolve(strict=True) == SITE, "observed_site_canonical")
    rows = {}
    for name in ROOTS:
        root = SITE / name
        need(root.is_dir() and not root.is_symlink(), "observed_package_directory")
        for directory, dirs, names in os.walk(root, followlinks=False):
            current = Path(directory)
            need(current.resolve(strict=True) == current, "no_implicit_directory_link")
            need(all(not (current / d).is_symlink() for d in dirs), "no_package_directory_links")
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for filename in sorted(names):
                path = current / filename
                need(not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode), "ordinary_package_member")
                if path.suffix == ".pyc":
                    continue
                rows[str(path)] = identity(path)
    need(10 < len(rows) < 5000, "bounded_numpy_inventory")
    return rows


def main():
    started = time.monotonic()
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and sys.flags.optimize == 0 and __debug__, "I_S_B_no_O")
    need("numpy" not in sys.modules and "torch" not in sys.modules, "no_numerical_import")
    python = identity(Path("/usr/bin/python3.14"))
    need(python["bytes"] == 7477160 and python["sha256"] ==
         "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41", "retained_python")
    def timeout(signum, frame):
        raise TimeoutError("metadata_absolute_50s")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, started + 50 - time.monotonic()))
    before = collect()
    after = collect()
    need(before == after and time.monotonic() < started + 50, "complete_stable_snapshot")
    OUTPUT.mkdir(parents=True, exist_ok=False)
    result = dict(schema="hepta.joint-step.numpy-runtime-files.v1", files=before,
                  python=python, python_version=sys.version, roots=[str(SITE / n) for n in ROOTS],
                  excluded="__pycache__ directories and .pyc; -X fresh cache is required for science",
                  before_after_equal=True, numerical_imports=0, model_calls=0,
                  elapsed_before_write=time.monotonic() - started)
    data = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (OUTPUT / "NUMPY_FILES.json").open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    need(time.monotonic() < started + 50, "deadline_after_output")
    print(json.dumps(dict(files=len(before), bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                          numerical_imports=0)), flush=True)
    need(time.monotonic() < started + 50, "deadline_after_stdout")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

