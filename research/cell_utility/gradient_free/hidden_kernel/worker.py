"""Four separate shard processes keep only the current batch until its last read."""
import socket
import sys

import numpy as np
from threadpoolctl import threadpool_info

from ..hidden_federated import wire as w
from ..hidden_stream import protocol as p
from . import kernel as k, protocol as q


class Client:
    def __init__(self, index, seed, reverse):
        self.index, self.seed = index, seed
        self.stages = list(p.stages(reverse))
        self.stage = -1
        self.batch, self.maps, self.done = {}, {}, set()

    def install(self, stage, payload):
        if stage != self.stage+1 or stage >= len(self.stages) or self.batch:
            raise PermissionError("out of phase")
        _, new, gone = self.stages[stage]
        select = lambda keys: tuple(i for i in keys if p.owner(i) == self.index)
        batch = {}
        if gone:
            if tuple(payload) != select(gone):
                raise PermissionError("unexpected removal")
        else:
            for t in select(new):
                i, domain, count = p.ITEM.unpack_from(payload)
                stop = p.ITEM.size+count*w.D*8
                if i != t or domain >= w.K or count < 8 or len(payload) < stop:
                    raise ValueError("wrong task")
                x = np.frombuffer(payload, w.F8, offset=p.ITEM.size, count=count*w.D).reshape(count, w.D)
                if not np.isfinite(x).all() or not (x[:, -1] == 1.).all():
                    raise ValueError("invalid input")
                y = np.zeros((len(x), w.K))
                y[:, domain] = 1.
                batch[t] = x, y
                payload = payload[stop:]
            if payload:
                raise ValueError("trailing installation")
        self.stage, self.batch, self.done = stage, batch, set()
        return b""

    def moments(self, arm, payload):
        if self.stage < 0 or self.stage == 5 or arm in self.done:
            raise PermissionError("replayed summary")
        if self.stage == 0:
            size = q.SCALE.size+q.prototype_bytes(arm)
            self.maps[arm] = q.feature(arm, self.seed, payload[:size])
            payload = payload[size:]
        if tuple(payload) != tuple(self.batch):
            raise PermissionError("unexpected read")
        packets = []
        for x, y in self.batch.values():
            z = self.maps[arm].transform(x)
            packets.append(w.binary(p.block(z, y)))
        self.done.add(arm)
        if len(self.done) == len(k.ARMS):
            self.batch.clear()
        return b"".join(packets)

    def process(self, mode, step, seed, body):
        if seed != self.seed:
            raise PermissionError("seed mismatch")
        if mode == w.HELLO and self.stage == -1 and not step and not body:
            if any(t["num_threads"] != 1 for t in threadpool_info()):
                raise ValueError("worker thread budget")
            return b""
        if mode == w.INSTALL:
            return self.install(step, body)
        if mode == w.PROJECT and step < len(k.ARMS):
            return self.moments(k.ARMS[step], body)
        raise PermissionError("unknown request")


def main(fd, index, seed, reverse):
    client = Client(index, seed, bool(reverse))
    with socket.socket(fileno=fd) as sock:
        while True:
            try:
                tag, step, key, data = w.receive(sock, 0)
            except EOFError:
                return
            result = client.process(tag, step, key, data)
            w.send(sock, tag, 1, step, key, result)
            del result, data


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
