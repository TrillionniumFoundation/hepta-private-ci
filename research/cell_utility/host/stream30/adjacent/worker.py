"""Two isolated local processes. The timer owns the suffix, the desk sees requests in order."""
from collections import Counter
from contextlib import contextmanager
import json
from subprocess import Popen, PIPE
import sys
from time import process_time_ns as cpu, perf_counter_ns as now, sleep

from prefix import encoded
from stream_owner import require
from ..trial import offline
from ..connection.public import prepare, answer
from ..connection.worker import Port
from ..connection.model import begin, elapsed
from ..reuse.service import Ledger, Scope, fetch
from .model import project, candidates


class History:
    def __init__(self, root):
        data = project(root, False)
        self.rows, self.summary, self.live = {}, {}, None
        for label, wanted in (("first", (51, 16, 19, 32, 53)), ("repeat", (153, 45, 57, 95, 109))):
            episodes = [(j, i, runs) for (j, i, t), runs in data.items() if (t == 0) == (label == "first")]
            order = [(j, i, blocks) for j, i, runs in episodes for blocks in runs]
            sizes = [len(episodes), sum(bool(runs) for _, _, runs in episodes), len(order),
                     sum(len(b) for _, _, b in order), sum(len(k) for _, _, b in order for k in b)]
            require(tuple(sizes) == wanted, "historical denominator")
            self.rows[label], self.summary[label] = order, sizes

    def command(self, verb, *args):
        if verb == "begin":
            require(self.live is None, "single stage")
            j, i, blocks = self.rows[args[0]][args[1]]
            self.live = iter(blocks)
            return j, i, next(self.live)
        require(verb == "reveal" and self.live is not None, "stage active")
        while (remaining := args[0]-now()) > 0:
            sleep(remaining/1e9)
        batch = next(self.live, None)
        if batch is None:
            self.live = None
        return now(), batch

    def idle(self):
        return self.live is None


class Office:
    def __init__(self, engine, db):
        self.state = Ledger(engine, db)
        self.summary = []
        self.clear()

    def clear(self):
        self.approved = ()
        self.state.keep.clear()
        self.bill = [0]*5

    def idle(self):
        return self.state.scope is None and not self.state.keep and self.state.pending is None

    def propose(self, scope, seq, pos, grant):
        s = self.state
        s.check(scope)
        if grant is not True or not scope.reuse:
            raise PermissionError("no preparation")
        require(seq == s.last and s.pending is None and not s.keep and
                type(pos) is int and 0 <= pos < len(self.approved), "single authorized candidate")
        key = self.approved[pos][0]
        t = begin()
        data = fetch(s.engine, s.rows, "full", key)
        s.keep[key] = encoded(data).decode("ascii")
        ready = now()
        work = elapsed(t)
        t = begin()
        require(data == answer(s.rows, key[1:], connect=True), "preparation mismatch")
        self.bill = [ready, *work, *elapsed(t)]

    def command(self, verb, *args):
        s = self.state
        if verb == "open":
            require(self.idle(), "only one live stage")
            scope = Scope(*args[0])
            require(scope.contract == "full" and not scope.merge and scope.strategy == "one",
                    "no incidental reuse")
            s.open(scope)
            return True
        lease = Scope(*args[0])
        s.check(lease)
        if verb == "prepare":
            self.propose(lease, *args[1:])
            return None
        if verb == "retire":
            s.keep.clear()
            self.approved = ()
            return True
        if verb == "release":
            bill = self.bill
            s.close()
            self.clear()
            return bill
        if verb == "read":
            _, seq, group = args
            batch = tuple(map(tuple, group))
            response, charges = s.request(lease, seq, batch)
            done = now()
            bill = self.bill
            self.clear()
            self.approved = candidates(batch)
            return response, charges, bill, done
        require(verb == "settle", "known pipe operation")
        _, seq, yes = args
        s.settle(lease, seq, yes)
        # The base ledger would keep the last ordinary position. Never make that available.
        s.keep.clear()
        if yes is not True:
            self.clear()
        return 0, 0


def child(which, root):
    def send(data):
        sys.stdout.buffer.write(encoded(data)+b"\n")
        sys.stdout.buffer.flush()
    with offline():
        t = begin()
        endpoint = History(root) if which == "timer" else Office(*prepare(root))
        send([endpoint.summary, elapsed(t)])
        for line in sys.stdin.buffer:
            cmd = json.loads(line)
            if cmd == ["meter"]:
                send(cpu())
            elif cmd == ["stop"]:
                require(endpoint.idle(), "clean stop")
                send(cpu())
                return
            else:
                try:
                    value = endpoint.command(*cmd)
                except PermissionError:
                    if cmd[0] == "prepare":
                        raise
                    value = "denied"
                if value is not None:
                    send(value)
                del value
            del cmd
        raise ValueError("local pipe stopped mid-request")


@contextmanager
def launch(which, root, times):
    t = begin()
    script = (f"import sys;sys.path[:]={sys.path!r};"
              f"from {__package__}.worker import child; child({which!r},{str(root)!r})")
    with Popen([sys.executable, "-IB", "-c", script], stdin=PIPE, stdout=PIPE, stderr=PIPE) as worker:
        try:
            pipe = Port(worker)
            volumes, cost = pipe.get()
            times[which+"_start"] = [*elapsed(t), *cost]
            yield pipe, volumes
            t = begin()
            used = pipe.call("stop")
            worker.stdin.close()
            require(worker.wait(timeout=15) == 0, "child exit")
            times[which+"_stop"] = elapsed(t)
            times[which+"_bill"] = [used, pipe.tx, pipe.rx]
        except BaseException:
            if worker.poll() is None:
                worker.kill()
            raise
