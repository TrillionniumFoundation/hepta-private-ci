"""One ordered service and one local pipe. Only the current batch crosses the boundary."""
from contextlib import contextmanager
import json
from subprocess import Popen, PIPE
import sys
from time import process_time_ns as cpu

from prefix import encoded
from stream_owner import require
from ..trial import offline
from ..connection.public import prepare
from ..connection.worker import Port
from ..connection.model import begin, elapsed
from .service import Ledger, Scope


def respond(worker, cmd):
    verb, *args = cmd
    if verb == "open":
        worker.open(Scope(*args))
    elif verb == "close":
        worker.close()
    elif verb == "read":
        scope, seq, keys = args
        return worker.request(Scope(*scope), seq, tuple(tuple(k) for k in keys))
    elif verb == "settle":
        scope, seq, yes = args
        return worker.settle(Scope(*scope), seq, yes)
    else:
        require(verb == "meter", "unsupported request")
        return cpu()
    return True


def child(root):
    def send(data):
        sys.stdout.buffer.write(encoded(data)+b"\n")
        sys.stdout.buffer.flush()
    with offline():
        start = begin()
        ledger = Ledger(*prepare(root))
        send(elapsed(start))
        for raw in sys.stdin.buffer:
            cmd = json.loads(raw)
            if cmd == ["stop"]:
                require(not ledger.keep and ledger.scope is None and ledger.pending is None, "dirty stop")
                send(cpu())
                return
            try:
                send(respond(ledger, cmd))
            except PermissionError:
                send("denied")
            del cmd
        raise ValueError("unexpected closure")


@contextmanager
def launch(root, stages):
    start = begin()
    source = (f"import sys;sys.path[:]={sys.path!r};"
              f"from {__package__}.worker import child; child({str(root)!r})")
    with Popen([sys.executable, "-IB", "-c", source], stdin=PIPE, stdout=PIPE, stderr=PIPE) as process:
        try:
            wire = Port(process)
            ready = wire.get()
            stages["open"] = [*elapsed(start), *ready]
            yield wire
            start = begin()
            total = wire.call("stop")
            process.stdin.close()
            require(process.wait(timeout=15) == 0, "exit")
            stages["close"] = elapsed(start)
            stages["worker"] = [total, wire.tx, wire.rx]
        except BaseException:
            if process.poll() is None:
                process.kill()
            raise
