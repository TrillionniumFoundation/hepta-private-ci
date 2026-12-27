"""Run the unchanged eight stages with a two-bit vacancy indicator and late repair."""
from contextlib import contextmanager
import json
from pathlib import Path
from socket import AF_UNIX, SOCK_SEQPACKET, SHUT_WR, socketpair
from subprocess import Popen, PIPE
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_crosssync import driver as prior
from .node import check, CATALOG, HEADER, PART, bit, offer
from .cases import sweep

ROOT = Path(__file__).parent


@contextmanager
def local(paths):
    links, tasks, reports = [], [], []
    try:
        for s, path in enumerate(paths):
            parent, writer = socketpair(AF_UNIX, SOCK_SEQPACKET)
            with writer:
                links.append(parent)
                parent.settimeout(30)
                fd = writer.fileno()
                command = [sys.executable, "-B", "-m", __package__+".node", str(fd), str(s), str(path)]
                tasks.append(Popen(command, pass_fds=(fd,), stdout=PIPE))
        yield links, reports
        for link in links:
            link.shutdown(SHUT_WR)
        for task in tasks:
            data, _ = task.communicate(timeout=30)
            check(task.returncode == 0)
            reports.append(json.loads(data))
    finally:
        for link in links:
            link.close()
        for task in tasks:
            if task.poll() is None:
                task.terminate()
                task.wait()


class Vacant(prior.Exchange):
    def poll(self, s, step, route, half):
        m = self.m
        if step == 1 and (s, "first") in self.previous:
            for packet in self.previous[s, "first"]:
                self.replay(s, packet, "late")
            check(not m.ready() and s not in m.seen)
        if step == 7:
            self.replay(s, self.previous[s, "retired"], "late")
            check(s not in m.seen)
        vacant = 3 ^ m.present(s)
        self.send(s, offer(m, s))
        catalog = self.receive(s, 10)
        lost = step == 3 and s == route[1]
        if lost:
            self.discard(catalog)
        else:
            check(m.receive(s, catalog) == "applied")
            if step in (3, 4):
                check(m.cells[2*s+half] is None)
                self.row["withdrawn_at_catalog"] += 1
            if step == 4:
                self.previous[s, "retired"] = catalog
        # Information from a discarded datagram is used only to drain the
        # fault-injection channel. It is never supplied to the receiver.
        attached = CATALOG.unpack_from(catalog, 5)[2] & vacant
        renewed = 0 if lost else m.missing(s) & ~vacant
        bodies = []
        for i in (0, 1):
            if not bit(attached, i):
                continue
            data = self.receive(s, 35)
            check(HEADER.unpack_from(data)[0] == PART+2*s+i)
            bodies.append(data)
            self.row["data"] += 1
            if lost or (step == 5 and s == route[0] and i == half):
                self.discard(data)
                continue
            check(m.receive(s, data) == "applied")
            self.row["data_applied"] += 1
            if step == 6 and s == route[0] and i == half:
                self.replay(s, data, "repeat")
        for i in (0, 1):
            if bit(renewed, i):
                self.send(s, m.fetch(s, i))
                data = self.receive(s, 35)
                check(m.receive(s, data) == "applied")
                self.row.update(data=1, data_applied=1, extra_fetch=1)
        if step == 1:
            check(len(bodies) == 2)
            self.previous[s, "first"] = (catalog, bodies[half])
        if step == 3:
            for packet in self.previous[s, "first"]:
                self.replay(s, packet, "late")
        if step == 5:
            self.replay(s, self.previous[s, "retired"], "late")


def main(path):
    start = prior.now()
    reference = json.loads((prior.ROOT/"results.json").read_bytes())
    check(prior.digest(path) == reference["packet"])
    for key, stamp in reference["files"].items():
        check(prior.digest(prior.ROOT/key) == stamp)
    condition = sweep()
    times = dict(preflight=prior.elapsed(start))
    with TemporaryDirectory(prefix="vacancy-") as root:
        t = prior.now()
        jobs, paths = prior.prepare(path, root)
        times["prepare"] = prior.elapsed(t)
        t = prior.now()
        with local(paths) as (links, metadata):
            view = Vacant(links, "empty")
            view.exercise(jobs)
        result, times["exchange"] = view.close(metadata)
        times["cycle"] = prior.elapsed(t)
    original = reference["results"]["have"]
    check(result["decisions"] == original["decisions"])
    for ours, old in zip(result["steps"], original["steps"], strict=True):
        check(ours["tx"]+15*2808 == old["tx"])
        check({k: v for k, v in ours.items() if k != "tx"} ==
              {k: v for k, v in old.items() if k != "tx"})
    paths = ("PLAN.md", "node.py", "cases.py", "driver.py")
    sources = {k: prior.digest(ROOT/k) for k in paths}
    times["total"] = prior.elapsed(start)
    return dict(snapshot=prior.digest(prior.ROOT/"results.json"), files=sources,
                candidates=condition, results=result), times


if __name__ == "__main__":
    check(len(sys.argv) == 3)
    observations, time = main(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(time, sort_keys=True, indent=2), file=stream)
    print(json.dumps(observations, sort_keys=True, indent=2))
