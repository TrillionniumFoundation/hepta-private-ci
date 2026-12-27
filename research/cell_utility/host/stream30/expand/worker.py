"""Ordered local pipes. The downstream consumer gets counts and its own selections only."""
from contextlib import contextmanager
import json
import random
import sys
from subprocess import PIPE, Popen
from time import perf_counter_ns as now, process_time_ns as cpu

from prefix import encoded
from stream_owner import require
from ..trial import offline
from ..connection.public import prepare
from ..connection.model import begin, elapsed
from ..connection.worker import Port
from .service import Service, Approval
from .model import selected


def check(approval):
    if not (approval.normal and approval.review and now() < approval.expires):
        raise PermissionError("expired")


class Reader:
    def __init__(self):
        self.clear()

    def clear(self):
        self.active = self.counts = self.chosen = None

    def choose(self, approval, counts, contract, seed):
        check(approval)
        require(self.active is None, "previous receipt")
        randomizer = random.Random(seed)
        coins = [randomizer.randrange(2) for _ in counts] if contract == "half" else ()
        self.active, self.counts = approval, counts
        self.chosen = selected(counts, contract, coins)
        return self.chosen

    def finish(self, approval, answers):
        try:
            check(approval)
            if approval != self.active or not approval.details:
                raise PermissionError("no consumer scope")
            require([i for i, _ in answers] == self.chosen, "wrong items")
            require(all(len(v) == self.counts[i] for i, v in answers), "detail counts")
            return [len(answers), sum(len(rows) for _, rows in answers)]
        finally:
            self.clear()


def handle(endpoint, cmd):
    name, *args = cmd
    if name == "counts":
        lease, keys, methods = args
        return endpoint.request(Approval(*lease), list(map(tuple, keys)), methods)
    if name == "more":
        return endpoint.more(Approval(*args[0]), args[1])
    if name == "cancel":
        endpoint.drop() if isinstance(endpoint, Service) else endpoint.clear()
        return True
    if name == "choose":
        return endpoint.choose(Approval(*args[0]), *args[1:])
    if name == "finish":
        return endpoint.finish(Approval(*args[0]), args[1])
    require(name == "meter", "unknown local command")
    return cpu()


def child(which, root):
    def reply(msg):
        sys.stdout.buffer.write(encoded(msg)+b"\n")
        sys.stdout.buffer.flush()
    with offline():
        t = begin()
        node = Service(*prepare(root)) if which == "flight" else Reader()
        reply(elapsed(t))
        for line in sys.stdin.buffer:
            cmd = json.loads(line)
            if cmd == ["stop"]:
                require((node.approval if which == "flight" else node.active) is None, "dangling scope")
                reply(cpu())
                return
            try:
                reply(handle(node, cmd))
            except PermissionError:
                reply("denied")
            del cmd
        raise ValueError("unfinished local endpoints")


@contextmanager
def start(which, root, phases):
    t = begin()
    code = (f"import sys;sys.path[:]={sys.path!r};"
            f"from {__package__}.worker import child; child({which!r},{str(root)!r})")
    with Popen([sys.executable, "-IB", "-c", code], stdin=PIPE, stdout=PIPE, stderr=PIPE) as proc:
        try:
            port = Port(proc)
            ready = port.get()
            phases[which+"_startup"] = [*elapsed(t), *ready]
            yield port
            t = begin()
            usage = port.call("stop")
            proc.stdin.close()
            require(proc.wait(timeout=15) == 0, "stop")
            phases[which+"_stop"] = elapsed(t)
            phases[which+"_account"] = [usage, port.tx, port.rx]
        except BaseException:
            if proc.poll() is None:
                proc.kill()
            raise
