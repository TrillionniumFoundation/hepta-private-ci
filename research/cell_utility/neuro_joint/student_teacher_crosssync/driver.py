"""Replay the fixed recovery workload with three independent, local writer processes."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from socket import AF_UNIX, SOCK_SEQPACKET, SHUT_WR, socketpair
from struct import unpack
from subprocess import PIPE, Popen
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns, perf_counter_ns
import numpy as np

from .state import check, Receiver, MODES, CATALOG, WIDTH, HEADER, PART, bit


ROOT = Path(__file__).parent
PRIOR = ROOT.parent/"student_teacher_crossedits"/"input.json"
ORDERS = tuple(permutations(range(3)))


def now():
    return process_time_ns(), perf_counter_ns()


def elapsed(start):
    return [x-y for x, y in zip(now(), start, strict=True)]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def prepare(path, work):
    expected = json.loads(PRIOR.read_bytes())
    check(digest(path) == expected["packet"])
    slots = [bytearray() for _ in range(3)]
    jobs = []
    with path.open("rb") as stream:
        check(stream.read(4) == b"HED1")
        for panel in expected["records"]:
            events, states, n = unpack("<IIH", stream.read(10))
            check((events, states, n) == (panel["opportunities"], panel["states"], 468))
            stream.seek(4*events, 1)
            for _ in range(n):
                width = stream.read(1)[0]
                rows = [stream.read(28) for _ in range(6)]
                for s in range(3):
                    slots[s].extend(rows[2*s]+rows[2*s+1])
                queries = np.frombuffer(stream.read(6*states), dtype=np.uint8).reshape(-1, 6)
                target = np.frombuffer(stream.read(states), dtype=np.uint8)
                check(int(queries.max()) <= width)
                jobs.append((rows, queries, target))
        check(not stream.read(1) and len(jobs) == 2808)
    paths = []
    for s, items in enumerate(slots):
        dest = Path(work)/str(s)
        dest.write_bytes(items)
        paths.append(dest)
    return jobs, paths


@contextmanager
def workers(paths):
    channels, writers = [], []
    output = []
    try:
        for i, data in enumerate(paths):
            main, side = socketpair(AF_UNIX, SOCK_SEQPACKET)
            with side:
                main.settimeout(30)
                channels.append(main)
                fd = side.fileno()
                cmd = [sys.executable, "-B", "-m", __package__+".writer", str(fd), str(i), str(data)]
                writers.append(Popen(cmd, pass_fds=(fd,), stdout=PIPE))
        yield channels, output
        for link in channels:
            link.shutdown(SHUT_WR)
        for child in writers:
            payload, _ = child.communicate(timeout=30)
            check(child.returncode == 0)
            output.append(json.loads(payload))
    finally:
        for link in channels:
            link.close()
        for child in writers:
            if child.poll() is None:
                child.terminate()
                child.wait()


def verify(job, receiver, step, half, route, meter, traces):
    # The harness has the original fixture. It is never passed to the receiver.
    payload, demand, target = job
    expected = list(payload)
    if step == 8:
        expected = [None]*6
    if step in (3, 4):
        for s in range(3):
            if step == 4 or s != route[1]:
                expected[2*s+half] = None
    if step == 5:
        expected[2*route[0]+half] = None
    check(receiver.cells == expected)
    snapshot = np.zeros((2, WIDTH), dtype=np.uint8)
    for data in expected:
        if data is not None:
            for i in range(4):
                keys = list(data[7*i:7*i+6])
                check(len(set(keys)) == 6)
                snapshot[data[7*i+6], keys] += 1
    check(snapshot.tobytes() == receiver.tally)
    lookup = np.where(snapshot[1] > 0, 2, (snapshot[0] > 0).astype(np.uint8))
    live = np.array([receiver.code(k) for k in range(WIDTH)], dtype=np.uint8)
    check(np.array_equal(lookup, live))
    meter["keys"] += WIDTH
    permitted = step not in (3, 5)
    check(receiver.ready() == permitted)
    if permitted:
        check(receiver.predict(demand[0]) is not None)
        # Independent longest-first and shortest-first evaluation.
        scores = live[demand]
        latest = 5-np.argmax(scores[:, ::-1] > 0, axis=1)
        actual = scores[np.arange(len(scores)), latest] == 1
        wanted = np.zeros(len(actual), dtype=np.uint8)
        for k in demand.T:
            wanted = np.where(lookup[k] != 0, lookup[k], wanted)
        check(np.array_equal(wanted == 1, actual))
        check(receiver.predict(demand[0]) == bool(actual[0]))
        if step != 4:
            check(np.array_equal(actual, ((target >> (0 if step == 8 else 7)) & 1)))
        meter["queries"] += len(actual)
        meter["open"] += 1
        meter["yes"] += int(actual.sum())
        traces.update(np.packbits(actual).tobytes())
    else:
        check(receiver.predict(demand[0]) is None)
        meter["blocked"] += 1
        meter["withheld"] += len(demand)
        # What would publishing stale or partial local contents have changed?
        desired = list(payload)
        if step == 3:
            for s in range(3):
                desired[2*s+half] = None
        correct = np.zeros(WIDTH, dtype=np.uint8)
        for body in desired:
            if body is None:
                continue
            for i in range(0, 28, 7):
                for k in body[i:i+6]:
                    correct[k] = max(int(correct[k]), body[i+6]+1)
        meter["unsafe_keys"] += int(np.count_nonzero(correct != live))
        obs = np.zeros(len(demand), dtype=np.uint8)
        ref = obs.copy()
        for k in demand.T:
            obs = np.where(live[k], live[k], obs)
            ref = np.where(correct[k], correct[k], ref)
        meter["unsafe_queries"] += int(np.count_nonzero((ref == 1) != (obs == 1)))
    traces.update(receiver.checkpoint())
    traces.update(receiver.tally)


class Exchange:
    def __init__(self, channels, mode):
        self.channels = channels
        self.mode = mode
        self.meter = [Counter() for _ in range(8)]
        self.local = [Counter() for _ in range(3)]
        self.previous = {}
        self.m = Receiver()
        self.transcript = sha256()
        self.decisions = sha256()
        self.clock = np.zeros((8, 2, 2), dtype=np.int64)

    def send(self, s, packet):
        check(self.channels[s].send(packet) == len(packet))
        self.row["commands"] += 1
        self.row["tx"] += len(packet)
        self.local[s]["commands"] += 1
        self.local[s]["rx"] += len(packet)
        self.transcript.update(packet)

    def receive(self, s, size):
        packet = self.channels[s].recv(64)
        check(len(packet) == size)
        self.row["replies"] += 1
        self.row["rx"] += size
        self.local[s]["replies"] += 1
        self.local[s]["tx"] += size
        self.transcript.update(packet)
        return packet

    def replay(self, s, packet, result):
        self.row["local_"+result] += 1
        self.row["local_bytes"] += len(packet)
        check(self.m.receive(s, packet) == result)

    def discard(self, packet):
        self.row["dropped"] += 1
        self.row["lost_bytes"] += len(packet)

    def poll(self, s, step, route, half):
        m = self.m
        if step == 1 and (s, "first") in self.previous:
            # The same request number in an earlier generation.
            for item in self.previous[s, "first"]:
                self.replay(s, item, "late")
            check(not m.ready() and s not in m.seen)
        if step == 7:
            self.replay(s, self.previous[s, "retired"], "late")
            check(s not in m.seen)
        poll = m.poll(self.mode, s)
        self.send(s, poll)
        directory = self.receive(s, 10)
        status = CATALOG.unpack_from(directory, 5)
        lost = step == 3 and s == route[1]
        if lost:
            self.discard(directory)
        else:
            check(m.receive(s, directory) == "applied")
            if step in (3, 4):
                check(m.cells[2*s+half] is None)
                self.row["withdrawn_at_catalog"] += 1
            if step == 4:
                self.previous[s, "retired"] = directory
        if self.mode == "pull":
            parts = [] if lost else [i for i in range(2) if bit(m.missing(s), i)]
        else:
            inventory = CATALOG.unpack_from(poll, 5) if self.mode == "have" else (0, 0, 0)
            parts = [i for i in range(2) if bit(status[2], i) and
                     not (bit(inventory[2], i) and inventory[i] == status[i])]
        bodies = []
        for i in parts:
            if self.mode == "pull":
                self.send(s, m.fetch(s, i))
            body = self.receive(s, 35)
            check(HEADER.unpack_from(body)[0] == PART+2*s+i)
            bodies.append(body)
            self.row["data"] += 1
            if lost or (step == 5 and s == route[0] and i == half):
                self.discard(body)
                continue
            label = m.receive(s, body)
            check(label in ("applied", "repeat"))
            self.row["data_"+label] += 1
            if step == 6 and s == route[0] and i == half:
                self.replay(s, body, "repeat")
        if step == 1:
            check(len(bodies) == 2)
            self.previous[s, "first"] = (directory, bodies[half])
        if step == 3:
            for item in self.previous[s, "first"]:
                self.replay(s, item, "late")
        if step == 5:
            self.replay(s, self.previous[s, "retired"], "late")

    def exercise(self, jobs):
        for idx, job in enumerate(jobs):
            route, half = ORDERS[idx%6], (idx//6)%2
            for step in range(1, 9):
                self.row = self.meter[step-1]
                t = now()
                if step == 7:
                    saved = self.m.checkpoint()
                    self.row["checkpoint"] += len(saved)
                    self.m = Receiver(saved)
                    check(not self.m.ready() and not any(self.m.cells) and not any(self.m.tally))
                self.m.open(idx+1, step)
                for s in route:
                    check(not self.m.ready())
                    self.poll(s, step, route, half)
                self.clock[step-1, 0] += elapsed(t)
                t = now()
                verify(job, self.m, step, half, route, self.row, self.decisions)
                self.clock[step-1, 1] += elapsed(t)

    def close(self, children):
        child_clocks = []
        for child, account in zip(children, self.local, strict=True):
            child_clocks.append(child.pop("time"))
            check(child.pop("fixture") == 56*2808 and child == account)
        return dict(steps=self.meter, wire=self.transcript.hexdigest(),
                    decisions=self.decisions.hexdigest(), writers=children), dict(
                       stages=self.clock.tolist(), writers=child_clocks)


def experiment(path):
    top = now()
    with TemporaryDirectory(prefix="crosssync-") as root:
        jobs, paths = prepare(path, root)
        times = dict(prepare=elapsed(top))
        out = {}
        for mode in MODES:
            start = now()
            with workers(paths) as (channels, metadata):
                engine = Exchange(channels, mode)
                engine.exercise(jobs)
            out[mode], times[mode] = engine.close(metadata)
            times[mode]["overall"] = elapsed(start)
    check(len(set(v["decisions"] for v in out.values())) == 1)
    files = {k: digest(ROOT/k) for k in ("PLAN.md", "driver.py", "state.py", "writer.py", "test_state.py")}
    times["total"] = elapsed(top)
    return dict(packet=digest(path), files=files, results=out), times


if __name__ == "__main__":
    check(len(sys.argv) == 3)
    record, timing = experiment(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(timing, sort_keys=True, indent=2), file=stream)
    print(json.dumps(record, sort_keys=True, indent=2))
