"""Independent local owner and coordinator entry points. One method per process set."""
import socket
import sys
from time import perf_counter_ns

from ..hidden_federated import wire as w
from ..hidden_stream import local, protocol as p, trainer
from . import codec as q

ARMS = ("packed", "unit", "replay_bp")


class Client(local.Client):
    def __init__(self, index, seed, reverse, name):
        super().__init__(index)
        self.seed, self.name = seed, name
        self.plan = list(p.stages(reverse))

    def process(self, tag, step, seed, data):
        if self.seed != seed:
            raise ValueError("seed drift")
        if tag == w.HELLO and self.stage < 0:
            return super().process(tag, step, seed, data)
        if tag == w.INSTALL:
            if step != self.stage+1 or step >= len(self.plan):
                raise PermissionError("stage replay")
            live, new, gone = self.plan[step]
            if gone and tuple(data) != tuple(t for t in gone if p.owner(t) == self.index):
                raise PermissionError("noncanonical removal")
            if self.name != "replay_bp" and gone:
                if self.tasks:
                    raise ValueError("uncleared admission")
                self.stage = step
                return b""
            self.install(step, data)
            expected = live if self.name == "replay_bp" else new
            if tuple(self.tasks) != tuple(t for t in expected if p.owner(t) == self.index):
                raise PermissionError("unexpected admission")
            return b""
        if self.name == "replay_bp" and tag == w.SYNC:
            return super().process(tag, step, seed, data)
        if (self.name == "replay_bp" or tag != w.PROJECT or self.stage != step
                or step >= 5 or not self.tasks):
            raise PermissionError("invalid summary request")
        if step == 0:
            cfg, raw, data = q.Config.read(data)
            if (cfg.m == 0) != (self.name == "unit"):
                raise PermissionError("wrong map")
            self.feature = q.Map.restore(cfg, raw)
        if tuple(self.tasks) != tuple(data):
            raise PermissionError("wrong task list")
        out = [q.encode(self.feature.transform(x), domain, self.feature.cfg)
               for x, _, domain in self.tasks.values()]
        self.tasks.clear()
        return b"".join(out)


def serve(name, seed, reverse, index, fd):
    owner = Client(index, seed, reverse, name)
    with socket.socket(fileno=fd) as channel:
        while True:
            try:
                tag, step, key, payload = w.receive(channel, 0)
            except EOFError:
                return
            response = owner.process(tag, step, key, payload)
            w.send(channel, tag, 1, step, key, response)
            del payload, response


def phase_bp(state, phase, counts):
    state.live, state.new, state.removed = phase
    if state.new:
        state.arrivals.append(state.new)
    for t in state.removed:
        del state.counts[t]
    state.counts.update(counts)
    if set(state.counts) != set(state.live):
        raise PermissionError("incorrect state")
    state.new_rows, state.old_rows = 0, 0
    b, head = state.solve("replay_bp")
    # Current and initial checkpoint each hold two model blocks and two Adam moment pairs.
    storage = 3*(b.nbytes+head.nbytes)
    return (b, head), (storage, storage, state.old_rows, state.new_rows, bytes(32))


def phase_q(state, step, phase, counts, pool, seed, config):
    live, new, gone = phase
    if new:
        ids = [bytes(t for t in new if p.owner(t) == i) for i in range(4)]
        replies = pool.call(w.PROJECT, step, seed, [(config if step == 0 else b"")+key for key in ids])
        length = state.cfg.task_bytes
        for group, body in zip(ids, replies, strict=True):
            if len(group)*length != len(body):
                raise ValueError("bad statistics packet")
            for j, task in enumerate(group):
                packet = body[j*length:(j+1)*length]
                state.update(task, (packet, counts[task]))
    for t in gone:
        state.update(t)
    if set(state.cache) != set(live):
        raise ValueError("cache mismatch")
    head = state.solve()
    retained = (state.cfg.task_bytes+p.SIZE.size)*len(state.cache)
    return (head,), (retained, state.upper.nbytes+state.rhs.nbytes, 0, sum(counts.values()), state.checksum())


def execute(name, seed, reverse, channel, pool):
    tag, step, key, config = w.receive(channel, 0)
    if (tag, step, key) != (w.HELLO, 0, seed):
        raise PermissionError("wrong session")
    if name == "replay_bp":
        if config:
            raise ValueError("unexpected dictionary")
        state = trainer.Trainer(pool, seed)
    else:
        cfg, _, extra = q.Config.read(config)
        if extra:
            raise ValueError("trailing configuration")
        state = q.Sum(cfg)
    w.send(channel, w.HELLO, 1, 0, seed, b"")
    for stage, phase in enumerate(p.stages(reverse)):
        tag, step, key, data = w.receive(channel, 0)
        if (tag, step, key) != (w.INSTALL, stage, seed):
            raise PermissionError("wrong stage")
        counts = dict(p.SIZE.iter_unpack(data))
        if tuple(counts) != phase[1] or len(data) != len(counts)*p.SIZE.size:
            raise ValueError("bad admission sizes")
        pool.reset()
        start = perf_counter_ns()
        if name == "replay_bp":
            model, storage = phase_bp(state, phase, counts)
        else:
            model, storage = phase_q(state, stage, phase, counts, pool, seed, config)
        elapsed = (perf_counter_ns()-start)/1e6
        traffic = pool.traffic
        packing = perf_counter_ns()
        result = b"".join(w.binary(a) for a in model)
        meta = q.RECEIPT.pack(elapsed, (perf_counter_ns()-packing)/1e6, traffic["up"],
                              traffic["down"], traffic["exchanges"], *storage)
        w.send(channel, tag, 1, step, key, meta+result)


def solve(name, seed, reverse, fd, *endpoints):
    if len(endpoints) != 4:
        raise ValueError("missing clients")
    pool = w.Pool(4)
    try:
        pool.endpoints = [socket.socket(fileno=idx) for idx in endpoints]
        for s in pool.endpoints:
            s.settimeout(240.)
        with socket.socket(fileno=fd) as channel:
            execute(name, seed, reverse, channel, pool)
    finally:
        pool.close()


if __name__ == "__main__":
    entry = {"owner": serve, "trainer": solve}[sys.argv[1]]
    if sys.argv[2] not in ARMS:
        raise ValueError("unsupported arm")
    entry(sys.argv[2], int(sys.argv[3]), bool(int(sys.argv[4])), *map(int, sys.argv[5:]))
