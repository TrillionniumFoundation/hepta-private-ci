"""Task parts are installed once. Exiting contributors need no second contact."""
import socket
import sys
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_info

from ..hidden_federated import wire as w
from ..hidden_packed import codec as q
from ..hidden_stream import protocol as p
from . import shares as s


class Client:
    def __init__(self, index, seed, reverse):
        self.index, self.seed = index, seed
        self.batches = list(p.batches(reverse))
        self.stage, self.x = 0, {}

    def process(self, tag, step, seed, body):
        if seed != self.seed or step != self.stage or self.stage >= len(self.batches):
            raise PermissionError("wrong stage")
        if tag == w.HELLO and not step and not body:
            if any(info["num_threads"] != 1 for info in threadpool_info()):
                raise ValueError("unexpected thread pool")
            return b""
        if tag == w.INSTALL and not self.x:
            group = self.batches[step]
            keys = [i for i in group if step or p.owner(i) == self.index]
            batch = {}
            for task in keys:
                idx, domain, count = p.ITEM.unpack_from(body)
                stop = p.ITEM.size+count*w.D*8
                if idx != task or domain >= w.K or not 8 <= count <= s.MAX_ROWS or stop > len(body):
                    raise ValueError("invalid share")
                x = np.frombuffer(body, w.F8, offset=p.ITEM.size, count=count*w.D).reshape(count, w.D)
                if not np.isfinite(x).all() or (x[:, -1] != 1.).any():
                    raise ValueError("wrong intercept")
                batch[task] = x, domain
                body = body[stop:]
            if body:
                raise ValueError("trailing task record")
            self.x = batch
            return b""
        if tag != w.PROJECT or not self.x:
            raise PermissionError("wrong operation")
        if not step:
            cfg, packet, body = q.Config.read(body)
            self.feature = q.Map.restore(cfg, packet)
        if tuple(body) != tuple(self.x):
            raise PermissionError("unexpected worker request")
        result = []
        for x, label in self.x.values():
            full = q.encode(self.feature.transform(x), label, self.feature.cfg)
            result.append(s.compact(full, self.feature.cfg, len(x)))
        self.x.clear()
        self.stage += 1
        return b"".join(result)


def serve(seed, reverse, index, fd):
    owner = Client(index, seed, reverse)
    with socket.socket(fileno=fd) as sock:
        while True:
            try:
                tag, step, key, body = w.receive(sock, 0)
            except EOFError:
                return
            reply = owner.process(tag, step, key, body)
            w.send(sock, tag, 1, step, key, reply)
            del reply, body


def admit(pool, seed, stage, cfg, config, counts, state):
    groups = [[key for key in counts if key[1] % 4 == i] for i in range(4)]
    req = [(config if stage == 0 else b"")+bytes(t for t, _ in group) for group in groups]
    replies = pool.call(w.PROJECT, stage, seed, req)
    for group, result in zip(groups, replies, strict=True):
        offset = 0
        for key in group:
            n = counts[key]
            end = offset+s.length(cfg, n)
            state.update(key, (result[offset:end], n))
            offset = end
        if offset != len(result):
            raise ValueError("wrong summary count")


def execute(seed, reverse, channel, pool):
    tag, seq, key, config = w.receive(channel, 0)
    if (tag, seq, key) != (w.HELLO, 0, seed):
        raise ValueError("wrong session")
    cfg, _, extra = q.Config.read(config)
    if extra or (cfg.m, cfg.bits) != (144, 12):
        raise ValueError("unlocked parameter")
    state = s.State(cfg)
    w.send(channel, tag, 1, seq, key, b"")
    for stage, (live, new, gone) in enumerate(s.schedule(reverse)):
        tag, seq, key, demand = w.receive(channel, 0)
        counts = {(t, m): n for t, m, n in s.PART.iter_unpack(demand)}
        if ((tag, seq, key) != (w.INSTALL, stage, seed) or len(counts)*s.PART.size != len(demand)
                or tuple(counts) != (new or gone)
                or any((n < 8 if new else n != 0) for n in counts.values())):
            raise PermissionError("unexpected control")
        pool.reset()
        start = perf_counter_ns()
        if new:
            admit(pool, seed, stage, cfg, config, counts, state)
        else:
            for part in gone:
                state.update(part)
        if state.cache.keys() != set(live):
            raise ArithmeticError("counterfactual membership mismatch")
        head = state.solve()
        elapsed = (perf_counter_ns()-start)/1e6
        check = state.checksum()
        traffic = pool.traffic
        meta = s.RECEIPT.pack(elapsed, traffic["up"], traffic["down"], traffic["exchanges"],
                              sum(len(packet)+s.PART.size for packet, n in state.cache.values()),
                              len(state.tasks)*(cfg.n*8+s.PART.size),
                              state.upper.nbytes+state.right.nbytes, len(gone), check)
        w.send(channel, tag, 1, seq, key, meta+w.binary(head))


def solve(seed, reverse, fd, *handles):
    if len(handles) != 4:
        raise ValueError("wrong client count")
    pool = w.Pool(4)
    try:
        pool.endpoints = [socket.socket(fileno=h) for h in handles]
        for sock in pool.endpoints:
            sock.settimeout(240.)
        with socket.socket(fileno=fd) as channel:
            execute(seed, reverse, channel, pool)
    finally:
        pool.close()


if __name__ == "__main__":
    {"owner": serve, "solver": solve}[sys.argv[1]](*map(int, sys.argv[2:]))
