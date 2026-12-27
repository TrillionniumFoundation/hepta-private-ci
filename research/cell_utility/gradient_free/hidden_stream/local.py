"""Worker. Only the live slice is installed. No input to a later domain can be queried early."""
import socket
import sys

import numpy as np
from threadpoolctl import threadpool_info

import hybrid as h
from ..hidden_aggregate import local as cluster
from ..hidden_federated import wire as w, worker, server
from . import protocol as p


class Client:
    def __init__(self, index):
        self.index, self.stage, self.tasks = index, -1, {}

    def install(self, stage, data):
        if stage != self.stage+1 or stage > 5:
            raise PermissionError("stage replay")
        self.stage = stage
        if stage == 5:
            for idx in data:
                del self.tasks[idx]
            return b""
        while data:
            idx, domain, length = p.ITEM.unpack_from(data)
            stop = p.ITEM.size+length*w.D*8
            if (idx in self.tasks or p.owner(idx) != self.index or domain >= 10
                    or length < 8 or len(data) < stop):
                raise ValueError("task metadata")
            x = np.frombuffer(data, w.F8, count=length*w.D, offset=p.ITEM.size).reshape(length, w.D).copy()
            if not np.isfinite(x).all() or not np.all(x[:, -1] == 1.):
                raise ValueError("design drift")
            y = np.zeros((length, 10))
            y[:, domain] = 1.
            self.tasks[idx] = x, y, domain
            data = data[stop:]
        return b""

    def moments(self, tag, ids, seed, direction):
        result = []
        for idx in ids:
            x, y, domain = self.tasks[idx]
            if tag == p.INPUT:
                keep, group = cluster.groups(x, np.full(len(x), domain), seed, True)
                if not keep.all():
                    raise ValueError("suppressed task")
                gram = (x.T @ x)[np.triu_indices(w.D)]
                sums = np.stack([x[group == j].sum(axis=0) for j in range(3)], axis=1)
                result.append(bytes([domain])+w.binary(gram)+w.binary(sums))
            else:
                z = x if tag in (p.GRAM, p.FIXED) else h.hidden(x, direction)
                values = p.block(z, y)
                if tag == p.FIXED:
                    result.append(p.encode(values[:server.TRI_X])+p.encode(values[server.TRI_X:]))
                else:
                    result.append(w.binary(values))
        return b"".join(result)

    def gradient(self, step, seed, data):
        b, head = w.attributes(data[:w.WEIGHTS*8])
        schedule = list(p.SIZE.iter_unpack(data[w.WEIGHTS*8:]))
        if len({j for j, _ in schedule}) != len(schedule):
            raise ValueError("repeated task")
        if not schedule:
            return bytes(w.WEIGHTS*8)
        inputs, labels = [], []
        for idx, count in schedule:
            x, y, _ = self.tasks[idx]
            if count:
                ids = p.draw(len(x), count, seed, step, idx)
                x, y = x[ids], y[ids]
            inputs.append(x)
            labels.append(y)
        body, readout = worker.components(np.vstack(inputs), np.vstack(labels), b, head)
        return w.binary(body)+w.binary(readout)

    def process(self, tag, step, seed, data):
        if tag == w.INSTALL:
            return self.install(step, data)
        if tag == w.HELLO and step == 0:
            if any(t["num_threads"] != 1 for t in threadpool_info()):
                raise ValueError("worker thread budget")
            return b""
        if self.stage < 0:
            raise PermissionError("uninstalled")
        if tag == w.SYNC:
            return self.gradient(step, seed, data)
        if tag != w.HELLO or step not in (p.GRAM, p.INPUT, p.FIXED, p.READ, p.HEAD):
            raise PermissionError("unknown operation")
        b = None
        if step in (p.READ, p.HEAD):
            b = np.frombuffer(data, w.F8, count=w.ROWS).reshape(w.D, w.H)
            data = data[w.ROWS*8:]
        if len(set(data)) != len(data):
            raise ValueError("duplicate ids")
        if step == p.HEAD:
            if set(data) != set(self.tasks):
                raise PermissionError("incomplete readout")
            z = np.vstack([h.hidden(self.tasks[i][0], b) for i in data])
            y = np.vstack([self.tasks[i][1] for i in data])
            return w.binary(p.block(z, y))
        return self.moments(step, data, seed, b)


def main(fd, index):
    client = Client(index)
    with socket.socket(fileno=fd) as sock:
        while True:
            try:
                mode, step, seed, data = w.receive(sock, 0)
            except EOFError:
                return
            w.send(sock, mode, 1, step, seed, client.process(mode, step, seed, data))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
