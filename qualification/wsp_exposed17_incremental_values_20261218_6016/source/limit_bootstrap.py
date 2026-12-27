"""Isolated child limits before executing the byte-pinned incremental worker."""
import hashlib
import os
from pathlib import Path
import resource
import sys


def main():
    if len(sys.argv) != 6:
        raise ValueError("worker path/SHA/size and protocol path/SHA required")
    worker, worker_sha, worker_size, protocol, protocol_sha = sys.argv[1:]
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise ValueError("available CPU required")
    os.sched_setaffinity(0, {allowed[0]})
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    sys.set_int_max_str_digits(10000)
    os.umask(0o077)
    path = Path(worker).resolve()
    expected = Path(__file__).resolve().parent / "incremental_worker.py"
    if path != expected or path.is_symlink():
        raise ValueError("exact local worker path")
    raw = path.read_bytes()
    if len(raw) != int(worker_size) or len(raw) > 64 * 1024 or \
            hashlib.sha256(raw).hexdigest() != worker_sha:
        raise ValueError("worker bytes changed")
    sys.argv = [str(path), protocol, protocol_sha]
    exec(compile(raw, str(path), "exec"),
         {"__name__": "__main__", "__file__": str(path), "__package__": None})


if __name__ == "__main__":
    main()
