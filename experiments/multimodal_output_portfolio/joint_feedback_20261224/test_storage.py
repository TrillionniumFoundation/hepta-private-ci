"""Explicit alternate storage for private integration fixtures only. Deadlines stay identical."""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory

BINDING={
    "request_baseline.py":"0fb3d6b742599f601e0b8fe416724a03f9d7bfa119e1e35f175a8c3742c43cda",
    "request_run.py":"7842e9eb500d730dc9f620f8f7c5bc7ff1bfffe3cafe4f54e9c5b3870e1deb48",
    "owner_run.py":"1a4cccd7c7452228d269798976215fe78720bc9f49aa0f46702daec96ba56edd"
}


@contextmanager
def ram_fixtures(module):
    # Only replace the module-local directory factory in a dedicated, single-use runner.
    path=Path(module.__file__)
    if sha256(path.read_bytes()).hexdigest()!=BINDING[path.name] or module.TemporaryDirectory is not TemporaryDirectory:
        raise ValueError("unbound runner")
    def directory(*,prefix,dir):
        if dir!="/tmp":
            raise ValueError("unexpected scratch")
        return TemporaryDirectory(prefix=prefix,dir="/dev/shm")
    previous={k:os.environ.get(k) for k in ("RUST_MIN_STACK","TMPDIR")}
    with TemporaryDirectory(prefix="p",dir="/dev/shm")as root:
        try:
            os.environ.update(RUST_MIN_STACK="33554432",TMPDIR=root)
            module.TemporaryDirectory=directory
            yield
        finally:
            module.TemporaryDirectory=TemporaryDirectory
            for k,v in previous.items():
                if v is None:
                    os.environ.pop(k,None)
                else:
                    os.environ[k]=v
