from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import elapsed, lock as base_lock, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_audit.run import HERE as AUDIT, lock as audit_lock
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .build import HERE, build
from .driver import check_history, online
from .test_hia import verify
from .warm import warm

FILES = ("PLAN.md", "PROOF.md", "__init__.py", "audit.hia", "audit.c", "build.py", "driver.py",
         "kernel.py", "warm.py", "run.py", "test_hia.py", "../direct_flight_audit/source.json",
         "../direct_flight_audit/audit.json", "../direct_flight_stream/trajectory.json",
         "../direct_flight_stream/source.json", "../direct_flight/source.json",
         "../../../hia_online/rn64/ldl/check.py")
BACKENDS = ("python", "hia", "c")


def bind(folder):
    t = tick()
    program, calls, images, times = build(folder)
    times["build_total"] = elapsed(t)
    t = tick()
    checked = verify(calls, program)
    times["synthetic"] = elapsed(t)
    source = {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    return calls, dict(source=source, images=images, checks=checked), times


def run(folder, repo, order, clock):
    start = tick()
    calls, source, build_times = bind(folder)
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "source")
    old = json.loads((STREAM/"trajectory.json").read_bytes())
    audit = json.loads((AUDIT/"audit.json").read_bytes())
    check(old["source"] == stream_lock() and base_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes())
          and audit["source"] == audit_lock() and audit["trajectory"] == digest(old), "previous pins")
    reverse = bool(int(order))
    clocks = dict(build=build_times, units="ns [wall,cpu]", reverse=int(reverse), online={})
    engines = {}
    for key in reversed(BACKENDS) if reverse else BACKENDS:
        engines[key], clocks["online"][key] = online(repo, old, audit["result"], calls.get(key), reverse)
    t = tick()
    for engine in engines.values():
        check_history(engine, engines["python"])
    clocks["check"] = elapsed(t)
    data, clocks["warm"] = warm(engines["python"], calls, reverse)
    clocks["total"] = elapsed(start)
    Path(clock).write_bytes(encode(clocks)+b"\n")
    return dict(source=digest(source), audit=digest(audit), frames=data, methods=BACKENDS,
                exact=True, masks=576*8, columns=256, rows=384, private=8,
                service=audit["result"]["serving"], extras=audit["result"]["extra"]["all"])


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        output = bind(Path(tmp))[1] if len(sys.argv) == 1 else run(Path(tmp), *sys.argv[1:])
        print(encode(output).decode())
