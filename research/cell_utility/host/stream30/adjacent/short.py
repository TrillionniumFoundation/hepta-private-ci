"""Extra simulated minimum contract only. Never used in the historical next-batch experiment."""
from contextlib import contextmanager
import json
from subprocess import Popen, PIPE
import sys
from time import process_time_ns as cpu

from prefix import encoded
from stream_owner import require
from ..connection.model import begin, elapsed
from ..connection.public import prepare
from ..connection.worker import Port
from ..expand.model import features, selected
from ..expand.service import Service
from ..expand.worker import handle
from ..trial import offline

MODES = "LRIHTUXFJGQ"


def resolve(mode, j, i, batch, models, *, teach=True):
    if mode in "LRI":
        return mode, None
    if mode == "Q":
        # Receipt matched means a prepared nonempty result was actually selected.
        return "L", None
    if mode in "HTUX" and teach:
        return mode, models[mode, j, i]
    if mode == "J":
        return "H", {x: not x[2] for x in features(batch)}
    if len(batch) == 1:
        return "L", None
    if mode == "G" and teach:
        return "H", models["H", j, i]
    return "R", None


class Internal(Service):
    def request(self, lease, batch, rules):
        # Q is expressly authorized to share the public minimum rule at the service.
        if "Q" not in rules:
            return super().request(lease, batch, rules)
        require(all(r == "Q" for r in rules), "known contract only")
        if not (lease.eager and lease.retain and lease.details):
            return super().request(lease, batch, ["R"] * len(batch))
        response, active, work = super().request(lease, batch, ["I"] * len(batch))
        work = list(work)
        if active:
            t = cpu()
            want = selected([n for n, _ in response], "min")
            require(len(want) == 1, "one nonempty selection")
            extra, charges = super().more(lease, want)
            k, full = extra[0]
            require(k == want[0] and len(full) == response[k][0], "predicted local item")
            response[k][1] = full
            work[0] = 1
            # Reuse stored metric slot for a Q-only overflow reread; no S arm here.
            work[1] = charges[0]
            work[-1] += cpu()-t
        return response, False, work


class Capture:
    def __init__(self, pipe, mode):
        self.pipe, self.mode = pipe, mode
        self.flags = self.sent = None

    def call(self, name, *args):
        if name != "counts":
            return self.pipe.call(name, *args)
        lease, keys, rules = args
        if self.mode == "Q":
            rules = ["Q"]*len(keys)
        reply = self.pipe.call(name, lease, keys, rules)
        items = reply[0]
        self.flags = tuple(n > 0 for n, _ in items)
        self.sent = tuple(i for i, (_, rows) in enumerate(items) if rows is not None)
        return reply


def child(root):
    def reply(data):
        sys.stdout.buffer.write(encoded(data)+b"\n")
        sys.stdout.buffer.flush()
    with offline():
        t = begin()
        active = Internal(*prepare(root))
        reply(elapsed(t))
        for line in sys.stdin.buffer:
            message = json.loads(line)
            if message == ["stop"]:
                require(active.approval is None, "no surviving query")
                reply(cpu())
                return
            try:
                reply(handle(active, message))
            except PermissionError:
                reply("denied")
            del message
        raise ValueError("worker stopped mid-batch")


@contextmanager
def launch(root, phases):
    t = begin()
    code = (f"import sys;sys.path[:]={sys.path!r};"
            f"from {__package__}.short import child; child({str(root)!r})")
    with Popen([sys.executable, "-IB", "-c", code], stdin=PIPE, stdout=PIPE, stderr=PIPE) as proc:
        try:
            port = Port(proc)
            phases["flight_startup"] = [*elapsed(t), *port.get()]
            yield port
            t = begin()
            usage = port.call("stop")
            proc.stdin.close()
            require(proc.wait(timeout=15) == 0, "normal exit")
            phases["flight_stop"] = elapsed(t)
            phases["flight_account"] = [usage, port.tx, port.rx]
        except BaseException:
            if proc.poll() is None:
                proc.kill()
            raise
