"""A local training participant. Only this participant selects the scheduled rows."""
from hashlib import sha256
import socket
import sys

import numpy as np

from ..hidden_clustering import protocol as a
from ..hidden_aggregate import local
from ..hidden_federated import wire as w, worker
from ..hidden_fit import projection as p
from . import batch

BEGIN = 30


def choice(x, labels, seed, stage, departing):
    keep = np.ones(len(x), bool)
    if departing:
        if stage == 4:
            raise PermissionError("owner already withdrawn")
        raw = local.groups(x, labels, seed, False)[1]
        schedule = batch.sequence(raw, labels)
        for ids in schedule[:batch.checkpoints(schedule)[stage]]:
            keep[ids] = False
    eligible, membership = local.groups(x[keep], labels[keep], seed, True)
    return np.flatnonzero(keep)[eligible], membership


class Owner:
    def __init__(self, index):
        self.source = worker.Shard()
        self.departing = index == 0
        self.shard = None

    def process(self, tag, step, seed, payload):
        if tag == w.INSTALL or (tag == w.HELLO and step == 0):
            return self.source.process(tag, step, seed, payload)
        if tag == w.HELLO and step == BEGIN:
            if len(payload) != 1 or payload[0] not in range(5):
                raise PermissionError("unknown stage")
            src = self.source
            ids, self.code = choice(src.x, src.classes, seed, payload[0], self.departing)
            self.seed = seed
            self.shard = worker.Shard()
            self.shard.x, self.shard.y, self.shard.classes = src.x[ids], src.y[ids], src.classes[ids]
            stamp = sha256(w.binary(src.x)+src.classes.tobytes()).digest()
            return a.U.pack(len(ids))+stamp
        if self.shard is None or self.seed != seed or tag not in (w.FULL, w.PROJECT):
            raise PermissionError("unauthorized method")
        if tag == w.FULL:
            if payload != a.public_signs(seed).tobytes():
                raise PermissionError("codebook drift")
            payload += self.code.tobytes()
        return self.shard.process(tag, step, seed, payload)


def main(fd, index):
    handler = Owner(index)
    with socket.socket(fileno=fd) as sock:
        while True:
            try:
                tag, step, seed, payload = w.receive(sock, 0)
            except EOFError:
                return
            reply = handler.process(tag, step, seed, payload)
            w.send(sock, tag, 1, step, seed, reply)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
