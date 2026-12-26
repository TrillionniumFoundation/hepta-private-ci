from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_retry.policy import POLICIES, decide, path
from .build import build
from .kernel import Native, check_native
from .warm import repeat

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "build.py", "trigger.c", "trigger.hia",
         "kernel.py", "warm.py", "test_trigger.py", "../direct_flight_retry/source.json",
         "../direct_flight_retry/selection.json")


def lock(metadata):
    return dict(files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}, build=metadata)


def measure(repo, role, reverse, selected, decision):
    t = tick()
    clocks = {}
    src = provider(repo, role, reverse, False, clocks.setdefault("harness", {}))
    _, daily = inputs(src, -1)
    clocks["setup"] = elapsed(t)
    start = tick()
    observed = {k: path(src, daily, 4, k, reverse, decision)[0] for k in POLICIES}
    clocks["policies"] = elapsed(start)
    check(observed == selected[role]["observed"]["panels"]["4"][0], "selected paths")
    result = dict(physical=src.accounting(), trace=digest(observed))
    clocks["total"] = elapsed(t)
    return result, clocks


def execute(repo, order, clock, calls, source, startup):
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "lock")
    dependencies()
    selected = json.loads((RETRY/"selection.json").read_bytes())
    check(selected["source"] == retry_lock(), "retry lock")
    c = check_native(calls["c"])
    check(c == check_native(calls["hia"]), "fixtures")
    reverse = bool(int(order))
    times = dict(units="ns [wall,cpu]", reverse=int(reverse), build=startup)
    result = dict(source=source, selection=digest(selected), fixtures=c)
    backends = {"python": decide, "hia": Native(calls["hia"]), "c": Native(calls["c"])}
    for role in ("original", "exchanged"):
        clocks, outputs = {}, []
        for name in (reversed(backends) if reverse else backends):
            out, clocks[name] = measure(repo, role, reverse, selected, backends[name])
            outputs.append(out)
        check(outputs.count(outputs[0]) == len(outputs), "backend parity")
        args = []

        def record(*values):
            args.append(values)
            return decide(*values)
        traced, clocks["traced"] = measure(repo, role, reverse, selected, record)
        check(traced == outputs[0] and len(args) == len(POLICIES)*576, "replay coverage")
        clocks["warm"] = repeat(calls, args, reverse)
        result[role] = dict(**traced, frames=len(args), inputs=digest(args))
        times[role] = clocks
    Path(clock).write_bytes(encode(times)+b"\n")
    return result


def run(*args):
    with TemporaryDirectory() as folder:
        _, calls, metadata, startup = build(Path(folder))
        source = lock(metadata)
        if not args:
            return source
        return execute(*args, calls, source, startup)


if __name__ == "__main__":
    print(encode(run(*sys.argv[1:])).decode())
