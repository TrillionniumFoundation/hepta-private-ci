"""All commands are scoped to a single disposable local lesson and one client."""
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as clock

from stream_owner import require
from ..unfiltered.gate import byte


def install(owner):
    with owner.host._transaction():
        owner._valid()
        require(len(owner.grants) == 1, "one observation")
        owner.db.execute("CREATE TABLE scope(epoch INT, enabled INT, claimed INT,"
                         "policy TEXT, purpose TEXT, expected TEXT)")
        owner.db.execute("INSERT INTO scope VALUES(?,1,0,?,?,?)",
                         (owner._epoch(), owner.policy, owner.purpose, owner.endpoint.policy))


@contextmanager
def service(directory, setup):
    t = clock()
    p = subprocess.Popen([sys.executable, "-I", "-B", Path(__file__).with_name("responder.py"),
                          directory/"service.sqlite"], env={}, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        require(byte(p) == b"R", "endpoint startup")
        setup.update(starts=1, received=1, start_ns=clock()-t)

        def ask(frame, meter):
            begin = clock()
            p.stdin.write(frame)
            p.stdin.flush()
            result = byte(p)
            require(result in (b"0", b"1"), "unexpected response")
            meter.update(sent=1, received=1, n=1, ns=clock()-begin, one=int(result == b"1"))
            return result == b"1"

        require(ask(b"C", setup), "missing contract")
        yield ask
    finally:
        t = clock()
        p.stdin.close()
        code = p.wait(timeout=20)
        p.stdout.close()
        require(code == 0, "endpoint exit")
        setup.update(close_ns=clock()-t)
