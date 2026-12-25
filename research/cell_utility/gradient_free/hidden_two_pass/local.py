"""Local immutable data with additive initial moments or additive fixed-feature readouts."""
from hashlib import sha256
import socket
import sys

import numpy as np

import hybrid as h
from ..hidden_batch import owner as previous
from ..hidden_clustering import protocol as a
from ..hidden_federated import wire as w, worker
from ..hidden_fit import projection as p
from . import moments

INIT, HEAD = 60, 70


def pair(z, y):
    return np.concatenate(((z.T @ z)[np.triu_indices(z.shape[1])], (z.T @ y).ravel()))


def initial(x, y, membership, method, seed):
    if method == "linear":
        return pair(x, y)
    if method == "random":
        return pair(h.hidden(x, moments.random_hidden(seed)), y)
    labels = y.argmax(axis=1).astype(int)
    bucket = labels*3+membership
    sums = np.zeros((30, w.D))
    np.add.at(sums, bucket, x)
    return np.concatenate(((x.T @ x)[np.triu_indices(w.D)], sums.T.ravel()))


class Client:
    def __init__(self, role):
        self.role = role
        self.source = worker.Shard()
        self.active = None

    def process(self, tag, step, seed, body):
        if tag == w.INSTALL or (tag == w.HELLO and step == 0):
            return self.source.process(tag, step, seed, body)
        if tag != w.HELLO:
            raise PermissionError("method")
        x, y, labels = self.source.x, self.source.y, self.source.classes
        if INIT <= step <= INIT+4:
            if len(body) != 1 or body[0] >= len(moments.ARMS):
                raise PermissionError("training mode")
            arm = moments.ARMS[body[0]]
            method, delta = moments.unpack(arm)
            stage = step-INIT
            if stage and self.active != (arm, seed, stage-1, False):
                raise PermissionError("out of order")
            prior = getattr(self, "ids", None)
            previous_code = getattr(self, "code", None)
            if self.role == 0 and stage == 4:
                ids, code = np.empty(0, int), np.empty(0, np.uint8)
            elif stage and self.role != 0:
                ids, code = prior, previous_code
            else:
                ids, code = previous.choice(x, labels, seed, stage, self.role == 0)
            if stage:
                live = np.isin(prior, ids)
                if not np.array_equal(prior[live], ids) or not np.array_equal(previous_code[live], code):
                    raise PermissionError("surviving assignments changed")
            self.ids, self.code = ids, code
            self.active = (arm, seed, stage, method in moments.BOTH and len(ids) > 0)
            receipt = a.U.pack(len(ids))+sha256(w.binary(x)+labels.tobytes()).digest()
            if stage and delta:
                if self.role:
                    return receipt
                indices, selected = prior[~live], previous_code[~live]
            else:
                indices, selected = ids, code
            if not len(indices):
                return receipt
            return receipt+w.binary(initial(x[indices], y[indices], selected, method, seed))
        if HEAD <= step <= HEAD+4:
            if self.active is None or self.active[1:] != (seed, step-HEAD, True):
                raise PermissionError("readout order")
            arm = self.active[0]
            count = 4 if moments.unpack(arm)[0] == "normal" else 1
            directions = np.frombuffer(body, w.F8).reshape(count, w.D, w.H)
            if not np.isfinite(directions).all():
                raise ValueError("invalid coefficients")
            self.active = arm, seed, step-HEAD, False
            data = x[self.ids]
            return b"".join(w.binary(pair(h.hidden(data, scale*b), y[self.ids]))
                            for b in directions for scale in p.SCALES)
        raise PermissionError("phase")


def main(fd, index):
    handler = Client(index)
    with socket.socket(fileno=fd) as sock:
        while True:
            try:
                tag, step, seed, body = w.receive(sock, 0)
            except EOFError:
                return
            reply = handler.process(tag, step, seed, body)
            w.send(sock, tag, 1, step, seed, reply)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
