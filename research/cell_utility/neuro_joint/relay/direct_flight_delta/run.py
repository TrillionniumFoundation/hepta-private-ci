from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_factor.run import HERE as FACTOR, lock as factor_lock
from .build import HERE
from .synthetic import bind
from .replay import perform

FILES = ("run.py", "replay.py", "test_replay.py", "synthetic.json",
         "../direct_flight_factor/source.json", "../direct_flight_factor/selection.json",
         "../direct_flight_retry/source.json", "../direct_flight_socket/protocol.py")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock):
    source = lock()
    check(order in ("0", "1") and json.loads((HERE/"source.json").read_bytes()) == source, "lock")
    start = tick()
    dependencies()
    check(retry_lock() == json.loads((RETRY/"source.json").read_bytes()), "source")
    prior = json.loads((FACTOR/"selection.json").read_bytes())
    check(prior["source"] == factor_lock(), "previous")
    reverse = bool(int(order))
    result = dict(source=source, selection=digest(prior))
    with TemporaryDirectory() as tmp:
        calls, meta, startup = bind(Path(tmp))
        check(meta == json.loads((HERE/"synthetic.json").read_bytes())["source"], "native images")
        times = dict(reverse=int(reverse), units="ns [wall,cpu]", build=startup)
        for name in ("original", "exchanged"):
            clocks = times.setdefault(name, {})
            src = provider(repo, name, reverse, False, clocks.setdefault("harness", {}))
            data = perform(src, reverse, prior[name]["observed"], clocks, calls)
            result[name] = dict(physical=src.accounting(), report=data)
    times["total"] = elapsed(start)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return result


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
