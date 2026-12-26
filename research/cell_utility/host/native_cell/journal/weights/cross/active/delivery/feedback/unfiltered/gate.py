"""These public schedules never depend on an answer, an old prediction or an approval."""
from contextlib import contextmanager
from pathlib import Path
import select
import subprocess
import sys
from time import perf_counter_ns as clock

from host import SHADOW
from stream_owner import require
from ..utility.route import Route


def byte(process):
    require(select.select([process.stdout], [], [], 15)[0], "status timeout")
    return process.stdout.read(1)


@contextmanager
def polling(folder, meter):
    start = clock()
    process = subprocess.Popen([sys.executable, "-I", "-B", Path(__file__).with_name("check.py"),
                                folder/"service.sqlite"], env={}, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        require(byte(process) == b"R", "verifier")
        meter.update(starts=1, received=1, start_ns=clock()-start)

        def poll(stats, *, claim=False):
            s = clock()
            process.stdin.write(b"C" if claim else b"V")
            process.stdin.flush()
            line = byte(process)
            require(line in (b"0", b"1"), "unconfirmed")
            stats.update(queries=1, received=1, sent=1, check_ns=clock()-s, denied=int(line == b"0"))
            return line == b"1"

        require(poll(meter, claim=True), "no approved source")
        yield poll
    finally:
        t = clock()
        process.stdin.close()
        code = process.wait(timeout=15)
        process.stdout.close()
        require(code == 0, "verifier failure")
        meter.update(close_ns=clock()-t)


class Local(Route):
    """Static S requires only the current service approval, with no learned source."""
    def usable(self):
        with self.owner.host._transaction():
            self.owner._authorize(self.owner.reader, SHADOW)
        return True


def install(owner, snapshot):
    with owner.host._transaction():
        owner._valid(snapshot)
        require(snapshot.count == 1, "one approved event")
        owner.db.execute("CREATE TABLE use_scope(epoch INT,enabled INT,granted INT)")
        owner.db.execute("INSERT INTO use_scope VALUES(?,1,0)", (owner._epoch(),))


def disable(owner):
    with owner.host._transaction():
        owner.db.execute("UPDATE use_scope SET enabled=0")
