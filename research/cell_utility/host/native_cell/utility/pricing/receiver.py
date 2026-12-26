"""Use the existing synchronous gate. Store every calibrated score before releasing a turn."""
from contextlib import closing, contextmanager
import json
import subprocess
import sys
import time

from host import Controller
from host.adapter.receiver import Endpoint
from host.native_cell.owner import Native
from stream_owner import require
from ..reader import Ledger, catalog, reply
from ..replay import Link
from .latency import Reads
from .models import HostScores, MODELS, fingerprint, predict, structural


class Priced(Ledger):
    def __init__(self, owner, req):
        shadow = req["shadow"]
        super().__init__(owner, shadow, req["feedback"], approved=req["approved"])
        package = req["package"]
        weights = structural(owner, shadow)
        require(package["target"] == req["target"] and package["domain"] == owner.endpoint.domain
                and package["binding"] == fingerprint(weights, package["train"]), "calibration mismatch")
        self.host_scores = HostScores(owner.endpoint.domain, weights)
        self.cal = package["cal"]
        self.reads = Reads(owner, shadow)
        require(self.ordinary == self.reads.initialize(), "independent integer agreement")

    def predict(self, state, hint):
        depth = len(self.pending)
        receipt = super().predict(state, hint)
        p = self.pending[-1][2]
        z, actual = self.host_scores.at(depth, state)
        require(hint == actual, "host reconstruction changed action")
        with_cell = predict(z, state, p["cell"], self.cal)
        ordinary = self.reads.read("cached_count")
        cached = self.reads.read("cached_native")
        require(cached == ordinary == self.ordinary and
                with_cell == predict(z, state, ordinary[state], self.cal), "read path changed result")
        for key in tuple(p):
            if key not in ("pool", "two"):
                del p[key]
        p.update(with_cell)
        require(set(p) == set(MODELS), "incomplete probabilities")
        with self.owner.host._transaction():
            self.check()
        return receipt

    def settle(self, turns, approved):
        rows = super().settle(turns, approved)
        self.local = [[0,0] for _ in range(5)]
        return rows


@contextmanager
def reader(owner, path, shadow, feedback, target, package):
    start = time.perf_counter_ns()
    with subprocess.Popen([sys.executable, "-B", "-m", "host.native_cell.utility.pricing.receiver"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        link = Link(child)
        try:
            require(link.rpc("control", dict(path=str(path), domain=owner.endpoint.domain, target=target,
                        worker=str(owner.worker), shadow=shadow, feedback=feedback, approved=True,
                        package=package)) is True, "separate reader")
            link.start_ns = time.perf_counter_ns()-start
            yield link
        finally:
            child.stdin.close()
            require(child.wait(timeout=30) == 0, "receiver")


def main():
    stream = sys.stdin.buffer
    req = json.loads(stream.readline(8192))
    with closing(Controller(req["path"], req["domain"])) as host:
        owner = Native(Endpoint(host, catalog(req["domain"])), req["worker"])
        book = Priced(owner, req)
        reply(True)
        while raw := stream.readline(1024):
            reply(book.accept(json.loads(raw)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, PermissionError):
        reply(False)
