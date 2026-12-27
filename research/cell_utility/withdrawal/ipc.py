"""Private multiprocessing Pipes between trusted local processes. No public sockets."""

from contextlib import closing
import multiprocessing as mp
from time import monotonic_ns

from .authority import Host, Refused, Service, check

CTX = mp.get_context("spawn")


class Offline(ConnectionError):
    pass


def worker(link, kind, args, kwargs, barrier):
    cls = Service if kind == "service" else Host
    methods = (("view", "commit", "issue", "update") if kind == "service"
               else ("install", "observe", "use"))
    with closing(link), closing(cls(*args, **kwargs)) as obj:
        link.send(("ready", getattr(obj, "session", None)))
        while True:
            try:
                name, values, parallel, lose_ack = link.recv()
            except EOFError:
                return
            if parallel:
                barrier.wait(timeout=10)
            start = monotonic_ns()
            try:
                check(name in methods, "operation")
                result = getattr(obj, name)(*values)
            except Refused as exc:
                link.send(("refused", str(exc), start, monotonic_ns()))
            else:
                if lose_ack:
                    return
                link.send(("ok", result, start, monotonic_ns()))


class Peer:
    def __init__(self, kind, *args, barrier=None, **kwargs):
        self.link, other = CTX.Pipe()
        self.process = CTX.Process(target=worker, args=(other, kind, args, kwargs, barrier))
        self.process.start()
        other.close()
        status, self.session = self._receive()
        check(status == "ready", "peer startup")

    def _receive(self):
        try:
            if self.link.poll(20):
                return self.link.recv()
        except (OSError, EOFError) as exc:
            raise Offline("peer disconnected") from exc
        self.link.close()
        raise Offline("timeout")

    def send(self, name, *values, parallel=False, lose_ack=False):
        try:
            self.link.send((name, values, parallel, lose_ack))
        except (OSError, EOFError) as exc:
            raise Offline("link closed") from exc

    def receive(self):
        status, value, self.start, self.finish = self._receive()
        if status == "refused":
            raise Refused(value)
        check(status == "ok", "protocol")
        return value

    def call(self, name, *values, **options):
        self.send(name, *values, **options)
        return self.receive()

    def disconnect(self):
        self.link.close()

    def close(self):
        self.disconnect()
        self.process.join(10)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(5)
        check(self.process.exitcode == 0, "abnormal exit")
