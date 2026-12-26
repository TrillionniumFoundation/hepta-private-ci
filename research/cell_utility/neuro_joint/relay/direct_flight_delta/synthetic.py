from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.simulator import check, encode
from .build import build, HERE
from .kernel import verify, repeat
from .exhaustive import fixtures, exhaustive, random_walk

FILES = ("__init__.py", "PLAN.md", "PROOF.md", "codec.py", "delta.c", "delta.hia", "build.py",
         "kernel.py", "exhaustive.py", "test_delta.py", "synthetic.py", "../../../hia_online/rn64/ldl/check.py")


def bind(tmp):
    _, calls, meta, clocks = build(tmp)
    source = {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    return calls, dict(source=source, compiler=meta), clocks


def main(direction, clock):
    check(direction in ("0", "1"), "direction")
    with TemporaryDirectory() as tmp:
        calls, source, times = bind(Path(tmp))
        args = list(fixtures())
        evidence = dict(source=source, checks=exhaustive(), native=verify(calls, args), simulated=random_walk())
        times["warm"] = repeat(calls, args, bool(int(direction)))
    Path(clock).write_bytes(encode(times)+b"\n")
    return evidence


if __name__ == "__main__":
    print(encode(main(*sys.argv[1:])).decode())
